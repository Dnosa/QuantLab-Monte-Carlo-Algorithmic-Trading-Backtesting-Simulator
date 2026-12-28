"""Prop-firm endpoints: user-defined challenge profiles and challenge simulation."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.engine.prop_firm import (
    MAX_SIMULATIONS,
    ChallengeRules,
    PropFirmInputError,
    build_risk_plan,
    monte_carlo,
    replay,
)
from app.models.backtest import BacktestRun, BacktestStatus
from app.models.prop_firm import PropFirmProfile, SimulationResult
from app.models.trade import Trade
from app.models.user import User

router = APIRouter()

ASSUMPTIONS = [
    "Rules are the ones you defined; QuantLab does not assume any specific firm's rulebook.",
    "Each trade's backtest return on equity is applied to the challenge balance when the trade closes.",
    "Only realised P&L is modelled; floating (intra-trade) drawdown is not checked, which is optimistic.",
    "Days are UTC calendar days counted from the first trade; the daily limit uses the balance at the start of the day.",
    "Monte Carlo keeps the observed trade-closing days and re-samples the returns across them.",
    "A path that runs out of trades before passing or breaching is 'incomplete', not a pass or a fail.",
]


class ProfileIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    account_size: float = Field(..., gt=0)
    profit_target_pct: float = Field(..., gt=0, le=1000)
    max_daily_drawdown_pct: float = Field(..., gt=0, le=100)
    max_total_drawdown_pct: float = Field(..., gt=0, le=100)
    trailing_drawdown: bool = False
    time_limit_days: Optional[int] = Field(None, ge=1, le=3650)
    min_trading_days: int = Field(0, ge=0, le=365)


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    account_size: float
    profit_target_pct: float
    max_daily_drawdown_pct: float
    max_total_drawdown_pct: float
    time_limit_days: Optional[int]
    min_trading_days: int
    rules: Dict[str, Any]


class SimulateIn(BaseModel):
    backtest_run_id: uuid.UUID
    profile_id: uuid.UUID
    num_simulations: int = Field(1000, ge=1, le=MAX_SIMULATIONS)
    method: str = Field("bootstrap", pattern="^(bootstrap|shuffle)$")
    seed: Optional[int] = Field(None, ge=0)


class SimulationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    prop_firm_profile_id: Optional[uuid.UUID]
    result_type: str
    data: Dict[str, Any]
    created_at: datetime


def _rules(p: PropFirmProfile) -> ChallengeRules:
    return ChallengeRules(
        account_size=p.account_size,
        profit_target=p.profit_target_pct / 100.0,
        max_daily_loss=p.max_daily_drawdown_pct / 100.0,
        max_total_loss=p.max_total_drawdown_pct / 100.0,
        trailing_drawdown=bool((p.rules or {}).get("trailing_drawdown", False)),
        time_limit_days=p.time_limit_days,
        min_trading_days=p.min_trading_days,
    )


def _utc_date(ts: datetime):
    t = pd.Timestamp(ts)
    t = t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
    return t.date()


@router.post("/profiles", response_model=ProfileOut, status_code=status.HTTP_201_CREATED,
             summary="Create a challenge profile with your own rules")
async def create_profile(body: ProfileIn, current_user: User = Depends(get_current_user),
                         db: AsyncSession = Depends(get_db)) -> ProfileOut:
    profile = PropFirmProfile(
        user_id=current_user.id, name=body.name, account_size=body.account_size,
        profit_target_pct=body.profit_target_pct,
        max_daily_drawdown_pct=body.max_daily_drawdown_pct,
        max_total_drawdown_pct=body.max_total_drawdown_pct,
        time_limit_days=body.time_limit_days, min_trading_days=body.min_trading_days,
        rules={"trailing_drawdown": body.trailing_drawdown},
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return ProfileOut.model_validate(profile)


@router.get("/profiles", response_model=List[ProfileOut], summary="List your challenge profiles")
async def list_profiles(current_user: User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_db)) -> List[ProfileOut]:
    rows = (await db.execute(
        select(PropFirmProfile).where(PropFirmProfile.user_id == current_user.id)
        .order_by(PropFirmProfile.created_at.desc())
    )).scalars().all()
    return [ProfileOut.model_validate(r) for r in rows]


@router.delete("/profiles/{profile_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Delete a challenge profile")
async def delete_profile(profile_id: uuid.UUID, current_user: User = Depends(get_current_user),
                         db: AsyncSession = Depends(get_db)) -> None:
    profile = (await db.execute(
        select(PropFirmProfile).where(PropFirmProfile.id == profile_id,
                                      PropFirmProfile.user_id == current_user.id)
    )).scalar_one_or_none()
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    await db.delete(profile)
    await db.commit()


def _direction_summary(trades: List[Trade]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for side in ("long", "short"):
        pnls = [float(t.pnl) for t in trades if t.direction.value == side]
        if not pnls:
            continue
        wins = [p for p in pnls if p > 0]
        losses = [-p for p in pnls if p < 0]
        gl = sum(losses)
        out[side] = {
            "count": len(pnls),
            "win_rate": len(wins) / len(pnls),
            "net_pnl": sum(pnls),
            "profit_factor": (sum(wins) / gl) if gl > 0 else None,
            "avg_quantity": sum(float(t.quantity) for t in trades if t.direction.value == side) / len(pnls),
        }
    return out


@router.post("/simulate", response_model=SimulationOut, status_code=status.HTTP_201_CREATED,
             summary="Replay a backtest's trades against a challenge and estimate the pass probability")
async def simulate(body: SimulateIn, current_user: User = Depends(get_current_user),
                   db: AsyncSession = Depends(get_db)) -> SimulationOut:
    run = (await db.execute(
        select(BacktestRun).where(BacktestRun.id == body.backtest_run_id,
                                  BacktestRun.user_id == current_user.id)
    )).scalar_one_or_none()
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Backtest run not found")
    if run.status != BacktestStatus.COMPLETED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Backtest run is not completed")
    profile = (await db.execute(
        select(PropFirmProfile).where(PropFirmProfile.id == body.profile_id,
                                      PropFirmProfile.user_id == current_user.id)
    )).scalar_one_or_none()
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")

    trades = (await db.execute(
        select(Trade).where(Trade.backtest_run_id == run.id).order_by(Trade.exit_time, Trade.entry_time)
    )).scalars().all()
    returns = run.results.get("trade_returns", [])
    if len(trades) != len(returns):
        raise HTTPException(status.HTTP_409_CONFLICT, "Stored trades and returns are inconsistent")
    if len(trades) < 2:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            "At least 2 trades are required to simulate a challenge")

    dates = [_utc_date(t.exit_time) for t in trades]
    start = dates[0]
    days = [(d - start).days for d in dates]
    rules = _rules(profile)
    dir_summary = _direction_summary(list(trades))
    try:
        hist = replay(days, returns, rules)
        mc = monte_carlo(days, returns, rules, num_simulations=body.num_simulations,
                         method=body.method, seed=body.seed)
        risk_plan = build_risk_plan(
            days,
            returns,
            rules,
            num_simulations=min(body.num_simulations, 2000),
            method=body.method,
            seed=body.seed,
            direction_summary=dir_summary,
        )
    except PropFirmInputError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    warnings: List[str] = []
    if len(trades) < 30:
        warnings.append(f"Only {len(trades)} trades - the pass probability is not statistically reliable.")
    data = {
        "backtest_run_id": str(run.id),
        "profile": {
            "name": profile.name, "account_size": profile.account_size,
            "profit_target_pct": profile.profit_target_pct,
            "max_daily_drawdown_pct": profile.max_daily_drawdown_pct,
            "max_total_drawdown_pct": profile.max_total_drawdown_pct,
            "trailing_drawdown": rules.trailing_drawdown,
            "time_limit_days": profile.time_limit_days,
            "min_trading_days": profile.min_trading_days,
        },
        "historical_replay": hist,
        "monte_carlo": mc,
        "risk_plan": risk_plan,
        "warnings": warnings,
        "assumptions": ASSUMPTIONS,
    }
    sim = SimulationResult(user_id=current_user.id, prop_firm_profile_id=profile.id,
                           result_type="prop_firm_challenge", data=data)
    db.add(sim)
    await db.commit()
    await db.refresh(sim)
    return SimulationOut.model_validate(sim)


@router.get("/simulations", response_model=List[SimulationOut], summary="List your challenge simulations")
async def list_simulations(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                           current_user: User = Depends(get_current_user),
                           db: AsyncSession = Depends(get_db)) -> List[SimulationOut]:
    rows = (await db.execute(
        select(SimulationResult).where(SimulationResult.user_id == current_user.id,
                                       SimulationResult.result_type == "prop_firm_challenge")
        .order_by(SimulationResult.created_at.desc()).offset(offset).limit(limit)
    )).scalars().all()
    return [SimulationOut.model_validate(r) for r in rows]


@router.get("/simulations/{sim_id}", response_model=SimulationOut, summary="Get a challenge simulation")
async def get_simulation(sim_id: uuid.UUID, current_user: User = Depends(get_current_user),
                         db: AsyncSession = Depends(get_db)) -> SimulationOut:
    sim = (await db.execute(
        select(SimulationResult).where(SimulationResult.id == sim_id,
                                       SimulationResult.user_id == current_user.id)
    )).scalar_one_or_none()
    if sim is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Simulation not found")
    return SimulationOut.model_validate(sim)
