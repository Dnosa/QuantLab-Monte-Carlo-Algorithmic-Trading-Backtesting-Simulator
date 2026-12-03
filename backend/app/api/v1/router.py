"""API v1 master router aggregating all feature endpoints."""

from fastapi import APIRouter
from app.api.v1 import auth, health, market_data, tasks

api_router = APIRouter()

api_router.include_router(health.router, prefix="/health", tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(market_data.router, prefix="/market-data", tags=["market-data"])
api_router.include_router(tasks.router, prefix="/tasks", tags=["tasks"])
