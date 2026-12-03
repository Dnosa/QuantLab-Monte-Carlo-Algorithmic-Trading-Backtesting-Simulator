"""Prop firm profile and simulation result database models."""

import uuid
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from sqlalchemy import (
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import BaseModel

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.monte_carlo import MonteCarloRun

JSONType = JSON().with_variant(JSONB, "postgresql")


class PropFirmProfile(BaseModel):
    """Evaluation challenge rules and risk parameters for proprietary trading firms."""

    __tablename__ = "prop_firm_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        index=True,
    )
    account_size: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )
    profit_target_pct: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )
    max_daily_drawdown_pct: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )
    max_total_drawdown_pct: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )
    time_limit_days: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    min_trading_days: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    rules: Mapped[Dict[str, Any]] = mapped_column(
        JSONType,
        default=dict,
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="prop_firm_profiles",
    )
    simulation_results: Mapped[List["SimulationResult"]] = relationship(
        "SimulationResult",
        back_populates="prop_firm_profile",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<PropFirmProfile {self.name} (${self.account_size:,.0f})>"


class SimulationResult(BaseModel):
    """Computed evaluation result linking Monte Carlo paths to prop firm pass rates."""

    __tablename__ = "simulation_results"

    monte_carlo_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("monte_carlo_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    prop_firm_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("prop_firm_profiles.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    result_type: Mapped[str] = mapped_column(
        String(50),
        default="prop_firm_challenge",
        nullable=False,
        index=True,
    )
    data: Mapped[Dict[str, Any]] = mapped_column(
        JSONType,
        default=dict,
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="simulation_results",
    )
    monte_carlo_run: Mapped[Optional["MonteCarloRun"]] = relationship(
        "MonteCarloRun",
        back_populates="simulation_results",
    )
    prop_firm_profile: Mapped[Optional["PropFirmProfile"]] = relationship(
        "PropFirmProfile",
        back_populates="simulation_results",
    )

    def __repr__(self) -> str:
        return f"<SimulationResult {self.id} type={self.result_type}>"
