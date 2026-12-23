"""Backtest endpoints: run a strategy on a validated dataset and retrieve results."""

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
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
from app.services.mt5_import import MT5_IMPORT_ASSUMPTIONS, MT5ImportError, parse_mt5_upload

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


def _strategy_name(strategy_type: str, parameters: Dict[str, Any]) -> str:
    """Deterministic strategy name guaranteed to fit within VARCHAR(150)."""
    compact = json.dumps(parameters, sort_keys=True, separators=(",", ":"))
    full = f"{strategy_type} {compact}"
    if len(full) <= 140:
        return full
    digest = hashlib.sha1(compact.encode("utf-8")).hexdigest()[:10]
    prefix = f"{strategy_type} [{digest}] "
    return f"{prefix}{compact[: 139 - len(prefix)]}…"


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

    name = _strategy_name(body.strategy_type, body.parameters)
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


@router.post(
    "/import-mt5",
    response_model=BacktestRunResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Import a MetaTrader 5 Strategy Tester / History report (.xlsx, .html, .csv) as a backtest run",
)
async def import_mt5_endpoint(
    file: UploadFile = File(..., description="MT5 report (.xlsx, .html, .htm) or closed-trade CSV (.csv)"),
    initial_capital: Optional[float] = Form(None, gt=0, description="Optional override for initial deposit"),
    strategy_name: Optional[str] = Form(None, max_length=100, description="Optional custom label for this EA/run"),
    trading_days_per_year: float = Form(252.0, gt=0, le=366),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> BacktestRunResponse:
    if not file.filename:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Filename is required")

    raw = await file.read()
    started = datetime.now(timezone.utc)
    try:
        parsed = parse_mt5_upload(
            raw,
            file.filename,
            initial_capital=initial_capital,
            strategy_name=strategy_name,
            trading_days_per_year=trading_days_per_year,
        )
    except MT5ImportError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    params: Dict[str, Any] = {
        "source_file": file.filename,
        "format": parsed.source_format,
    }
    if parsed.symbol:
        params["symbol"] = parsed.symbol

    s_type = parsed.strategy_label
    name = _strategy_name(s_type, params)
    strategy = (await db.execute(
        select(Strategy).where(
            Strategy.user_id == current_user.id,
            Strategy.name == name,
            Strategy.strategy_type == s_type,
        )
    )).scalars().first()
    if strategy is None:
        strategy = Strategy(
            user_id=current_user.id,
            name=name,
            strategy_type=s_type,
            parameters=params,
        )
        db.add(strategy)
        await db.flush()

    config = BacktestConfig(
        strategy_id=strategy.id,
        dataset_id=None,
        user_id=current_user.id,
        start_date=parsed.trades[0].entry_time.to_pydatetime(),
        end_date=parsed.trades[-1].exit_time.to_pydatetime(),
        initial_capital=parsed.initial_capital,
        commission_rate=0.0,
        slippage_rate=0.0,
        settings={
            "imported": True,
            "source_format": parsed.source_format,
            "trading_days_per_year": trading_days_per_year,
        },
    )
    db.add(config)
    await db.flush()

    idx = _downsample(len(parsed.equity))
    run = BacktestRun(
        config_id=config.id,
        user_id=current_user.id,
        status=BacktestStatus.COMPLETED,
        started_at=started,
        completed_at=datetime.now(timezone.utc),
        results={
            "strategy_type": s_type,
            "parameters": params,
            "timeframe": "1d",
            "bars_used": int(len(parsed.equity)),
            "metrics": parsed.metrics,
            "equity_curve": {
                "timestamps": [parsed.equity.index[i].isoformat() for i in idx],
                "values": [float(parsed.equity.iloc[i]) for i in idx],
            },
            "trade_returns": [t.return_pct for t in parsed.trades],
            "warnings": parsed.warnings,
            "assumptions": MT5_IMPORT_ASSUMPTIONS,
        },
    )
    db.add(run)
    await db.flush()

    for t in parsed.trades:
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


class AsyncBacktestResponse(BaseModel):
    run: BacktestRunResponse
    task_id: str


@router.post(
    "/run-async",
    response_model=AsyncBacktestResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue a backtest to run asynchronously on the Celery worker",
)
async def run_backtest_async_endpoint(
    body: BacktestRunRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AsyncBacktestResponse:
    from app.tasks.worker import run_backtest_job, update_task_state

    ds = (await db.execute(
        select(HistoricalDataset).where(
            HistoricalDataset.id == body.dataset_id,
            HistoricalDataset.user_id == current_user.id,
        )
    )).scalar_one_or_none()
    if ds is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found")
    if ds.validation_status == ValidationStatus.INVALID:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Dataset failed validation and cannot be backtested",
        )

    # Validate timeframe & strategy name early so bad requests fail immediately
    try:
        periods_per_year(ds.timeframe, body.trading_days_per_year)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    if body.strategy_type not in EA_STRATEGY_REGISTRY and body.strategy_type != "sma_crossover":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unknown strategy_type '{body.strategy_type}'")

    start, end = _utc(body.start_date), _utc(body.end_date)
    name = _strategy_name(body.strategy_type, body.parameters)
    strategy = (await db.execute(
        select(Strategy).where(
            Strategy.user_id == current_user.id,
            Strategy.name == name,
            Strategy.strategy_type == body.strategy_type,
        )
    )).scalars().first()
    if strategy is None:
        strategy = Strategy(
            user_id=current_user.id,
            name=name,
            strategy_type=body.strategy_type,
            parameters=body.parameters,
        )
        db.add(strategy)
        await db.flush()

    config = BacktestConfig(
        strategy_id=strategy.id,
        dataset_id=ds.id,
        user_id=current_user.id,
        start_date=start.to_pydatetime() if start is not None else None,
        end_date=end.to_pydatetime() if end is not None else None,
        initial_capital=body.initial_capital,
        commission_rate=body.commission_rate,
        slippage_rate=body.slippage_rate,
        settings={
            "position_fraction": body.position_fraction,
            "trading_days_per_year": body.trading_days_per_year,
            "risk_free_rate": body.risk_free_rate,
        },
    )
    db.add(config)
    await db.flush()

    run = BacktestRun(
        config_id=config.id,
        user_id=current_user.id,
        status=BacktestStatus.PENDING,
        results={"strategy_type": body.strategy_type, "parameters": body.parameters, "timeframe": ds.timeframe},
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    try:
        async_res = run_backtest_job.delay(
            str(run.id),
            str(ds.file_path),
            ds.timeframe,
            body.strategy_type,
            body.parameters,
            body.initial_capital,
            body.commission_rate,
            body.slippage_rate,
            body.position_fraction,
            body.trading_days_per_year,
            body.risk_free_rate,
            start.isoformat() if start is not None else None,
            end.isoformat() if end is not None else None,
            ds.validation_status == ValidationStatus.WARNING,
        )
    except Exception as exc:
        run.status = BacktestStatus.FAILED
        run.error_message = f"Task broker unavailable: {exc}"
        await db.commit()
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Background worker broker (Redis) is unavailable. Use synchronous Run Backtest or start Redis + Celery.",
        ) from exc

    update_task_state(async_res.id, "pending", {"run_id": str(run.id)})
    return AsyncBacktestResponse(run=BacktestRunResponse.model_validate(run), task_id=async_res.id)


class CompareRequest(BaseModel):
    run_ids: List[uuid.UUID] = Field(..., min_length=2, max_length=10)


class CompareResponse(BaseModel):
    runs: List[Dict[str, Any]]
    normalized_equity: List[Dict[str, Any]]
    correlation_matrix: Dict[str, Any]


@router.post(
    "/compare",
    response_model=CompareResponse,
    summary="Compare 2 to 10 completed backtest runs side by side with correlation matrix",
)
async def compare_runs(
    body: CompareRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CompareResponse:
    # Deduplicate while preserving order
    unique_ids = list(dict.fromkeys(body.run_ids))
    if len(unique_ids) < 2:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Select at least 2 distinct runs to compare")

    rows = (await db.execute(
        select(BacktestRun).where(
            BacktestRun.id.in_(unique_ids),
            BacktestRun.user_id == current_user.id,
        )
    )).scalars().all()
    by_id = {r.id: r for r in rows}
    ordered: List[BacktestRun] = []
    for rid in unique_ids:
        r = by_id.get(rid)
        if r is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Backtest run {rid} not found")
        if r.status != BacktestStatus.COMPLETED:
            raise HTTPException(status.HTTP_409_CONFLICT, f"Backtest run {rid} is not completed")
        ordered.append(r)

    runs_out: List[Dict[str, Any]] = []
    curves_out: List[Dict[str, Any]] = []
    return_series: Dict[str, pd.Series] = {}

    for r in ordered:
        res = r.results or {}
        m = res.get("metrics", {})
        init_cap = float(m.get("initial_capital") or 10_000.0)
        label = f"{res.get('strategy_type', 'run')} ({str(r.id)[:6]})"
        runs_out.append({
            "id": str(r.id),
            "label": label,
            "strategy_type": res.get("strategy_type"),
            "parameters": res.get("parameters", {}),
            "timeframe": res.get("timeframe"),
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            "metrics": m,
        })
        eq = res.get("equity_curve", {})
        ts_list = eq.get("timestamps", [])
        vals = eq.get("values", [])
        norm_vals = [float(v) / init_cap * 100.0 for v in vals] if init_cap > 0 else []
        curves_out.append({"id": str(r.id), "label": label, "timestamps": ts_list, "values": norm_vals})
        if len(vals) >= 3:
            s = pd.Series(vals, index=pd.to_datetime(ts_list, utc=True)).pct_change().dropna()
            return_series[str(r.id)] = s

    # Pairwise Pearson correlation on exact overlapping timestamps (None if < 3 overlapping bars)
    labels = [x["label"] for x in runs_out]
    ids = [x["id"] for x in runs_out]
    matrix: List[List[Optional[float]]] = []
    for id_a in ids:
        row_vals: List[Optional[float]] = []
        for id_b in ids:
            if id_a == id_b:
                row_vals.append(1.0)
                continue
            sa, sb = return_series.get(id_a), return_series.get(id_b)
            if sa is None or sb is None:
                row_vals.append(None)
                continue
            joined = pd.concat([sa, sb], axis=1, join="inner").dropna()
            if len(joined) < 3:
                row_vals.append(None)
                continue
            corr = float(joined.iloc[:, 0].corr(joined.iloc[:, 1]))
            row_vals.append(corr if np.isfinite(corr) else None)
        matrix.append(row_vals)

    return CompareResponse(
        runs=runs_out,
        normalized_equity=curves_out,
        correlation_matrix={"labels": labels, "ids": ids, "values": matrix},
    )
