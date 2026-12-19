"""Live smoke test against a running API backed by real PostgreSQL (not part of pytest).

Usage:  python scripts/smoke_postgres.py http://localhost:8200
Exercises auth -> upload -> backtest -> trades -> Monte Carlo -> isolation, using a deterministic
sine-wave fixture (NOT market data), and prints PASS/FAIL per check.
"""

import sys
import time

import httpx
import numpy as np
import pandas as pd

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8200").rstrip("/") + "/api/v1"
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


def fixture_csv(n: int = 400) -> bytes:
    i = np.arange(n)
    close = 100 + 10 * np.sin(i / 6.0)
    open_ = np.concatenate([[100.0], close[:-1]])
    return pd.DataFrame({
        "timestamp": pd.date_range("2024-01-01", periods=n, freq="1h", tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
        "open": open_, "high": np.maximum(open_, close) + 0.5,
        "low": np.minimum(open_, close) - 0.5, "close": close, "volume": 1000,
    }).to_csv(index=False).encode()


with httpx.Client(base_url=BASE, timeout=60) as c:
    health = c.get("/health").json()
    check("health", c.get("/health").status_code == 200, str(health))

    email = f"pg-{int(time.time())}@quantlab.io"
    reg = c.post("/auth/register", json={"email": email, "password": "CorrectHorse123!", "display_name": "PG"})
    check("register", reg.status_code == 201, str(reg.status_code))
    h = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    check("login", c.post("/auth/login", json={"email": email, "password": "CorrectHorse123!"}).status_code == 200)
    check("me", c.get("/auth/me", headers=h).json()["email"] == email)

    up = c.post("/market-data/upload", headers=h, files={"file": ("pg.csv", fixture_csv(), "text/csv")})
    check("upload", up.status_code == 201, up.text[:120] if up.status_code != 201 else "")
    ds = up.json()["dataset"]
    check("dataset valid + tz-aware range", ds["validation_status"] == "valid" and ds["start_date"].endswith(("Z", "+00:00")),
          f"{ds['validation_status']} {ds['start_date']}")

    bt = c.post("/backtests/run", headers=h, json={
        "dataset_id": ds["id"], "parameters": {"fast_period": 3, "slow_period": 8, "allow_short": True},
        "commission_rate": 0.0005, "slippage_rate": 0.0002})
    check("backtest", bt.status_code == 201, bt.text[:200] if bt.status_code != 201 else "")
    run = bt.json()
    m = run["results"]["metrics"]
    trades = c.get(f"/backtests/{run['id']}/trades", headers=h).json()
    check("trades persisted (JSONB/timestamptz round-trip)", len(trades) == m["num_trades"] > 0, f"{len(trades)} trades")
    check("equity reconciles with trades",
          abs(m["final_equity"] - (10_000 + sum(t["pnl"] for t in trades))) < 1e-6)

    mc = c.post("/monte-carlo/run", headers=h, json={"backtest_run_id": run["id"], "num_simulations": 500, "seed": 3})
    check("monte carlo", mc.status_code == 201, mc.text[:200] if mc.status_code != 201 else "")
    mc2 = c.post("/monte-carlo/run", headers=h, json={"backtest_run_id": run["id"], "num_simulations": 500, "seed": 3})
    check("monte carlo reproducible", mc.json()["results"] == mc2.json()["results"])

    reg2 = c.post("/auth/register", json={"email": f"other-{email}", "password": "CorrectHorse123!"})
    h2 = {"Authorization": f"Bearer {reg2.json()['access_token']}"}
    check("isolation: other user cannot read run", c.get(f"/backtests/{run['id']}", headers=h2).status_code == 404)
    check("isolation: other user cannot read dataset", c.get(f"/market-data/datasets/{ds['id']}", headers=h2).status_code == 404)
    check("unauthenticated rejected", c.get("/backtests").status_code == 401)

    if "--keep" not in sys.argv:  # --keep leaves the rows in place for manual inspection
        check("delete dataset", c.delete(f"/market-data/datasets/{ds['id']}", headers=h).status_code == 204)

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
sys.exit(1 if failed else 0)
