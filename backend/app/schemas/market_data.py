"""Pydantic schemas for market datasets and validation."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field
from app.models.dataset import ValidationStatus


class DatasetCreate(BaseModel):
    """Payload for manual dataset registration or metadata update."""

    instrument_id: Optional[uuid.UUID] = None
    timeframe: str = Field("1d", description="Candle timeframe e.g. 1m, 5m, 1h, 1d")


class ValidationIssue(BaseModel):
    """Specific error or warning identified during dataset validation."""

    severity: str = Field(..., description="'error' or 'warning'")
    code: str = Field(..., description="Short error code")
    message: str = Field(..., description="Human-readable explanation of issue")
    row_indices: Optional[List[int]] = Field(default=None, description="Sample of offending row indices")


class ValidationReport(BaseModel):
    """Comprehensive validation metrics and diagnostic results."""

    is_valid: bool
    status: ValidationStatus
    total_rows: int
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    inferred_timeframe: Optional[str] = None
    columns_mapped: Dict[str, str] = Field(default_factory=dict)
    issues: List[ValidationIssue] = Field(default_factory=list)
    summary: Dict[str, Any] = Field(default_factory=dict)


class DatasetResponse(BaseModel):
    """Representation of an uploaded and processed historical market dataset."""

    id: uuid.UUID
    instrument_id: Optional[uuid.UUID] = None
    user_id: uuid.UUID
    timeframe: str
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    row_count: int
    file_path: str
    original_file_path: Optional[str] = None
    validation_status: ValidationStatus
    validation_report: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DatasetListResponse(BaseModel):
    """Paginated collection of historical datasets."""

    items: List[DatasetResponse]
    total: int
    limit: int
    offset: int


class UploadResponse(BaseModel):
    """Response returned upon completing a dataset file upload and validation."""

    dataset: DatasetResponse
    validation: ValidationReport
