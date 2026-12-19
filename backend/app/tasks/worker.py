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
