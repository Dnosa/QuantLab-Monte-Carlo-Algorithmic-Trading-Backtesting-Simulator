"""Health check API endpoints."""

from typing import Any, Dict
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.config import settings

router = APIRouter()


@router.get("", response_model=Dict[str, Any])
@router.get("/", response_model=Dict[str, Any])
async def health_check(
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Check system health, database connection, and Redis connectivity."""
    db_status = "connected"
    try:
        await db.execute(text("SELECT 1"))
    except Exception as e:
        db_status = f"disconnected: {str(e)}"

    redis_status = "connected"
    try:
        import redis.asyncio as aioredis
        client = aioredis.from_url(settings.REDIS_URL, socket_timeout=1.0)
        await client.ping()
        await client.aclose()
    except Exception:
        # In test environments or when Redis is not running locally, report status without crashing
        redis_status = "unavailable"

    overall_status = "ok" if "connected" in db_status else "degraded"

    return {
        "status": overall_status,
        "app_name": settings.APP_NAME,
        "database": db_status,
        "redis": redis_status,
    }
