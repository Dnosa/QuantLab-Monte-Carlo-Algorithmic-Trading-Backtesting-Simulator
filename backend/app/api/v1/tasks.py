"""Background task status querying endpoints."""

import json
from typing import Any, Dict
from celery.result import AsyncResult
from fastapi import APIRouter
import redis

from app.config import settings
from app.schemas.task import TaskStatusResponse
from app.tasks.celery_app import celery_app

router = APIRouter()


@router.get(
    "/{task_id}",
    response_model=TaskStatusResponse,
    summary="Query background task status and results",
)
async def get_task_status(task_id: str) -> TaskStatusResponse:
    """Retrieve the current execution state, results, or error for an asynchronous task."""
    # First check Redis status store
    try:
        r = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True, socket_connect_timeout=0.5, socket_timeout=0.5)
        cached_data = r.get(f"quantlab:task:{task_id}")
        if cached_data:
            state = json.loads(cached_data)
            return TaskStatusResponse(
                task_id=task_id,
                status=state.get("status", "unknown").lower(),
                result=state.get("data"),
                error=state.get("error"),
            )
    except Exception:
        pass

    # Check Celery AsyncResult
    try:
        async_result = AsyncResult(task_id, app=celery_app)
        state_str = async_result.state.lower()
        if state_str == "success":
            status_normalized = "completed"
            result_val = async_result.result
            error_val = None
        elif state_str == "failure":
            status_normalized = "failed"
            result_val = None
            error_val = str(async_result.result)
        elif state_str in ["started", "running"]:
            status_normalized = "running"
            result_val = None
            error_val = None
        elif state_str in ["pending", "received", "retry"]:
            status_normalized = "pending"
            result_val = None
            error_val = None
        else:
            status_normalized = state_str
            result_val = None
            error_val = None

        return TaskStatusResponse(
            task_id=task_id,
            status=status_normalized,
            result=result_val,
            error=error_val,
        )
    except Exception as e:
        return TaskStatusResponse(
            task_id=task_id,
            status="unknown",
            error=f"Error inspecting task: {str(e)}",
        )

