"""Market data API endpoints for OHLCV file uploads and dataset management."""

import os
import uuid
from typing import Optional
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.dataset import HistoricalDataset
from app.models.user import User
from app.schemas.market_data import (
    DatasetListResponse,
    DatasetResponse,
    UploadResponse,
    ValidationReport,
)
from app.services.market_data import process_upload

router = APIRouter()


@router.post(
    "/upload",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and validate historical OHLCV market dataset (CSV or Excel)",
)
async def upload_dataset(
    file: UploadFile = File(..., description="CSV or Excel file with OHLCV candlestick data"),
    instrument_id: Optional[uuid.UUID] = Form(None, description="Optional associated Instrument ID"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UploadResponse:
    """Upload a candlestick dataset file, run validation checks, convert to parquet, and register metadata."""
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required",
        )

    file_bytes = await file.read()
    dataset, report = await process_upload(
        file_bytes=file_bytes,
        filename=file.filename,
        user_id=current_user.id,
        db=db,
        instrument_id=instrument_id,
    )

    return UploadResponse(
        dataset=DatasetResponse.model_validate(dataset),
        validation=ValidationReport(**report),
    )


@router.get(
    "/datasets",
    response_model=DatasetListResponse,
    summary="List authenticated user's historical datasets",
)
async def list_datasets(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DatasetListResponse:
    """Retrieve paginated historical datasets belonging to the current user."""
    # Count total datasets for user
    count_stmt = (
        select(func.count())
        .select_from(HistoricalDataset)
        .where(HistoricalDataset.user_id == current_user.id)
    )
    total_result = await db.execute(count_stmt)
    total = total_result.scalar() or 0

    # Fetch page
    stmt = (
        select(HistoricalDataset)
        .where(HistoricalDataset.user_id == current_user.id)
        .order_by(HistoricalDataset.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await db.execute(stmt)
    datasets = result.scalars().all()

    return DatasetListResponse(
        items=[DatasetResponse.model_validate(d) for d in datasets],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/datasets/{dataset_id}",
    response_model=DatasetResponse,
    summary="Retrieve details of a specific historical dataset",
)
async def get_dataset(
    dataset_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DatasetResponse:
    """Get metadata and validation report of a dataset by ID."""
    stmt = select(HistoricalDataset).where(
        HistoricalDataset.id == dataset_id,
        HistoricalDataset.user_id == current_user.id,
    )
    result = await db.execute(stmt)
    dataset = result.scalar_one_or_none()

    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset with ID {dataset_id} was not found",
        )

    return DatasetResponse.model_validate(dataset)


@router.delete(
    "/datasets/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a historical dataset and its underlying files",
)
async def delete_dataset(
    dataset_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a dataset and cleanup raw and parquet file assets."""
    stmt = select(HistoricalDataset).where(
        HistoricalDataset.id == dataset_id,
        HistoricalDataset.user_id == current_user.id,
    )
    result = await db.execute(stmt)
    dataset = result.scalar_one_or_none()

    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset with ID {dataset_id} was not found",
        )

    # Safely remove parquet and raw files from disk if they exist
    for path_str in [dataset.file_path, dataset.original_file_path]:
        if path_str and os.path.exists(path_str):
            try:
                os.remove(path_str)
            except OSError:
                pass

    await db.delete(dataset)
    await db.commit()
