"""Celery application configuration for asynchronous background task execution."""

from celery import Celery
from app.config import settings

celery_app = Celery(
    "quantlab_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.tasks.worker"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour hard limit
    task_soft_time_limit=3000,  # 50 minutes soft limit
    task_routes={
        "app.tasks.worker.run_backtest": {"queue": "backtests"},
        "app.tasks.worker.run_backtest_job": {"queue": "backtests"},
        "app.tasks.worker.run_monte_carlo": {"queue": "monte_carlo"},
        "app.tasks.worker.run_optimization": {"queue": "optimization"},
        "app.tasks.worker.generate_report": {"queue": "reports"},
    },
)
