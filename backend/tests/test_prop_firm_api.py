"""API tests for challenge profiles and prop-firm simulation."""

import pytest
from httpx import AsyncClient

from app.engine.prop_firm import ChallengeRules, replay
from tests.test_backtest_api import upload

PROFILE = {
    "name": "My 2-step style", "account_size": 100_000, "profit_target_pct": 10,
    "max_daily_drawdown_pct": 5, "max_total_drawdown_pct": 10,
    "trailing_drawdown": False, "time_limit_days": None, "min_trading_days": 2,
}


async def make_run(client: AsyncClient, headers: dict) -> dict:
    ds = await upload(client, headers)
    res = await client.post("/api/v1/backtests/run", headers=headers, json={
        "dataset_id": ds, "parameters": {"fast_period": 3, "slow_period": 8, "allow_short": True}})
    assert res.status_code == 201, res.text
    return res.json()


@pytest.mark.asyncio
async def test_profile_crud_and_validation(client: AsyncClient, auth_headers: dict):
    res = await client.post("/api/v1/prop-firm/profiles", json=PROFILE, headers=auth_headers)
    assert res.status_code == 201, res.text
    p = res.json()
    assert p["rules"] == {"trailing_drawdown": False} and p["account_size"] == 100_000

    listing = (await client.get("/api/v1/prop-firm/profiles", headers=auth_headers)).json()
    assert [x["id"] for x in listing] == [p["id"]]

    for bad in ({"account_size": 0}, {"max_daily_drawdown_pct": 0}, {"max_total_drawdown_pct": 101},
                {"profit_target_pct": -1}, {"name": ""}, {"time_limit_days": 0}):
        r = await client.post("/api/v1/prop-firm/profiles", json={**PROFILE, **bad}, headers=auth_headers)
        assert r.status_code == 422, bad

    assert (await client.delete(f"/api/v1/prop-firm/profiles/{p['id']}", headers=auth_headers)).status_code == 204
    assert (await client.delete(f"/api/v1/prop-firm/profiles/{p['id']}", headers=auth_headers)).status_code == 404


@pytest.mark.asyncio
async def test_simulation_matches_engine_and_is_reproducible(client: AsyncClient, auth_headers: dict):
    run = await make_run(client, auth_headers)
    profile = (await client.post("/api/v1/prop-firm/profiles", json=PROFILE, headers=auth_headers)).json()
    req = {"backtest_run_id": run["id"], "profile_id": profile["id"], "num_simulations": 400, "seed": 11}

    res = await client.post("/api/v1/prop-firm/simulate", json=req, headers=auth_headers)
    assert res.status_code == 201, res.text
    sim = res.json()
    data = sim["data"]

    # The historical replay equals a direct engine call on the same persisted trades.
    trades = (await client.get(f"/api/v1/backtests/{run['id']}/trades", headers=auth_headers)).json()
    from datetime import datetime
    dates = [datetime.fromisoformat(t["exit_time"].replace("Z", "+00:00")).date() for t in trades]
    days = [(d - dates[0]).days for d in dates]
    expected = replay(days, run["results"]["trade_returns"], ChallengeRules(
        account_size=100_000, profit_target=0.10, max_daily_loss=0.05, max_total_loss=0.10, min_trading_days=2))
    assert data["historical_replay"] == expected

    mc = data["monte_carlo"]
    assert sum(mc["outcome_breakdown"].values()) == pytest.approx(1.0)
    assert 0 <= mc["pass_probability"] <= 1 and mc["num_simulations"] == 400
    assert data["assumptions"] and data["profile"]["name"] == PROFILE["name"]

    again = (await client.post("/api/v1/prop-firm/simulate", json=req, headers=auth_headers)).json()
    assert again["data"]["monte_carlo"] == mc

    got = await client.get(f"/api/v1/prop-firm/simulations/{sim['id']}", headers=auth_headers)
    assert got.status_code == 200 and got.json()["data"] == data
    listing = (await client.get("/api/v1/prop-firm/simulations", headers=auth_headers)).json()
    assert {s["id"] for s in listing} == {sim["id"], again["id"]}


@pytest.mark.asyncio
async def test_isolation_and_auth(client: AsyncClient, auth_headers: dict):
    assert (await client.get("/api/v1/prop-firm/profiles")).status_code == 401
    assert (await client.post("/api/v1/prop-firm/simulate", json={})).status_code == 401

    run = await make_run(client, auth_headers)
    profile = (await client.post("/api/v1/prop-firm/profiles", json=PROFILE, headers=auth_headers)).json()
    sim = (await client.post("/api/v1/prop-firm/simulate", headers=auth_headers, json={
        "backtest_run_id": run["id"], "profile_id": profile["id"], "num_simulations": 50, "seed": 1})).json()

    other = (await client.post("/api/v1/auth/register", json={
        "email": "prop-other@quantlab.io", "password": "AnotherSecret123!"})).json()
    oh = {"Authorization": f"Bearer {other['access_token']}"}
    assert (await client.get("/api/v1/prop-firm/profiles", headers=oh)).json() == []
    assert (await client.get(f"/api/v1/prop-firm/simulations/{sim['id']}", headers=oh)).status_code == 404
    assert (await client.delete(f"/api/v1/prop-firm/profiles/{profile['id']}", headers=oh)).status_code == 404
    mine_run_theirs_profile = {"backtest_run_id": run["id"], "profile_id": profile["id"]}
    assert (await client.post("/api/v1/prop-firm/simulate", json=mine_run_theirs_profile, headers=oh)).status_code == 404
    assert (await client.get("/api/v1/prop-firm/simulations", headers=oh)).json() == []


@pytest.mark.asyncio
async def test_needs_two_trades_and_valid_references(client: AsyncClient, auth_headers: dict):
    ds = await upload(client, auth_headers)
    quiet = (await client.post("/api/v1/backtests/run", headers=auth_headers, json={
        "dataset_id": ds, "parameters": {"fast_period": 100, "slow_period": 390}})).json()
    profile = (await client.post("/api/v1/prop-firm/profiles", json=PROFILE, headers=auth_headers)).json()
    few = await client.post("/api/v1/prop-firm/simulate", headers=auth_headers,
                            json={"backtest_run_id": quiet["id"], "profile_id": profile["id"]})
    assert few.status_code == 422

    zero = "00000000-0000-0000-0000-000000000000"
    run = await make_run(client, auth_headers)
    assert (await client.post("/api/v1/prop-firm/simulate", headers=auth_headers,
                              json={"backtest_run_id": zero, "profile_id": profile["id"]})).status_code == 404
    assert (await client.post("/api/v1/prop-firm/simulate", headers=auth_headers,
                              json={"backtest_run_id": run["id"], "profile_id": zero})).status_code == 404
