"""Celery tasks. Backtest and Monte Carlo run the real engine on plain, serialisable inputs.

Optimisation and report generation are NOT implemented yet: they fail with an explicit
``NotImplementedError`` (status ``failed``) instead of returning fabricated output.
"""

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd
import redis

from app.config import settings
from app.engine.backtest import run_backtest as _engine_backtest
from app.engine.ea_strategies import EA_STRATEGY_REGISTRY
from app.engine.metrics import compute_metrics, periods_per_year
from app.engine.monte_carlo import run_monte_carlo as _engine_monte_carlo
from app.engine.strategies import generate_signals
from app.tasks.celery_app import celery_app


def get_redis_sync_client() -> redis.Redis:
    """Synchronous Redis client with short timeouts so an offline Redis never blocks work."""
    return redis.Redis.from_url(
        settings.REDIS_URL, decode_responses=True,
        socket_connect_timeout=0.5, socket_timeout=0.5,
    )


def update_task_state(
    task_id: Optional[str],
    status: str,
    data: Optional[Dict[str, Any]] = None,
    error: Optional[str] = None,
) -> None:
    """Store task status (pending/running/completed/failed) in Redis; best effort."""
    if not task_id:
        return
    try:
        payload = {
            "task_id": task_id,
            "status": status,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "data": data or {},
            "error": error,
        }
        get_redis_sync_client().set(f"quantlab:task:{task_id}", json.dumps(payload), ex=86400)
    except Exception:
        pass  # Redis offline (e.g. unit tests); Celery's own result backend still tracks state


def _run_with_state(task: Any, fn: Any) -> Dict[str, Any]:
    task_id = task.request.id
    update_task_state(task_id, "running")
    try:
        result = fn()
    except Exception as exc:
        update_task_state(task_id, "failed", error=str(exc))
        raise
    update_task_state(task_id, "completed", result)
    return result


@celery_app.task(bind=True, name="app.tasks.worker.run_backtest")
def run_backtest(
    self: Any,
    dataset_path: str,
    timeframe: str,
    strategy_type: str,
    parameters: Dict[str, Any],
    initial_capital: float = 10_000.0,
    commission_rate: float = 0.0,
    slippage_rate: float = 0.0,
    position_fraction: float = 1.0,
    trading_days_per_year: float = 252.0,
) -> Dict[str, Any]:
    """Backtest a strategy on a validated parquet dataset; returns metrics and trade returns."""

    def work() -> Dict[str, Any]:
        df = pd.read_parquet(dataset_path)
        if strategy_type in EA_STRATEGY_REGISTRY:
            res = EA_STRATEGY_REGISTRY[strategy_type](
                df,
                parameters,
                initial_capital=initial_capital,
                commission_rate=commission_rate,
                slippage_rate=slippage_rate,
            )
        else:
            signals = generate_signals(strategy_type, df, parameters)
            res = _engine_backtest(
                df, signals, initial_capital=initial_capital, commission_rate=commission_rate,
                slippage_rate=slippage_rate, position_fraction=position_fraction,
            )
        metrics = compute_metrics(
            res.equity, res.trades, initial_capital=initial_capital,
            periods_per_year_=periods_per_year(timeframe, trading_days_per_year),
        )
        return {"metrics": metrics, "trade_returns": [t.return_pct for t in res.trades]}

    return _run_with_state(self, work)


@celery_app.task(bind=True, name="app.tasks.worker.run_monte_carlo")
def run_monte_carlo(
    self: Any,
    trade_returns: List[float],
    initial_capital: float,
    num_simulations: int = 1000,
    method: str = "bootstrap",
    seed: Optional[int] = None,
    ruin_drawdown: float = 0.5,
) -> Dict[str, Any]:
    """Monte Carlo robustness analysis over per-trade returns."""
    return _run_with_state(
        self,
        lambda: _engine_monte_carlo(
            trade_returns, initial_capital=initial_capital, num_simulations=num_simulations,
            method=method, seed=seed, ruin_drawdown=ruin_drawdown,
        ),
    )


@celery_app.task(bind=True, name="app.tasks.worker.run_backtest_job")
def run_backtest_job(
    self: Any,
    run_id: str,
    dataset_path: str,
    timeframe: str,
    strategy_type: str,
    parameters: Dict[str, Any],
    initial_capital: float = 10_000.0,
    commission_rate: float = 0.0,
    slippage_rate: float = 0.0,
    position_fraction: float = 1.0,
    trading_days_per_year: float = 252.0,
    risk_free_rate: float = 0.0,
    start_date_iso: Optional[str] = None,
    end_date_iso: Optional[str] = None,
    dataset_has_warnings: bool = False,
) -> Dict[str, Any]:
    """Execute a backtest asynchronously and persist results + trades to the database."""
    import asyncio
    import uuid as _uuid
    import numpy as np
    from sqlalchemy import select
    from app.database import AsyncSessionLocal
    from app.engine.ea_strategies import EA_ASSUMPTIONS
    from app.models.backtest import BacktestRun, BacktestStatus
    from app.models.trade import Trade, TradeDirection

    default_assumptions = [
        "Signals use bar-close information and are filled at the next bar's open (no look-ahead).",
        "Slippage is a proportional adverse move on every fill; commission is a rate on notional.",
        "Position size is position_fraction of cash equity; no leverage, margin, financing or spread.",
        "An open position on the final bar is closed at that bar's close (exit_reason=end_of_data).",
        "Annualisation assumes trading_days_per_year full 24h days for intraday timeframes.",
    ]

    async def _persist() -> Dict[str, Any]:
        run_uuid = _uuid.UUID(run_id)
        async with AsyncSessionLocal() as db:
            run = (await db.execute(select(BacktestRun).where(BacktestRun.id == run_uuid))).scalar_one_or_none()
            if run is None:
                raise ValueError(f"BacktestRun {run_id} not found")
            run.status = BacktestStatus.RUNNING
            run.started_at = datetime.now(timezone.utc)
            await db.commit()

            try:
                df = pd.read_parquet(dataset_path)
                if start_date_iso:
                    df = df[df["timestamp"] >= pd.Timestamp(start_date_iso)]
                if end_date_iso:
                    df = df[df["timestamp"] <= pd.Timestamp(end_date_iso)]
                df = df.reset_index(drop=True)

                ppy = periods_per_year(timeframe, trading_days_per_year)
                if strategy_type in EA_STRATEGY_REGISTRY:
                    res = EA_STRATEGY_REGISTRY[strategy_type](
                        df, parameters,
                        initial_capital=initial_capital,
                        commission_rate=commission_rate,
                        slippage_rate=slippage_rate,
                    )
                    assumptions = EA_ASSUMPTIONS[strategy_type]
                else:
                    signals = generate_signals(strategy_type, df, parameters)
                    res = _engine_backtest(
                        df, signals,
                        initial_capital=initial_capital,
                        commission_rate=commission_rate,
                        slippage_rate=slippage_rate,
                        position_fraction=position_fraction,
                    )
                    assumptions = default_assumptions

                metrics = compute_metrics(
                    res.equity, res.trades,
                    initial_capital=initial_capital,
                    periods_per_year_=ppy,
                    risk_free_rate=risk_free_rate,
                )
                n_pts = len(res.equity)
                idx = np.arange(n_pts) if n_pts <= 1000 else np.unique(np.linspace(0, n_pts - 1, 1000).astype(int))
                warnings: List[str] = []
                if len(res.trades) < 30:
                    warnings.append(f"Only {len(res.trades)} trades - statistics are not statistically reliable.")
                if dataset_has_warnings:
                    warnings.append("Dataset has validation warnings (e.g. gaps/duplicates); review before trusting results.")

                run.status = BacktestStatus.COMPLETED
                run.completed_at = datetime.now(timezone.utc)
                run.results = {
                    "strategy_type": strategy_type,
                    "parameters": parameters,
                    "timeframe": timeframe,
                    "bars_used": int(len(df)),
                    "metrics": metrics,
                    "equity_curve": {
                        "timestamps": [res.equity.index[i].isoformat() for i in idx],
                        "values": [float(res.equity.iloc[i]) for i in idx],
                    },
                    "trade_returns": [t.return_pct for t in res.trades],
                    "warnings": warnings,
                    "assumptions": assumptions,
                }
                for t in res.trades:
                    db.add(Trade(
                        backtest_run_id=run.id,
                        entry_time=t.entry_time.to_pydatetime(),
                        exit_time=t.exit_time.to_pydatetime(),
                        direction=TradeDirection.LONG if t.direction > 0 else TradeDirection.SHORT,
                        entry_price=t.entry_price,
                        exit_price=t.exit_price,
                        quantity=t.quantity,
                        pnl=t.pnl,
                        commission=t.commission,
                        slippage=t.slippage_cost,
                    ))
                await db.commit()
                return {"run_id": run_id, "status": "completed", "num_trades": len(res.trades)}
            except Exception as exc:
                run.status = BacktestStatus.FAILED
                run.completed_at = datetime.now(timezone.utc)
                run.error_message = str(exc)
                await db.commit()
                raise

    return _run_with_state(self, lambda: asyncio.run(_persist()))


@celery_app.task(bind=True, name="app.tasks.worker.run_optimization")
def run_optimization(self: Any, *args: Any, **kwargs: Any) -> Dict[str, Any]:
    """Not implemented yet - fails explicitly rather than returning fake output."""

    def work() -> Dict[str, Any]:
        raise NotImplementedError("Strategy optimisation is not implemented yet")

    return _run_with_state(self, work)


@celery_app.task(bind=True, name="app.tasks.worker.generate_report")
def generate_report(self: Any, *args: Any, **kwargs: Any) -> Dict[str, Any]:
    """Not implemented yet - fails explicitly rather than returning fake output."""

    def work() -> Dict[str, Any]:
        raise NotImplementedError("Report generation is not implemented yet")

    return _run_with_state(self, work)
