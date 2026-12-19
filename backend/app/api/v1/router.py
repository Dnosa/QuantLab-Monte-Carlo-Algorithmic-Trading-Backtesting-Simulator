"""API v1 master router aggregating all feature endpoints."""

from fastapi import APIRouter
from app.api.v1 import auth, backtests, health, market_data, monte_carlo, prop_firm, reports, tasks

api_router = APIRouter()

api_router.include_router(health.router, prefix="/health", tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(market_data.router, prefix="/market-data", tags=["market-data"])
api_router.include_router(tasks.router, prefix="/tasks", tags=["tasks"])
api_router.include_router(backtests.router, prefix="/backtests", tags=["backtests"])
api_router.include_router(monte_carlo.router, prefix="/monte-carlo", tags=["monte-carlo"])
api_router.include_router(prop_firm.router, prefix="/prop-firm", tags=["prop-firm"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
