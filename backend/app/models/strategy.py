"""Strategy and StrategyParameter database models."""

import uuid
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from sqlalchemy import (
    Boolean,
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
    from app.models.backtest import BacktestConfig

JSONType = JSON().with_variant(JSONB, "postgresql")


class Strategy(BaseModel):
    """Quantitative trading strategy definition."""

    __tablename__ = "strategies"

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
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    strategy_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="custom",
    )
    parameters: Mapped[Dict[str, Any]] = mapped_column(
        JSONType,
        default=dict,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="strategies",
    )
    parameter_definitions: Mapped[List["StrategyParameter"]] = relationship(
        "StrategyParameter",
        back_populates="strategy",
        cascade="all, delete-orphan",
    )
    backtest_configs: Mapped[List["BacktestConfig"]] = relationship(
        "BacktestConfig",
        back_populates="strategy",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_strategies_user_name", "user_id", "name"),
    )

    def __repr__(self) -> str:
        return f"<Strategy {self.name} ({self.strategy_type})>"


class StrategyParameter(BaseModel):
    """Configurable parameter schema definition for a quantitative strategy."""

    __tablename__ = "strategy_parameters"

    strategy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("strategies.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    param_type: Mapped[str] = mapped_column(
        String(50),  # e.g., 'int', 'float', 'str', 'bool'
        nullable=False,
    )
    default_value: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    min_value: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    max_value: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    step: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    strategy: Mapped["Strategy"] = relationship(
        "Strategy",
        back_populates="parameter_definitions",
    )

    def __repr__(self) -> str:
        return f"<StrategyParameter {self.name} ({self.param_type})>"
