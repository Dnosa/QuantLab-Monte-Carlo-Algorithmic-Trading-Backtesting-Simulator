"""Financial instrument database model."""

import enum
import uuid
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import Enum as SQLEnum, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import BaseModel

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.dataset import HistoricalDataset


class AssetClass(str, enum.Enum):
    """Supported asset classes for trading instruments."""

    FOREX = "forex"
    CRYPTO = "crypto"
    INDICES = "indices"
    STOCKS = "stocks"
    COMMODITIES = "commodities"


class Instrument(BaseModel):
    """Financial instrument definition owned by a user."""

    __tablename__ = "instruments"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    symbol: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )
    asset_class: Mapped[AssetClass] = mapped_column(
        SQLEnum(AssetClass, name="asset_class_enum", native_enum=False, values_callable=lambda e: [m.value for m in e]),
        nullable=False,
    )
    exchange: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    timezone: Mapped[str] = mapped_column(
        String(50),
        default="UTC",
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="instruments",
    )
    datasets: Mapped[List["HistoricalDataset"]] = relationship(
        "HistoricalDataset",
        back_populates="instrument",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_instruments_user_symbol", "user_id", "symbol"),
    )

    def __repr__(self) -> str:
        return f"<Instrument {self.symbol} ({self.asset_class.value})>"

