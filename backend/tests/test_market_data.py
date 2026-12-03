"""Tests for market data upload, validation pipeline, and dataset management."""

import io
import pandas as pd
import pytest
from httpx import AsyncClient

from app.services.market_data import validate_ohlcv_data


@pytest.mark.asyncio
async def test_csv_upload_valid_data(
    client: AsyncClient, auth_headers: dict, sample_csv_bytes: bytes
) -> None:
    """Verify uploading a valid CSV creates dataset and returns valid report."""
    files = {"file": ("eurusd_1h.csv", sample_csv_bytes, "text/csv")}
    response = await client.post(
        "/api/v1/market-data/upload",
        files=files,
        headers=auth_headers,
    )
    assert response.status_code == 201

    data = response.json()
    assert "dataset" in data
    assert "validation" in data
    assert data["validation"]["is_valid"] is True
    assert data["validation"]["total_rows"] == 100
    assert data["dataset"]["row_count"] == 100


@pytest.mark.asyncio
async def test_excel_upload_valid_data(
    client: AsyncClient, auth_headers: dict, sample_excel_bytes: bytes
) -> None:
    """Verify uploading a valid Excel (.xlsx) file processes correctly."""
    files = {
        "file": (
            "btcusdt_1h.xlsx",
            sample_excel_bytes,
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    }
    response = await client.post(
        "/api/v1/market-data/upload",
        files=files,
        headers=auth_headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["validation"]["is_valid"] is True
    assert data["validation"]["total_rows"] == 100


def test_ohlc_validation_high_less_than_low() -> None:
    """Verify validation fails when candle high < low."""
    df = pd.DataFrame([
        {
            "timestamp": "2024-01-01T00:00:00Z",
            "open": 100.0,
            "high": 95.0,  # Invalid: high is less than low and open
            "low": 98.0,
            "close": 99.0,
            "volume": 1000,
        }
    ])
    is_valid, status, report, _ = validate_ohlcv_data(df)
    assert is_valid is False
    assert status.value == "invalid"
    issue_codes = [issue["code"] for issue in report["issues"]]
    assert "HIGH_LESS_THAN_LOW" in issue_codes or "HIGH_LESS_THAN_OPEN_CLOSE" in issue_codes


def test_ohlc_validation_duplicate_timestamps() -> None:
    """Verify validation detects duplicate timestamps and removes duplicates."""
    df = pd.DataFrame([
        {
            "timestamp": "2024-01-01T00:00:00Z",
            "open": 100.0,
            "high": 105.0,
            "low": 98.0,
            "close": 102.0,
            "volume": 500,
        },
        {
            "timestamp": "2024-01-01T00:00:00Z",  # Duplicate timestamp
            "open": 102.0,
            "high": 106.0,
            "low": 99.0,
            "close": 104.0,
            "volume": 600,
        },
        {
            "timestamp": "2024-01-01T01:00:00Z",
            "open": 104.0,
            "high": 108.0,
            "low": 103.0,
            "close": 107.0,
            "volume": 700,
        },
    ])
    is_valid, status, report, cleaned = validate_ohlcv_data(df)
    assert is_valid is True
    assert status.value == "warning"
    assert report["summary"]["duplicate_count"] == 1
    assert len(cleaned) == 2


def test_ohlc_validation_timezone_normalization() -> None:
    """Verify naive and localized timestamps are normalized to UTC."""
    df = pd.DataFrame([
        {
            "timestamp": "2024-01-01 10:00:00",  # Naive timestamp
            "open": 50.0,
            "high": 55.0,
            "low": 48.0,
            "close": 52.0,
            "volume": 100,
        }
    ])
    is_valid, _, report, cleaned = validate_ohlcv_data(df)
    assert is_valid is True
    assert cleaned["timestamp"].dt.tz is not None
    assert str(cleaned["timestamp"].dt.tz) == "UTC"


def test_ohlc_validation_missing_required_column() -> None:
    """Verify validation fails if mandatory OHLC column is missing."""
    df = pd.DataFrame([
        {
            "timestamp": "2024-01-01T00:00:00Z",
            "open": 100.0,
            # Missing high, low, close
            "volume": 500,
        }
    ])
    is_valid, status, report, _ = validate_ohlcv_data(df)
    assert is_valid is False
    assert status.value == "invalid"
    issue_codes = [issue["code"] for issue in report["issues"]]
    assert "MISSING_COLUMNS" in issue_codes


@pytest.mark.asyncio
async def test_list_and_delete_datasets(
    client: AsyncClient, auth_headers: dict, sample_csv_bytes: bytes
) -> None:
    """Verify listing user datasets and subsequently deleting one."""
    # 1. Upload dataset
    files = {"file": ("test_list.csv", sample_csv_bytes, "text/csv")}
    upload_res = await client.post(
        "/api/v1/market-data/upload",
        files=files,
        headers=auth_headers,
    )
    dataset_id = upload_res.json()["dataset"]["id"]

    # 2. List datasets
    list_res = await client.get("/api/v1/market-data/datasets", headers=auth_headers)
    assert list_res.status_code == 200
    list_data = list_res.json()
    assert list_data["total"] >= 1
    ids = [item["id"] for item in list_data["items"]]
    assert dataset_id in ids

    # 3. Get single dataset
    get_res = await client.get(
        f"/api/v1/market-data/datasets/{dataset_id}", headers=auth_headers
    )
    assert get_res.status_code == 200
    assert get_res.json()["id"] == dataset_id

    # 4. Delete dataset
    del_res = await client.delete(
        f"/api/v1/market-data/datasets/{dataset_id}", headers=auth_headers
    )
    assert del_res.status_code == 204

    # 5. Confirm 404 after deletion
    get_after = await client.get(
        f"/api/v1/market-data/datasets/{dataset_id}", headers=auth_headers
    )
    assert get_after.status_code == 404
