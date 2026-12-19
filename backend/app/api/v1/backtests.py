"""Backtest endpoints: run a strategy on a validated dataset and retrieve results."""

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.engine.backtest import BacktestInputError, run_backtest
from app.engine.ea_strategies import EA_ASSUMPTIONS, EA_STRATEGY_REGISTRY
from app.engine.metrics import compute_metrics, periods_per_year
from app.engine.strategies import StrategyConfigError, generate_signals
from app.models.backtest import BacktestConfig, BacktestRun, BacktestStatus
from app.models.dataset import HistoricalDataset, ValidationStatus
from app.models.strategy import Strategy
from app.models.trade import Trade, TradeDirection
from app.models.user import User

router = APIRouter()

MAX_CURVE_POINTS = 1000

ASSUMPTIONS = [
    "Signals use bar-close information and are filled at the next bar's open (no look-ahead).",
    "Slippage is a proportional adverse move on every fill; commission is a rate on notional.",
    "Position size is position_fraction of cash equity; no leverage, margin, financing or spread.",
    "An open position on the final bar is closed at that bar's close (exit_reason=end_of_data).",
    "Annualisation assumes trading_days_per_year full 24h days for intraday timeframes.",
]


class BacktestRunRequest(BaseModel):
    dataset_id: uuid.UUID
    strategy_type: str = Field("sma_crossover", max_length=100)
    parameters: Dict[str, Any] = Field(default_factory=lambda: {"fast_period": 10, "slow_period": 30})
    initial_capital: float = Field(10_000.0, gt=0)
    commission_rate: float = Field(0.0, ge=0, lt=1)
    slippage_rate: float = Field(0.0, ge=0, lt=1)
    position_fraction: float = Field(1.0, gt=0, le=1)
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    trading_days_per_year: float = Field(252.0, gt=0, le=366)
    risk_free_rate: float = Field(0.0, ge=0, lt=1)


class BacktestRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    config_id: uuid.UUID
    status: BacktestStatus
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    results: Dict[str, Any]
    error_message: Optional[str]


class TradeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    entry_time: datetime
    exit_time: Optional[datetime]
    direction: TradeDirection
    entry_price: float
    exit_price: Optional[float]
    quantity: float
    pnl: float
    commission: float
    slippage: float


def _utc(ts: Optional[datetime]) -> Optional[pd.Timestamp]:
    if ts is None:
        return None
    t = pd.Timestamp(ts)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def _downsample(n: int) -> np.ndarray:
    if n <= MAX_CURVE_POINTS:
        return np.arange(n)
    return np.unique(np.linspace(0, n - 1, MAX_CURVE_POINTS).astype(int))


@router.post("/run", response_model=BacktestRunResponse, status_code=status.HTTP_201_CREATED,
             summary="Run a backtest on one of your validated datasets")
async def run_backtest_endpoint(
    body: BacktestRunRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> BacktestRunResponse:
    ds = (await db.execute(
        select(HistoricalDataset).where(
            HistoricalDataset.id == body.dataset_id,
            HistoricalDataset.user_id == current_user.id,
        )
    )).scalar_one_or_none()
    if ds is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found")
    if ds.validation_status == ValidationStatus.INVALID:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            "Dataset failed validation and cannot be backtested")

    try:
        df = pd.read_parquet(ds.file_path)
    except Exception as exc:  # missing/corrupt file
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            f"Dataset file could not be read: {exc}") from exc

    start, end = _utc(body.start_date), _utc(body.end_date)
    if start is not None:
        df = df[df["timestamp"] >= start]
    if end is not None:
        df = df[df["timestamp"] <= end]
    df = df.reset_index(drop=True)

    started = datetime.now(timezone.utc)
    try:
        ppy = periods_per_year(ds.timeframe, body.trading_days_per_year)
        if body.strategy_type in EA_STRATEGY_REGISTRY:
            result = EA_STRATEGY_REGISTRY[body.strategy_type](
                df,
                body.parameters,
                initial_capital=body.initial_capital,
                commission_rate=body.commission_rate,
                slippage_rate=body.slippage_rate,
            )
            run_assumptions = EA_ASSUMPTIONS[body.strategy_type]
        else:
            signals = generate_signals(body.strategy_type, df, body.parameters)
            result = run_backtest(
                df, signals,
                initial_capital=body.initial_capital,
                commission_rate=body.commission_rate,
                slippage_rate=body.slippage_rate,
                position_fraction=body.position_fraction,
            )
            run_assumptions = ASSUMPTIONS
    except (StrategyConfigError, BacktestInputError, ValueError) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    metrics = compute_metrics(
        result.equity, result.trades,
        initial_capital=body.initial_capital,
        periods_per_year_=ppy,
        risk_free_rate=body.risk_free_rate,
    )
    idx = _downsample(len(result.equity))
    warnings: List[str] = []
    if len(result.trades) < 30:
        warnings.append(f"Only {len(result.trades)} trades - statistics are not statistically reliable.")
    if ds.validation_status == ValidationStatus.WARNING:
        warnings.append("Dataset has validation warnings (e.g. gaps/duplicates); review before trusting results.")

    name = f"{body.strategy_type} {json.dumps(body.parameters, sort_keys=True)}"
    strategy = (await db.execute(
        select(Strategy).where(Strategy.user_id == current_user.id, Strategy.name == name,
                               Strategy.strategy_type == body.strategy_type)
    )).scalars().first()
    if strategy is None:
        strategy = Strategy(user_id=current_user.id, name=name, strategy_type=body.strategy_type,
                            parameters=body.parameters)
        db.add(strategy)
        await db.flush()

    config = BacktestConfig(
        strategy_id=strategy.id, dataset_id=ds.id, user_id=current_user.id,
        start_date=start.to_pydatetime() if start is not None else None,
        end_date=end.to_pydatetime() if end is not None else None,
        initial_capital=body.initial_capital, commission_rate=body.commission_rate,
        slippage_rate=body.slippage_rate,
        settings={"position_fraction": body.position_fraction,
                  "trading_days_per_year": body.trading_days_per_year,
                  "risk_free_rate": body.risk_free_rate},
    )
    db.add(config)
    await db.flush()

    run = BacktestRun(
        config_id=config.id, user_id=current_user.id, status=BacktestStatus.COMPLETED,
        started_at=started, completed_at=datetime.now(timezone.utc),
        results={
            "strategy_type": body.strategy_type,
            "parameters": body.parameters,
            "timeframe": ds.timeframe,
            "bars_used": int(len(df)),
            "metrics": metrics,
            "equity_curve": {
                "timestamps": [result.equity.index[i].isoformat() for i in idx],
                "values": [float(result.equity.iloc[i]) for i in idx],
            },
            "trade_returns": [t.return_pct for t in result.trades],
            "warnings": warnings,
            "assumptions": run_assumptions,
        },
    )
    db.add(run)
    await db.flush()

    for t in result.trades:
        db.add(Trade(
            backtest_run_id=run.id,
            entry_time=t.entry_time.to_pydatetime(), exit_time=t.exit_time.to_pydatetime(),
            direction=TradeDirection.LONG if t.direction > 0 else TradeDirection.SHORT,
            entry_price=t.entry_price, exit_price=t.exit_price, quantity=t.quantity,
            pnl=t.pnl, commission=t.commission, slippage=t.slippage_cost,
        ))
    await db.commit()
    await db.refresh(run)
    return BacktestRunResponse.model_validate(run)


@router.get("", response_model=List[BacktestRunResponse], summary="List your backtest runs")
async def list_runs(
    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> List[BacktestRunResponse]:
    rows = (await db.execute(
        select(BacktestRun).where(BacktestRun.user_id == current_user.id)
        .order_by(BacktestRun.created_at.desc()).offset(offset).limit(limit)
    )).scalars().all()
    return [BacktestRunResponse.model_validate(r) for r in rows]


async def _get_run(db: AsyncSession, run_id: uuid.UUID, user: User) -> BacktestRun:
    run = (await db.execute(
        select(BacktestRun).where(BacktestRun.id == run_id, BacktestRun.user_id == user.id)
    )).scalar_one_or_none()
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Backtest run not found")
    return run


@router.get("/{run_id}", response_model=BacktestRunResponse, summary="Get a backtest run")
async def get_run(run_id: uuid.UUID, current_user: User = Depends(get_current_user),
                  db: AsyncSession = Depends(get_db)) -> BacktestRunResponse:
    return BacktestRunResponse.model_validate(await _get_run(db, run_id, current_user))


@router.get("/{run_id}/trades", response_model=List[TradeResponse], summary="List trades of a run")
async def get_trades(run_id: uuid.UUID, current_user: User = Depends(get_current_user),
                     db: AsyncSession = Depends(get_db)) -> List[TradeResponse]:
    await _get_run(db, run_id, current_user)
    rows = (await db.execute(
        select(Trade).where(Trade.backtest_run_id == run_id).order_by(Trade.entry_time)
    )).scalars().all()
    return [TradeResponse.model_validate(t) for t in rows]
