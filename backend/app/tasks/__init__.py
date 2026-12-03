"""Celery background tasks package."""

from app.tasks.celery_app import celery_app
from app.tasks.worker import (
    generate_report,
    run_backtest,
    run_monte_carlo,
    run_optimization,
)

__all__ = [
    "celery_app",
    "run_backtest",
    "run_monte_carlo",
    "run_optimization",
    "generate_report",
]
