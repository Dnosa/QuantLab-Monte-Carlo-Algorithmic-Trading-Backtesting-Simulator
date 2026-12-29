"""Backtest configuration and run execution database models."""

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from sqlalchemy import (
    DateTime,
    Enum as SQLEnum,
    Float,
    ForeignKey,
    Index,
    JSON,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import BaseModel

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.strategy import Strategy
    from app.models.dataset import HistoricalDataset
    from app.models.trade import Trade
    from app.models.monte_carlo import MonteCarloRun

JSONType = JSON().with_variant(JSONB, "postgresql")


class BacktestStatus(str, enum.Enum):
    """Execution status for backtest runs."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class BacktestConfig(BaseModel):
    """Configuration parameters for running a backtest simulation."""

    __tablename__ = "backtest_configs"

    strategy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("strategies.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    dataset_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("historical_datasets.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    start_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    end_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    initial_capital: Mapped[float] = mapped_column(
        Float,
        default=10000.0,
        nullable=False,
    )
    commission_rate: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    slippage_rate: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    settings: Mapped[Dict[str, Any]] = mapped_column(
        JSONType,
        default=dict,
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="backtest_configs",
    )
    strategy: Mapped["Strategy"] = relationship(
        "Strategy",
        back_populates="backtest_configs",
    )
    dataset: Mapped["HistoricalDataset"] = relationship(
        "HistoricalDataset",
        back_populates="backtest_configs",
    )
    runs: Mapped[List["BacktestRun"]] = relationship(
        "BacktestRun",
        back_populates="config",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<BacktestConfig {self.id} strategy={self.strategy_id}>"


class BacktestRun(BaseModel):
    """Instance of a backtest execution run and its outcome."""

    __tablename__ = "backtest_runs"

    config_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("backtest_configs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[BacktestStatus] = mapped_column(
        SQLEnum(BacktestStatus, name="backtest_status_enum", native_enum=False, values_callable=lambda e: [m.value for m in e]),
        default=BacktestStatus.PENDING,
        nullable=False,
        index=True,
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    results: Mapped[Dict[str, Any]] = mapped_column(
        JSONType,
        default=dict,
        nullable=False,
    )
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="backtest_runs",
    )
    config: Mapped["BacktestConfig"] = relationship(
        "BacktestConfig",
        back_populates="runs",
    )
    trades: Mapped[List["Trade"]] = relationship(
        "Trade",
        back_populates="backtest_run",
        cascade="all, delete-orphan",
    )
    monte_carlo_runs: Mapped[List["MonteCarloRun"]] = relationship(
        "MonteCarloRun",
        back_populates="backtest_run",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<BacktestRun {self.id} status={self.status.value}>"

