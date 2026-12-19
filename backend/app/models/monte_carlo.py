"""Monte Carlo simulation run database model."""

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from sqlalchemy import (
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import BaseModel

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.backtest import BacktestRun
    from app.models.prop_firm import SimulationResult

JSONType = JSON().with_variant(JSONB, "postgresql")


class MonteCarloStatus(str, enum.Enum):
    """Execution status for Monte Carlo simulation runs."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class MonteCarloRun(BaseModel):
    """Monte Carlo statistical simulation run for risk assessment."""

    __tablename__ = "monte_carlo_runs"

    backtest_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("backtest_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    num_simulations: Mapped[int] = mapped_column(
        Integer,
        default=1000,
        nullable=False,
    )
    confidence_levels: Mapped[List[float]] = mapped_column(
        JSONType,
        default=lambda: [0.90, 0.95, 0.99],
        nullable=False,
    )
    status: Mapped[MonteCarloStatus] = mapped_column(
        SQLEnum(MonteCarloStatus, name="monte_carlo_status_enum", native_enum=False, values_callable=lambda e: [m.value for m in e]),
        default=MonteCarloStatus.PENDING,
        nullable=False,
        index=True,
    )
    results: Mapped[Dict[str, Any]] = mapped_column(
        JSONType,
        default=dict,
        nullable=False,
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="monte_carlo_runs",
    )
    backtest_run: Mapped["BacktestRun"] = relationship(
        "BacktestRun",
        back_populates="monte_carlo_runs",
    )
    simulation_results: Mapped[List["SimulationResult"]] = relationship(
        "SimulationResult",
        back_populates="monte_carlo_run",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<MonteCarloRun {self.id} simulations={self.num_simulations} status={self.status.value}>"

