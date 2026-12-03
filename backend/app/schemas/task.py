"""Pydantic schema for asynchronous task execution status."""

from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class TaskStatusResponse(BaseModel):
    """Status details for an asynchronous Celery background task."""

    task_id: str
    status: str = Field(..., description="Task status: pending, running, completed, failed, unknown")
    result: Optional[Any] = Field(None, description="Task execution output result if completed")
    error: Optional[str] = Field(None, description="Error message if task failed")
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
