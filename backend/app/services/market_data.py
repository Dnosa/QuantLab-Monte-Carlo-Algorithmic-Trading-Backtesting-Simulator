"""Market data ingestion, validation pipeline, and parquet persistence services."""

import io
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.dataset import HistoricalDataset, ValidationStatus


class MarketDataProvider(ABC):
    """Abstract base class for market data ingestion providers."""

    @abstractmethod
    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        start_date: datetime,
        end_date: datetime,
    ) -> pd.DataFrame:
        """Fetch OHLCV historical candlestick data."""
        pass

    @abstractmethod
    async def validate_data(self, df: pd.DataFrame) -> Tuple[bool, Dict[str, Any]]:
        """Validate candlestick data format and integrity."""
        pass


def detect_and_map_columns(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, str], List[str]]:
    """Detect and standardize OHLCV column names regardless of case or naming conventions."""
    column_mapping: Dict[str, str] = {}
    missing_required: List[str] = []

    # Mapping patterns
    patterns = {
        "timestamp": ["timestamp", "time", "datetime", "date", "ts", "dt"],
        "open": ["open", "o", "open_price"],
        "high": ["high", "h", "high_price"],
        "low": ["low", "l", "low_price"],
        "close": ["close", "c", "close_price"],
        "volume": ["volume", "vol", "v", "qty", "quantity"],
    }

    normalized_cols = {col.strip().lower(): col for col in df.columns}

    # Match canonical column to input column
    for canonical, candidates in patterns.items():
        matched = None
        for candidate in candidates:
            if candidate in normalized_cols:
                matched = normalized_cols[candidate]
                break
        if matched is not None:
            column_mapping[matched] = canonical
        elif canonical != "volume":  # Volume is optional, OHLC+T are required
            missing_required.append(canonical)

    renamed_df = df.rename(columns=column_mapping)
    return renamed_df, column_mapping, missing_required


def infer_timeframe_from_series(ts: pd.Series) -> Tuple[str, pd.Timedelta]:
    """Infer candlestick timeframe based on median time difference between consecutive rows."""
    if len(ts) < 2:
        return "1d", pd.Timedelta(days=1)

    diffs = ts.diff().dropna()
    diffs_positive = diffs[diffs > pd.Timedelta(0)]
    if diffs_positive.empty:
        return "1d", pd.Timedelta(days=1)

    median_delta = diffs_positive.median()
    seconds = int(median_delta.total_seconds())

    if seconds <= 0:
        return "1m", pd.Timedelta(minutes=1)
    elif seconds < 120:
        return "1m", pd.Timedelta(minutes=1)
    elif seconds < 600:
        return f"{max(1, seconds // 60)}m", pd.Timedelta(seconds=seconds)
    elif seconds < 3600:
        return f"{seconds // 60}m", pd.Timedelta(seconds=seconds)
    elif seconds < 86400:
        hours = max(1, seconds // 3600)
        return f"{hours}h", pd.Timedelta(hours=hours)
    elif seconds < 604800:
        days = max(1, seconds // 86400)
        return f"{days}d", pd.Timedelta(days=days)
    else:
        weeks = max(1, seconds // 604800)
        return f"{weeks}w", pd.Timedelta(weeks=weeks)


def validate_ohlcv_data(
    df: pd.DataFrame,
) -> Tuple[bool, ValidationStatus, Dict[str, Any], pd.DataFrame]:
    """Execute complete validation pipeline on raw OHLCV DataFrame.

    Checks performed:
    1. Column detection & mapping (timestamp, open, high, low, close, volume)
    2. Missing required columns
    3. Null / NaN value detection
    4. Numeric type coercion
    5. Non-positive price detection (price <= 0)
    6. OHLC integrity checks (high >= max(open, close), low <= min(open, close), high >= low)
    7. Duplicate timestamp identification & resolution
    8. Timestamp ordering & timezone normalization (UTC)
    9. Timeframe inference and unexpected gap/missing candle detection
    """
    issues: List[Dict[str, Any]] = []
    status = ValidationStatus.VALID
    is_valid = True

    if df.empty:
        return (
            False,
            ValidationStatus.INVALID,
            {
                "is_valid": False,
                "status": ValidationStatus.INVALID.value,
                "total_rows": 0,
                "issues": [
                    {
                        "severity": "error",
                        "code": "EMPTY_DATASET",
                        "message": "Uploaded dataset contains no data rows.",
                    }
                ],
                "summary": {},
            },
            df,
        )

    # 1. Column detection and mapping
    working_df, mapped_cols, missing_required = detect_and_map_columns(df.copy())
    if missing_required:
        issues.append({
            "severity": "error",
            "code": "MISSING_COLUMNS",
            "message": f"Dataset is missing required columns: {', '.join(missing_required)}",
        })
        return (
            False,
            ValidationStatus.INVALID,
            {
                "is_valid": False,
                "status": ValidationStatus.INVALID.value,
                "total_rows": len(df),
                "columns_mapped": mapped_cols,
                "issues": issues,
                "summary": {"missing_columns": missing_required},
            },
            working_df,
        )

    # 2. Timestamp parsing and UTC normalization
    try:
        working_df["timestamp"] = pd.to_datetime(working_df["timestamp"], utc=True)
    except Exception as e:
        issues.append({
            "severity": "error",
            "code": "TIMESTAMP_PARSE_FAILED",
            "message": f"Unable to parse timestamp column: {str(e)}",
        })
        return (
            False,
            ValidationStatus.INVALID,
            {
                "is_valid": False,
                "status": ValidationStatus.INVALID.value,
                "total_rows": len(df),
                "columns_mapped": mapped_cols,
                "issues": issues,
                "summary": {},
            },
            working_df,
        )

    # 3. Numeric conversion for price and volume columns
    price_cols = ["open", "high", "low", "close"]
    for col in price_cols:
        working_df[col] = pd.to_numeric(working_df[col], errors="coerce")

    if "volume" in working_df.columns:
        working_df["volume"] = pd.to_numeric(working_df["volume"], errors="coerce").fillna(0.0)
    else:
        working_df["volume"] = 0.0

    # 4. Null checks
    null_counts = working_df[["timestamp"] + price_cols].isnull().sum()
    if null_counts.any():
        total_nulls = int(null_counts.sum())
        issues.append({
            "severity": "error",
            "code": "NULL_VALUES_DETECTED",
            "message": f"Found {total_nulls} null/missing values in required columns.",
        })
        is_valid = False
        status = ValidationStatus.INVALID

    # 5. Non-positive prices check
    for col in price_cols:
        non_positive = working_df[working_df[col] <= 0]
        if not non_positive.empty:
            issues.append({
                "severity": "error",
                "code": "NON_POSITIVE_PRICE",
                "message": f"Found {len(non_positive)} non-positive values (<= 0) in column '{col}'.",
                "row_indices": non_positive.index.tolist()[:10],
            })
            is_valid = False
            status = ValidationStatus.INVALID

    # 6. OHLC integrity checks:
    # High must be >= Low
    hl_invalid = working_df[working_df["high"] < working_df["low"]]
    if not hl_invalid.empty:
        issues.append({
            "severity": "error",
            "code": "HIGH_LESS_THAN_LOW",
            "message": f"High price is less than low price on {len(hl_invalid)} candles.",
            "row_indices": hl_invalid.index.tolist()[:10],
        })
        is_valid = False
        status = ValidationStatus.INVALID

    # High must be >= max(Open, Close)
    max_oc = working_df[["open", "close"]].max(axis=1)
    h_max_invalid = working_df[working_df["high"] < max_oc]
    if not h_max_invalid.empty:
        issues.append({
            "severity": "error",
            "code": "HIGH_LESS_THAN_OPEN_CLOSE",
            "message": f"High price is less than open/close on {len(h_max_invalid)} candles.",
            "row_indices": h_max_invalid.index.tolist()[:10],
        })
        is_valid = False
        status = ValidationStatus.INVALID

    # Low must be <= min(Open, Close)
    min_oc = working_df[["open", "close"]].min(axis=1)
    l_min_invalid = working_df[working_df["low"] > min_oc]
    if not l_min_invalid.empty:
        issues.append({
            "severity": "error",
            "code": "LOW_GREATER_THAN_OPEN_CLOSE",
            "message": f"Low price is greater than open/close on {len(l_min_invalid)} candles.",
            "row_indices": l_min_invalid.index.tolist()[:10],
        })
        is_valid = False
        status = ValidationStatus.INVALID

    # 7. Duplicate timestamp identification
    duplicate_mask = working_df.duplicated(subset=["timestamp"], keep="first")
    num_duplicates = int(duplicate_mask.sum())
    if num_duplicates > 0:
        issues.append({
            "severity": "warning" if is_valid else "error",
            "code": "DUPLICATE_TIMESTAMPS",
            "message": f"Found {num_duplicates} duplicate timestamps. Redundant candles removed.",
            "row_indices": working_df[duplicate_mask].index.tolist()[:10],
        })
        working_df = working_df.drop_duplicates(subset=["timestamp"], keep="first")
        if status == ValidationStatus.VALID:
            status = ValidationStatus.WARNING

    # 8. Sort chronologically
    if not working_df["timestamp"].is_monotonic_increasing:
        issues.append({
            "severity": "warning",
            "code": "UNSORTED_TIMESTAMPS",
            "message": "Candles were not in ascending chronological order; sorted automatically.",
        })
        working_df = working_df.sort_values(by="timestamp").reset_index(drop=True)
        if status == ValidationStatus.VALID:
            status = ValidationStatus.WARNING
    else:
        working_df = working_df.reset_index(drop=True)

    # 9. Timeframe inference and gap detection
    inferred_tf, expected_delta = infer_timeframe_from_series(working_df["timestamp"])
    gaps_count = 0
    if len(working_df) > 1 and expected_delta > pd.Timedelta(0):
        diffs = working_df["timestamp"].diff().dropna()
        # Mark gaps when difference is larger than 1.5x expected timeframe
        gap_threshold = expected_delta * 1.5
        gaps = diffs[diffs > gap_threshold]
        gaps_count = len(gaps)
        if gaps_count > 0:
            issues.append({
                "severity": "warning",
                "code": "MISSING_CANDLE_GAPS",
                "message": f"Detected {gaps_count} time gaps larger than inferred timeframe '{inferred_tf}'.",
            })
            if status == ValidationStatus.VALID:
                status = ValidationStatus.WARNING

    # Metadata metrics
    start_date = working_df["timestamp"].min() if not working_df.empty else None
    end_date = working_df["timestamp"].max() if not working_df.empty else None

    # Filter to standard columns
    final_cols = ["timestamp", "open", "high", "low", "close", "volume"]
    working_df = working_df[[c for c in final_cols if c in working_df.columns]]

    report: Dict[str, Any] = {
        "is_valid": is_valid,
        "status": status.value,
        "total_rows": len(working_df),
        "start_date": start_date.isoformat() if start_date is not None else None,
        "end_date": end_date.isoformat() if end_date is not None else None,
        "inferred_timeframe": inferred_tf,
        "columns_mapped": mapped_cols,
        "issues": issues,
        "summary": {
            "duplicate_count": num_duplicates,
            "gap_count": gaps_count,
            "start_price": float(working_df["open"].iloc[0]) if not working_df.empty else None,
            "end_price": float(working_df["close"].iloc[-1]) if not working_df.empty else None,
            "min_price": float(working_df["low"].min()) if not working_df.empty else None,
            "max_price": float(working_df["high"].max()) if not working_df.empty else None,
        },
    }

    return is_valid, status, report, working_df


def save_to_parquet(df: pd.DataFrame, file_path: Path | str) -> None:
    """Save cleaned OHLCV DataFrame to compressed parquet format."""
    target_path = Path(file_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(
        str(target_path),
        engine="pyarrow",
        index=False,
        compression="snappy",
    )


async def process_upload(
    file_bytes: bytes,
    filename: str,
    user_id: uuid.UUID,
    db: AsyncSession,
    instrument_id: Optional[uuid.UUID] = None,
) -> Tuple[HistoricalDataset, Dict[str, Any]]:
    """Orchestrate file parsing, validation, storage, and database persistence."""
    # Check max file size
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum upload size of {settings.MAX_UPLOAD_SIZE_MB}MB",
        )

    ext = Path(filename).suffix.lower()
    if ext in [".csv", ".txt"]:
        try:
            df = pd.read_csv(io.BytesIO(file_bytes))
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to parse CSV file: {str(e)}",
            )
    elif ext in [".xlsx", ".xls"]:
        try:
            df = pd.read_excel(io.BytesIO(file_bytes))
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to parse Excel file: {str(e)}",
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Only CSV and Excel (.xlsx, .xls) are supported.",
        )

    # Run validation pipeline
    is_valid, validation_status, report, cleaned_df = validate_ohlcv_data(df)

    dataset_id = uuid.uuid4()
    # Save original raw uploaded file
    raw_filename = f"{dataset_id}_raw_{Path(filename).name}"
    raw_path = settings.upload_path / raw_filename
    with open(raw_path, "wb") as f:
        f.write(file_bytes)

    # Save cleaned data to Parquet
    parquet_filename = f"{dataset_id}.parquet"
    parquet_path = settings.parquet_path / parquet_filename
    save_to_parquet(cleaned_df, parquet_path)

    # Extract dates
    start_date = None
    end_date = None
    if report.get("start_date"):
        start_date = datetime.fromisoformat(report["start_date"])
    if report.get("end_date"):
        end_date = datetime.fromisoformat(report["end_date"])

    timeframe = report.get("inferred_timeframe") or "1d"

    dataset = HistoricalDataset(
        id=dataset_id,
        instrument_id=instrument_id,
        user_id=user_id,
        timeframe=timeframe,
        start_date=start_date,
        end_date=end_date,
        row_count=len(cleaned_df),
        file_path=str(parquet_path),
        original_file_path=str(raw_path),
        validation_status=validation_status,
        validation_report=report,
    )

    db.add(dataset)
    await db.commit()
    await db.refresh(dataset)

    return dataset, report
