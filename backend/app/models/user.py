"""User database model."""

from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import BaseModel

if TYPE_CHECKING:
    from app.models.instrument import Instrument
    from app.models.dataset import HistoricalDataset
    from app.models.strategy import Strategy
    from app.models.backtest import BacktestConfig, BacktestRun
    from app.models.monte_carlo import MonteCarloRun
    from app.models.prop_firm import PropFirmProfile, SimulationResult


class User(BaseModel):
    """User account entity for authentication and resource ownership."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    display_name: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    # Relationships - User data isolation
    instruments: Mapped[List["Instrument"]] = relationship(
        "Instrument",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    datasets: Mapped[List["HistoricalDataset"]] = relationship(
        "HistoricalDataset",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    strategies: Mapped[List["Strategy"]] = relationship(
        "Strategy",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    backtest_configs: Mapped[List["BacktestConfig"]] = relationship(
        "BacktestConfig",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    backtest_runs: Mapped[List["BacktestRun"]] = relationship(
        "BacktestRun",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    monte_carlo_runs: Mapped[List["MonteCarloRun"]] = relationship(
        "MonteCarloRun",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    prop_firm_profiles: Mapped[List["PropFirmProfile"]] = relationship(
        "PropFirmProfile",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    simulation_results: Mapped[List["SimulationResult"]] = relationship(
        "SimulationResult",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<User {self.email}>"
