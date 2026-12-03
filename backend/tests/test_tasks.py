"""Tests for background task status polling and worker tasks."""

import pytest
from httpx import AsyncClient

from app.tasks.worker import (
    generate_report,
    run_backtest,
    run_monte_carlo,
    run_optimization,
)


@pytest.mark.asyncio
async def test_get_task_status_endpoint_unknown(client: AsyncClient) -> None:
    """Verify querying an arbitrary non-existent task ID returns a graceful response."""
    response = await client.get("/api/v1/tasks/test-task-12345")
    assert response.status_code == 200
    data = response.json()
    assert data["task_id"] == "test-task-12345"
    assert "status" in data


def test_celery_worker_task_execution() -> None:
    """Run each bound Celery task eagerly (in-process) and check its result."""
    bt = run_backtest.apply(args=["config-123", "user-456"])
    assert bt.successful()
    assert bt.result["status"] == "completed"
    assert bt.result["config_id"] == "config-123"
    assert bt.result["task_id"]

    mc = run_monte_carlo.apply(args=["backtest-run-789", 500])
    assert mc.successful()
    assert mc.result["status"] == "completed"
    assert mc.result["num_simulations"] == 500

    opt = run_optimization.apply(args=["strat-1", {"param1": [1, 2, 3]}])
    assert opt.successful()
    assert opt.result["status"] == "completed"

    rep = generate_report.apply(args=["run-1", "pdf"])
    assert rep.successful()
    assert rep.result["status"] == "completed"
    assert rep.result["format"] == "pdf"
