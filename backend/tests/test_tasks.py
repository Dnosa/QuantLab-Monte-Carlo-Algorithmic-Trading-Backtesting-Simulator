"""Tests for background task status polling and worker tasks."""

import numpy as np
import pandas as pd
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


def _write_dataset(tmp_path) -> str:
    n = 300
    i = np.arange(n)
    close = 100 + 10 * np.sin(i / 6.0)
    open_ = np.concatenate([[100.0], close[:-1]])
    df = pd.DataFrame({
        "timestamp": pd.date_range("2024-01-01", periods=n, freq="1h", tz="UTC"),
        "open": open_, "high": np.maximum(open_, close) + 0.5,
        "low": np.minimum(open_, close) - 0.5, "close": close, "volume": 1000.0,
    })  # deterministic test fixture, not market data
    path = tmp_path / "ds.parquet"
    df.to_parquet(path, index=False)
    return str(path)


def test_backtest_task_runs_real_engine(tmp_path) -> None:
    res = run_backtest.apply(args=[_write_dataset(tmp_path), "1h", "sma_crossover",
                                   {"fast_period": 3, "slow_period": 8, "allow_short": True}])
    assert res.successful(), res.traceback
    out = res.result
    assert out["metrics"]["num_trades"] == len(out["trade_returns"]) >= 5
    assert out["metrics"]["max_drawdown"] <= 0


def test_monte_carlo_task_runs_real_engine() -> None:
    res = run_monte_carlo.apply(args=[[0.05, -0.02, 0.03, -0.04, 0.06, 0.01], 10_000],
                                kwargs={"num_simulations": 200, "seed": 1})
    assert res.successful(), res.traceback
    assert res.result["num_simulations"] == 200
    assert 0 <= res.result["probability_of_profit"] <= 1


def test_failed_task_reports_failure_status(tmp_path) -> None:
    res = run_backtest.apply(args=[_write_dataset(tmp_path), "1h", "sma_crossover",
                                   {"fast_period": 30, "slow_period": 5}])
    assert res.failed()
    assert "fast_period" in str(res.result)


def test_unimplemented_tasks_fail_explicitly() -> None:
    for task in (run_optimization, generate_report):
        res = task.apply(args=[])
        assert res.failed()
        assert isinstance(res.result, NotImplementedError)
