"""Historical dataset database model."""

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
    String,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import BaseModel

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.instrument import Instrument
    from app.models.backtest import BacktestConfig


class ValidationStatus(str, enum.Enum):
    """Validation outcome for uploaded OHLCV datasets."""

    PENDING = "pending"
    VALID = "valid"
    INVALID = "invalid"
    WARNING = "warning"


# Universal JSON type that uses JSONB on PostgreSQL and JSON on SQLite
JSONType = JSON().with_variant(JSONB, "postgresql")


class HistoricalDataset(BaseModel):
    """Historical market OHLCV candle dataset metadata and file references."""

    __tablename__ = "historical_datasets"

    instrument_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    timeframe: Mapped[str] = mapped_column(
        String(20),
        default="1d",
        nullable=False,
        index=True,
    )
    start_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )
    end_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )
    row_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    file_path: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )
    original_file_path: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    validation_status: Mapped[ValidationStatus] = mapped_column(
        SQLEnum(ValidationStatus, name="validation_status_enum", native_enum=False, values_callable=lambda e: [m.value for m in e]),
        default=ValidationStatus.PENDING,
        nullable=False,
        index=True,
    )
    validation_report: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONType,
        nullable=True,
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="datasets",
    )
    instrument: Mapped[Optional["Instrument"]] = relationship(
        "Instrument",
        back_populates="datasets",
    )
    backtest_configs: Mapped[List["BacktestConfig"]] = relationship(
        "BacktestConfig",
        back_populates="dataset",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_datasets_user_timeframe", "user_id", "timeframe"),
    )

    def __repr__(self) -> str:
        return f"<HistoricalDataset {self.id} ({self.timeframe}) status={self.validation_status.value}>"

