"""API tests: backtest + Monte Carlo endpoints, persistence and per-user isolation."""

import io

import numpy as np
import pandas as pd
import pytest
from httpx import AsyncClient


def oscillating_csv(n: int = 400) -> bytes:
    """Deterministic test fixture (sine-wave prices) - NOT real market data."""
    i = np.arange(n)
    close = 100 + 10 * np.sin(i / 6.0)
    open_ = np.concatenate([[100.0], close[:-1]])
    df = pd.DataFrame({
        "timestamp": pd.date_range("2024-01-01", periods=n, freq="1h", tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
        "open": open_, "high": np.maximum(open_, close) + 0.5,
        "low": np.minimum(open_, close) - 0.5, "close": close, "volume": 1000,
    })
    return df.to_csv(index=False).encode()


async def upload(client: AsyncClient, headers: dict, content: bytes | None = None) -> str:
    res = await client.post("/api/v1/market-data/upload", headers=headers,
                            files={"file": ("osc.csv", content or oscillating_csv(), "text/csv")})
    assert res.status_code == 201, res.text
    return res.json()["dataset"]["id"]


@pytest.mark.asyncio
async def test_backtest_run_persists_results_and_trades(client: AsyncClient, auth_headers: dict):
    ds = await upload(client, auth_headers)
    body = {"dataset_id": ds, "parameters": {"fast_period": 3, "slow_period": 8, "allow_short": True},
            "commission_rate": 0.0005, "slippage_rate": 0.0002, "position_fraction": 1.0}
    res = await client.post("/api/v1/backtests/run", json=body, headers=auth_headers)
    assert res.status_code == 201, res.text
    run = res.json()
    assert run["status"] == "completed"
    m = run["results"]["metrics"]
    assert m["num_trades"] >= 5
    assert m["max_drawdown"] <= 0
    assert run["results"]["assumptions"] and run["results"]["timeframe"] == "1h"
    assert len(run["results"]["trade_returns"]) == m["num_trades"]
    assert len(run["results"]["equity_curve"]["values"]) == len(run["results"]["equity_curve"]["timestamps"])

    trades = (await client.get(f"/api/v1/backtests/{run['id']}/trades", headers=auth_headers)).json()
    assert len(trades) == m["num_trades"]
    # final equity reconciles with persisted trades
    assert m["final_equity"] == pytest.approx(10_000 + sum(t["pnl"] for t in trades), rel=1e-9)

    got = await client.get(f"/api/v1/backtests/{run['id']}", headers=auth_headers)
    assert got.status_code == 200
    listing = await client.get("/api/v1/backtests", headers=auth_headers)
    assert [r["id"] for r in listing.json()] == [run["id"]]


@pytest.mark.asyncio
async def test_backtest_is_deterministic(client: AsyncClient, auth_headers: dict):
    ds = await upload(client, auth_headers)
    body = {"dataset_id": ds, "parameters": {"fast_period": 4, "slow_period": 12}}
    a = (await client.post("/api/v1/backtests/run", json=body, headers=auth_headers)).json()
    b = (await client.post("/api/v1/backtests/run", json=body, headers=auth_headers)).json()
    assert a["results"]["metrics"] == b["results"]["metrics"]


@pytest.mark.asyncio
async def test_backtest_validation_errors(client: AsyncClient, auth_headers: dict):
    ds = await upload(client, auth_headers)
    bad_params = await client.post("/api/v1/backtests/run", headers=auth_headers,
                                   json={"dataset_id": ds, "parameters": {"fast_period": 20, "slow_period": 5}})
    assert bad_params.status_code == 422
    bad_strategy = await client.post("/api/v1/backtests/run", headers=auth_headers,
                                     json={"dataset_id": ds, "strategy_type": "does_not_exist"})
    assert bad_strategy.status_code == 422
    bad_fraction = await client.post("/api/v1/backtests/run", headers=auth_headers,
                                     json={"dataset_id": ds, "position_fraction": 3})
    assert bad_fraction.status_code == 422
    unknown = await client.post("/api/v1/backtests/run", headers=auth_headers,
                                json={"dataset_id": "00000000-0000-0000-0000-000000000000"})
    assert unknown.status_code == 404


@pytest.mark.asyncio
async def test_invalid_dataset_cannot_be_backtested(client: AsyncClient, auth_headers: dict):
    bad = b"timestamp,open,high,low,close\n2024-01-01T00:00:00Z,100,90,95,98\n2024-01-01T01:00:00Z,100,90,95,98\n"
    ds = await upload(client, auth_headers, bad)
    res = await client.post("/api/v1/backtests/run", json={"dataset_id": ds}, headers=auth_headers)
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_requires_authentication(client: AsyncClient):
    assert (await client.post("/api/v1/backtests/run", json={})).status_code == 401
    assert (await client.get("/api/v1/backtests")).status_code == 401
    assert (await client.post("/api/v1/monte-carlo/run", json={})).status_code == 401


@pytest.mark.asyncio
async def test_monte_carlo_on_backtest_and_isolation(client: AsyncClient, auth_headers: dict):
    ds = await upload(client, auth_headers)
    run = (await client.post("/api/v1/backtests/run", headers=auth_headers, json={
        "dataset_id": ds, "parameters": {"fast_period": 3, "slow_period": 8, "allow_short": True}})).json()

    mc_req = {"backtest_run_id": run["id"], "num_simulations": 300, "seed": 7, "method": "bootstrap"}
    res = await client.post("/api/v1/monte-carlo/run", json=mc_req, headers=auth_headers)
    assert res.status_code == 201, res.text
    mc = res.json()
    assert mc["status"] == "completed"
    assert mc["results"]["num_simulations"] == 300
    assert 0 <= mc["results"]["probability_of_ruin"] <= 1
    again = (await client.post("/api/v1/monte-carlo/run", json=mc_req, headers=auth_headers)).json()
    assert again["results"] == mc["results"]  # seeded -> reproducible
    assert (await client.get(f"/api/v1/monte-carlo/{mc['id']}", headers=auth_headers)).status_code == 200

    # a different user can see none of it
    other = (await client.post("/api/v1/auth/register", json={
        "email": "other@quantlab.io", "password": "AnotherSecret123!", "display_name": "Other"})).json()
    oh = {"Authorization": f"Bearer {other['access_token']}"}
    assert (await client.get(f"/api/v1/backtests/{run['id']}", headers=oh)).status_code == 404
    assert (await client.get(f"/api/v1/backtests/{run['id']}/trades", headers=oh)).status_code == 404
    assert (await client.get(f"/api/v1/monte-carlo/{mc['id']}", headers=oh)).status_code == 404
    assert (await client.post("/api/v1/monte-carlo/run", json=mc_req, headers=oh)).status_code == 404
    assert (await client.post("/api/v1/backtests/run", json={"dataset_id": ds}, headers=oh)).status_code == 404
    assert (await client.get("/api/v1/backtests", headers=oh)).json() == []


@pytest.mark.asyncio
async def test_monte_carlo_needs_enough_trades(client: AsyncClient, auth_headers: dict):
    ds = await upload(client, auth_headers)
    run = (await client.post("/api/v1/backtests/run", headers=auth_headers, json={
        "dataset_id": ds, "parameters": {"fast_period": 100, "slow_period": 390}})).json()
    assert run["results"]["metrics"]["num_trades"] < 2
    res = await client.post("/api/v1/monte-carlo/run", headers=auth_headers,
                            json={"backtest_run_id": run["id"]})
    assert res.status_code == 422
