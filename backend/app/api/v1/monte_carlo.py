"""Monte Carlo endpoints operating on the trades of a completed backtest run."""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.engine.monte_carlo import MAX_SIMULATIONS, MonteCarloInputError, run_monte_carlo
from app.models.backtest import BacktestRun, BacktestStatus
from app.models.monte_carlo import MonteCarloRun, MonteCarloStatus
from app.models.user import User

router = APIRouter()


class MonteCarloRequest(BaseModel):
    backtest_run_id: uuid.UUID
    num_simulations: int = Field(1000, ge=1, le=MAX_SIMULATIONS)
    method: str = Field("bootstrap", pattern="^(bootstrap|shuffle)$")
    seed: Optional[int] = Field(None, ge=0)
    confidence_levels: List[float] = Field(default_factory=lambda: [0.90, 0.95, 0.99])
    ruin_drawdown: float = Field(0.5, gt=0, le=1)


class MonteCarloResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    backtest_run_id: uuid.UUID
    num_simulations: int
    confidence_levels: List[float]
    status: MonteCarloStatus
    results: Dict[str, Any]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]


@router.post("/run", response_model=MonteCarloResponse, status_code=status.HTTP_201_CREATED,
             summary="Run a Monte Carlo robustness analysis on a completed backtest")
async def run_mc(body: MonteCarloRequest, current_user: User = Depends(get_current_user),
                 db: AsyncSession = Depends(get_db)) -> MonteCarloResponse:
    bt = (await db.execute(
        select(BacktestRun).where(BacktestRun.id == body.backtest_run_id,
                                  BacktestRun.user_id == current_user.id)
    )).scalar_one_or_none()
    if bt is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Backtest run not found")
    if bt.status != BacktestStatus.COMPLETED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Backtest run is not completed")

    started = datetime.now(timezone.utc)
    try:
        initial = float(bt.results["metrics"]["initial_capital"])
        results = run_monte_carlo(
            bt.results.get("trade_returns", []), initial_capital=initial,
            num_simulations=body.num_simulations, method=body.method, seed=body.seed,
            confidence_levels=body.confidence_levels, ruin_drawdown=body.ruin_drawdown,
        )
    except MonteCarloInputError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    mc = MonteCarloRun(
        backtest_run_id=bt.id, user_id=current_user.id, num_simulations=body.num_simulations,
        confidence_levels=body.confidence_levels, status=MonteCarloStatus.COMPLETED,
        results=results, started_at=started, completed_at=datetime.now(timezone.utc),
    )
    db.add(mc)
    await db.commit()
    await db.refresh(mc)
    return MonteCarloResponse.model_validate(mc)


@router.get("/{mc_id}", response_model=MonteCarloResponse, summary="Get a Monte Carlo run")
async def get_mc(mc_id: uuid.UUID, current_user: User = Depends(get_current_user),
                 db: AsyncSession = Depends(get_db)) -> MonteCarloResponse:
    mc = (await db.execute(
        select(MonteCarloRun).where(MonteCarloRun.id == mc_id, MonteCarloRun.user_id == current_user.id)
    )).scalar_one_or_none()
    if mc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Monte Carlo run not found")
    return MonteCarloResponse.model_validate(mc)
