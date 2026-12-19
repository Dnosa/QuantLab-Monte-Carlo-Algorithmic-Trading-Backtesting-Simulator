"""Tests for Strategy Comparison, PDF/Excel Report Export, and Async Celery Backtest queueing."""

import io
from unittest.mock import MagicMock, patch

import openpyxl
import pytest
from httpx import AsyncClient

from tests.test_backtest_api import upload


async def _run_sma(client: AsyncClient, headers: dict, ds_id: str, fast: int, slow: int) -> dict:
    res = await client.post(
        "/api/v1/backtests/run",
        headers=headers,
        json={
            "dataset_id": ds_id,
            "strategy_type": "sma_crossover",
            "parameters": {"fast_period": fast, "slow_period": slow, "allow_short": True},
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


@pytest.mark.asyncio
async def test_strategy_comparison_and_correlation(client: AsyncClient, auth_headers: dict):
    ds = await upload(client, auth_headers)
    r1 = await _run_sma(client, auth_headers, ds, 3, 8)
    r2 = await _run_sma(client, auth_headers, ds, 5, 14)

    res = await client.post(
        "/api/v1/backtests/compare",
        headers=auth_headers,
        json={"run_ids": [r1["id"], r2["id"]]},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert len(data["runs"]) == 2
    assert len(data["normalized_equity"]) == 2
    # Both equity curves start at base 100
    assert data["normalized_equity"][0]["values"][0] == pytest.approx(100.0)
    assert data["normalized_equity"][1]["values"][0] == pytest.approx(100.0)

    corr = data["correlation_matrix"]["values"]
    assert corr[0][0] == pytest.approx(1.0)
    assert corr[1][1] == pytest.approx(1.0)
    assert corr[0][1] == pytest.approx(corr[1][0])
    assert -1.0 <= corr[0][1] <= 1.0

    # Duplicate run_ids -> fewer than 2 distinct runs -> 422
    dup = await client.post(
        "/api/v1/backtests/compare",
        headers=auth_headers,
        json={"run_ids": [r1["id"], r1["id"]]},
    )
    assert dup.status_code == 422


@pytest.mark.asyncio
async def test_report_export_pdf_and_xlsx_and_isolation(client: AsyncClient, auth_headers: dict):
    ds = await upload(client, auth_headers)
    run = await _run_sma(client, auth_headers, ds, 3, 8)

    # Also attach a Monte Carlo run so the report includes it
    mc = await client.post(
        "/api/v1/monte-carlo/run",
        headers=auth_headers,
        json={"backtest_run_id": run["id"], "num_simulations": 100, "seed": 7},
    )
    assert mc.status_code == 201

    # 1. PDF export
    pdf_res = await client.get(f"/api/v1/reports/backtests/{run['id']}?format=pdf", headers=auth_headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")
    assert len(pdf_res.content) > 1000

    # 2. Excel (.xlsx) export
    xlsx_res = await client.get(f"/api/v1/reports/backtests/{run['id']}?format=xlsx", headers=auth_headers)
    assert xlsx_res.status_code == 200
    assert "spreadsheetml" in xlsx_res.headers["content-type"]
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_res.content))
    assert {"Summary", "Trades", "Equity Curve", "Monte Carlo"}.issubset(set(wb.sheetnames))
    assert wb["Trades"].max_row == run["results"]["metrics"]["num_trades"] + 1

    # 3. Isolation: another user cannot download the report
    other = (await client.post("/api/v1/auth/register", json={
        "email": "rep-other@quantlab.io", "password": "AnotherSecret123!"})).json()
    oh = {"Authorization": f"Bearer {other['access_token']}"}
    assert (await client.get(f"/api/v1/reports/backtests/{run['id']}?format=pdf", headers=oh)).status_code == 404


@pytest.mark.asyncio
async def test_async_backtest_queues_celery_job(client: AsyncClient, auth_headers: dict):
    ds = await upload(client, auth_headers)
    fake_async = MagicMock()
    fake_async.id = "celery-task-abc-123"

    with patch("app.tasks.worker.run_backtest_job.delay", return_value=fake_async) as mock_delay:
        res = await client.post(
            "/api/v1/backtests/run-async",
            headers=auth_headers,
            json={"dataset_id": ds, "strategy_type": "sma_crossover", "parameters": {"fast_period": 3, "slow_period": 8}},
        )
    assert res.status_code == 202, res.text
    payload = res.json()
    assert payload["task_id"] == "celery-task-abc-123"
    assert payload["run"]["status"] == "pending"
    mock_delay.assert_called_once()

    # The persisted pending run can be polled by its owner
    got = await client.get(f"/api/v1/backtests/{payload['run']['id']}", headers=auth_headers)
    assert got.status_code == 200
    assert got.json()["status"] == "pending"
