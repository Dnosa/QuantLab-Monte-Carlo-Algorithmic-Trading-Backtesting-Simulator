"""Tests for MT5 Strategy Tester / History report import and strategy name truncation safety."""

import io

import openpyxl
import pytest
from httpx import AsyncClient

from app.api.v1.backtests import _strategy_name


def _auth_headers_from_token(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _register_and_headers(client: AsyncClient, email: str) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "TestPassword123!", "display_name": "MT5 Trader"},
    )
    assert resp.status_code == 201
    return _auth_headers_from_token(resp.json()["access_token"])


def test_strategy_name_never_exceeds_varchar_150() -> None:
    """Regression test: PostgreSQL strategies.name was VARCHAR(150) and failed on 12-param EAs."""
    ls_params = {
        "risk_per_trade_pct": 1.0,
        "pip_size": 0.1,
        "min_sweep_pips": 3.0,
        "sl_buffer_pips": 200.0,
        "macd_fast": 12,
        "macd_slow": 26,
        "macd_signal": 9,
        "fvg_lookback": 50,
        "fallback_rr": 3.0,
        "use_session_filter": True,
        "session_start_hour": 7,
        "session_end_hour": 20,
    }
    name_a = _strategy_name("liquidity_sweep", ls_params)
    name_b = _strategy_name("liquidity_sweep", {**ls_params, "sl_buffer_pips": 2.5})
    assert len(name_a) <= 140
    assert len(name_b) <= 140
    assert name_a != name_b  # distinct parameter hashes


def _mt5_strategy_tester_utf16_html() -> bytes:
    """Authentic MT5 Strategy Tester HTML layout encoded in UTF-16LE with BOM."""
    html = """<!DOCTYPE html>
<html><body>
<table>
  <tr><td>Strategy Tester Report</td></tr>
  <tr><td>Expert:</td><td>GoldVIP_LayerEA</td></tr>
  <tr><td>Symbol:</td><td>XAUUSD</td></tr>
  <tr><td>Initial Deposit:</td><td>10 000.00</td></tr>
  <tr><td>Deals</td></tr>
  <tr>
    <th>Time</th><th>Deal</th><th>Symbol</th><th>Type</th><th>Direction</th>
    <th>Volume</th><th>Price</th><th>Order</th><th>Commission</th><th>Swap</th>
    <th>Profit</th><th>Balance</th><th>Comment</th>
  </tr>
  <tr>
    <td>2024.06.01 00:00:00</td><td>1</td><td></td><td>balance</td><td></td>
    <td></td><td></td><td></td><td>0.00</td><td>0.00</td>
    <td>10 000.00</td><td>10 000.00</td><td>initial deposit</td>
  </tr>
  <tr>
    <td>2024.06.03 09:00:00</td><td>2</td><td>XAUUSD</td><td>buy</td><td>in</td>
    <td>0.50</td><td>2320.00</td><td>2</td><td>-3.50</td><td>0.00</td>
    <td>0.00</td><td>9 996.50</td><td>entry 1</td>
  </tr>
  <tr>
    <td>2024.06.04 14:30:00</td><td>3</td><td>XAUUSD</td><td>sell</td><td>out</td>
    <td>0.50</td><td>2335.00</td><td>3</td><td>-3.50</td><td>-1.00</td>
    <td>750.00</td><td>10 742.00</td><td>tp</td>
  </tr>
  <tr>
    <td>2024.06.05 10:15:00</td><td>4</td><td>XAUUSD</td><td>sell</td><td>in</td>
    <td>0.40</td><td>2340.00</td><td>4</td><td>-2.80</td><td>0.00</td>
    <td>0.00</td><td>10 739.20</td><td>entry 2</td>
  </tr>
  <tr>
    <td>2024.06.06 16:00:00</td><td>5</td><td>XAUUSD</td><td>buy</td><td>out</td>
    <td>0.40</td><td>2345.00</td><td>5</td><td>-2.80</td><td>-0.40</td>
    <td>-200.00</td><td>10 533.20</td><td>sl</td>
  </tr>
  <tr>
    <td>2024.06.07 11:00:00</td><td>6</td><td>XAUUSD</td><td>buy</td><td>in</td>
    <td>0.20</td><td>2310.00</td><td>6</td><td>-1.40</td><td>0.00</td>
    <td>0.00</td><td>10 531.80</td><td>entry 3</td>
  </tr>
  <tr>
    <td>2024.06.10 15:00:00</td><td>7</td><td>XAUUSD</td><td>sell</td><td>out</td>
    <td>0.20</td><td>2330.00</td><td>7</td><td>-1.40</td><td>-1.20</td>
    <td>400.00</td><td>10 929.20</td><td>tp</td>
  </tr>
</table>
</body></html>"""
    return html.encode("utf-16")


def _mt5_account_history_xlsx_overlapping() -> bytes:
    """MT5 Account History .xlsx with overlapping layer positions (Trade 1 closes AFTER Trade 2)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Trade History Report"])
    ws.append(["Positions"])
    ws.append([
        "Time", "Position", "Symbol", "Type", "Volume", "Price",
        "S / L", "T / P", "Time", "Price", "Commission", "Swap", "Profit",
    ])
    # Layer 1 opens June 3, closes June 7
    ws.append([
        "2024.06.03 08:00:00", 101, "EURUSD", "buy", "1.00", 1.0800,
        1.0750, 1.0900, "2024.06.07 12:00:00", 1.0860, -7.0, -2.0, 600.0,
    ])
    # Layer 2 opens June 4, closes June 4 (earlier close than Layer 1!)
    ws.append([
        "2024.06.04 09:00:00", 102, "EURUSD", "buy", "1.00", 1.0780,
        1.0740, 1.0830, "2024.06.04 17:00:00", 1.0820, -7.0, 0.0, 400.0,
    ])
    # Layer 3 opens June 5, closes June 6
    ws.append([
        "2024.06.05 10:00:00", 103, "EURUSD", "sell", "0.50", 1.0850,
        1.0890, 1.0790, "2024.06.06 15:00:00", 1.0870, -3.5, -0.5, -100.0,
    ])
    ws.append(["Deals"])
    ws.append(["Time", "Deal", "Symbol", "Type", "Direction", "Volume", "Price", "Order", "Commission", "Swap", "Profit", "Balance"])
    ws.append(["2024.06.01 00:00:00", 1, "", "balance", "", "", "", "", 0.0, 0.0, 25000.0, 25000.0])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_import_mt5_utf16_html_report_reconciles_deals(client: AsyncClient) -> None:
    headers = await _register_and_headers(client, "mt5-html@quantlab.io")
    resp = await client.post(
        "/api/v1/backtests/import-mt5",
        headers=headers,
        files={"file": ("StrategyTester_GoldVIP.html", _mt5_strategy_tester_utf16_html(), "text/html")},
    )
    assert resp.status_code == 201, resp.text
    run = resp.json()
    m = run["results"]["metrics"]
    assert "GoldVIP_LayerEA" in run["results"]["strategy_type"]
    assert "XAUUSD" in run["results"]["strategy_type"]
    assert m["initial_capital"] == pytest.approx(10_000.0)
    assert m["num_trades"] == 3
    # Exact MT5 final balance: 10000 + (750 - 7 - 1) + (-200 - 5.6 - 0.4) + (400 - 2.8 - 1.2) = 10932.0
    # Wait: entry1(-3.5) + exit1(-3.5) -1 +750 = +742; entry2(-2.8)+exit2(-2.8)-0.4-200 = -206; entry3(-1.4)+exit3(-1.4)-1.2+400 = +396
    # 10000 + 742 - 206 + 396 = 10932.0
    assert m["final_equity"] == pytest.approx(10_932.0)

    trades_resp = await client.get(f"/api/v1/backtests/{run['id']}/trades", headers=headers)
    assert trades_resp.status_code == 200
    assert len(trades_resp.json()) == 3


@pytest.mark.asyncio
async def test_import_mt5_xlsx_works_with_monte_carlo_prop_firm_and_reports(client: AsyncClient) -> None:
    headers = await _register_and_headers(client, "mt5-xlsx@quantlab.io")
    resp = await client.post(
        "/api/v1/backtests/import-mt5",
        headers=headers,
        data={"strategy_name": "ForexTitans_LayerEA"},
        files={
            "file": (
                "AccountHistory.xlsx",
                _mt5_account_history_xlsx_overlapping(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert resp.status_code == 201, resp.text
    run = resp.json()
    m = run["results"]["metrics"]
    assert m["initial_capital"] == pytest.approx(25_000.0)
    assert m["num_trades"] == 3
    # Net P&L: (600 - 7 - 2) + (400 - 7) + (-100 - 3.5 - 0.5) = 591 + 393 - 104 = +880
    assert m["final_equity"] == pytest.approx(25_880.0)

    # 1. Monte Carlo works directly on imported MT5 run
    mc = await client.post(
        "/api/v1/monte-carlo/run",
        headers=headers,
        json={"backtest_run_id": run["id"], "num_simulations": 200, "seed": 42},
    )
    assert mc.status_code == 201, mc.text
    assert mc.json()["results"]["num_trades"] == 3

    # 2. Prop Firm Simulator works even on overlapping Layer EA trades!
    prof = await client.post(
        "/api/v1/prop-firm/profiles",
        headers=headers,
        json={
            "name": "100k Challenge",
            "account_size": 100_000,
            "profit_target_pct": 10.0,
            "max_daily_drawdown_pct": 5.0,
            "max_total_drawdown_pct": 10.0,
            "min_trading_days": 2,
        },
    )
    assert prof.status_code == 201
    sim = await client.post(
        "/api/v1/prop-firm/simulate",
        headers=headers,
        json={
            "backtest_run_id": run["id"],
            "profile_id": prof.json()["id"],
            "num_simulations": 200,
            "seed": 11,
        },
    )
    assert sim.status_code == 201, sim.text

    # 3. PDF report export works on imported MT5 run
    pdf = await client.get(f"/api/v1/reports/backtests/{run['id']}?format=pdf", headers=headers)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")


@pytest.mark.asyncio
async def test_import_flat_trade_csv(client: AsyncClient) -> None:
    headers = await _register_and_headers(client, "mt5-csv@quantlab.io")
    csv_bytes = (
        "open_time,close_time,symbol,type,lots,open_price,close_price,profit,commission,swap\n"
        "2025-01-02 10:00:00,2025-01-02 14:00:00,GBPUSD,buy,1.0,1.2500,1.2550,500.0,-6.0,0.0\n"
        "2025-01-03 09:00:00,2025-01-03 16:00:00,GBPUSD,sell,1.0,1.2540,1.2560,-200.0,-6.0,-1.0\n"
    ).encode("utf-8")
    resp = await client.post(
        "/api/v1/backtests/import-mt5",
        headers=headers,
        data={"initial_capital": "10000", "strategy_name": "Custom_MT5_CSV"},
        files={"file": ("trades.csv", csv_bytes, "text/csv")},
    )
    assert resp.status_code == 201, resp.text
    m = resp.json()["results"]["metrics"]
    assert m["num_trades"] == 2
    assert m["final_equity"] == pytest.approx(10_000.0 + 494.0 - 207.0)
