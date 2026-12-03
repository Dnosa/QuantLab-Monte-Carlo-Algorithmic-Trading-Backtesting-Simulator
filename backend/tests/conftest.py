"""Pytest configuration, async test fixtures, database lifecycle, and sample data generators."""

import io
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import AsyncGenerator, Dict, Tuple

import numpy as np
import pandas as pd
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

# Set test environment variables before importing app
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["DEBUG"] = "true"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-unit-testing-quantlab-backend"

from app.api.deps import get_db
from app.config import settings
from app.main import app
from app.models.base import Base
from app.models.user import User
from app.utils.security import create_access_token, get_password_hash

# Create async test engine for SQLite
test_engine = create_async_engine(
    "sqlite+aiosqlite:///:memory:",
    connect_args={"check_same_thread": False},
)

TestingSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create in-memory SQLite schema and yield an isolated database session per test."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestingSessionLocal() as session:
        yield session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Provide an async HTTP test client with database dependency override."""
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def test_user(db_session: AsyncSession) -> User:
    """Create and return a confirmed test user in the database."""
    user = User(
        id=uuid.uuid4(),
        email="trader@quantlab.io",
        hashed_password=get_password_hash("StrongSecret123!"),
        display_name="Quantitative Trader",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture(scope="function")
def auth_headers(test_user: User) -> Dict[str, str]:
    """Generate authorization headers with valid bearer token for test user."""
    token = create_access_token(subject=str(test_user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="function")
def sample_ohlcv_dataframe() -> pd.DataFrame:
    """Generate synthetic OHLCV dataset conforming strictly to candle integrity rules."""
    base_time = datetime(2024, 1, 1, 9, 30, tzinfo=timezone.utc)
    rows = []
    current_price = 100.0

    for i in range(100):
        t = base_time + timedelta(hours=i)
        # Consistent OHLC logic: open -> high -> low -> close
        op = round(current_price + (i % 5 - 2) * 0.5, 2)
        cl = round(op + ((i * 3) % 7 - 3) * 0.4, 2)
        hi = round(max(op, cl) + 1.25, 2)
        lo = round(min(op, cl) - 1.10, 2)
        vol = 1000 + (i * 25)
        rows.append({
            "timestamp": t.isoformat(),
            "open": op,
            "high": hi,
            "low": lo,
            "close": cl,
            "volume": vol,
        })
        current_price = cl

    return pd.DataFrame(rows)


@pytest.fixture(scope="function")
def sample_csv_bytes(sample_ohlcv_dataframe: pd.DataFrame) -> bytes:
    """Generate in-memory CSV file bytes for valid OHLCV testing."""
    return sample_ohlcv_dataframe.to_csv(index=False).encode("utf-8")


@pytest.fixture(scope="function")
def sample_excel_bytes(sample_ohlcv_dataframe: pd.DataFrame) -> bytes:
    """Generate in-memory Excel (.xlsx) file bytes for valid OHLCV testing."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        sample_ohlcv_dataframe.to_excel(writer, index=False)
    return buffer.getvalue()
