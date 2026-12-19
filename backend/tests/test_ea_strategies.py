"""Unit and API tests for indicators and the ported MT5 EAs (Liquidity Sweep & Yield Trend).

All price series below are synthetic deterministic fixtures designed to exercise exact
mathematical/execution rules — not real market data.
"""

import numpy as np
import pandas as pd
import pytest
from httpx import AsyncClient

from app.engine.ea_strategies import run_liquidity_sweep, run_yield_trend
from app.engine.indicators import (
    align_completed_higher_tf,
    ema,
    find_nearest_fvg,
    linear_regression_slope,
    macd,
    parabolic_sar,
)
from app.engine.strategies import StrategyConfigError


# ---------- indicators ----------

def test_linear_regression_slope_exact():
    # y = 2*x + 5 -> slope must be exactly 2.0
    s = pd.Series([5.0 + 2.0 * i for i in range(20)])
    slopes = linear_regression_slope(s, window=10)
    assert slopes.iloc[:9].isna().all()
    assert np.allclose(slopes.iloc[9:].to_numpy(), 2.0)


def test_macd_uses_sma_signal_matching_mql5():
    close = pd.Series(np.linspace(1.0, 2.0, 60))
    main, sig, hist = macd(close, fast_period=12, slow_period=26, signal_period=9)
    expected_sig = main.rolling(9, min_periods=9).mean()
    valid = sig.notna()
    assert valid.sum() > 20
    assert np.allclose(sig[valid], expected_sig[valid])
    assert np.allclose(hist[valid], (main - sig)[valid])


def test_parabolic_sar_tracks_trend_and_reverses():
    # Rising then sharply falling
    up = np.linspace(100.0, 120.0, 25)
    down = np.linspace(119.0, 95.0, 25)
    close = np.concatenate([up, down])
    high = pd.Series(close + 0.5)
    low = pd.Series(close - 0.5)
    sar = parabolic_sar(high, low, step=0.02, maximum=0.2)
    # During uptrend (bar 15), SAR is below low; during downtrend (bar 45), SAR is above high
    assert sar.iloc[15] < low.iloc[15]
    assert sar.iloc[45] > high.iloc[45]


def test_find_nearest_fvg_bullish_and_bearish():
    # Single Bearish FVG at k=5: low[3]=10.2 > high[5]=9.0 -> mid=9.6; bars 6..7 stay flat at 8.8..9.2 so no other FVG forms
    highs = np.array([10.0, 10.0, 10.0, 11.0, 10.5, 9.0, 9.2, 9.2])
    lows = np.array([9.5, 9.5, 9.5, 10.2, 9.1, 8.5, 8.6, 8.6])
    mid = find_nearest_fvg(highs, lows, bar_idx=7, search_above=True, ref_price=8.7, lookback=10)
    assert mid == pytest.approx(9.6)

    # Single Bullish FVG at k=5: high[3]=9.0 < low[5]=10.2 -> mid=9.6; bars 6..7 stay flat so no other FVG forms
    highs2 = np.array([10.0, 10.0, 10.0, 9.0, 10.3, 11.0, 10.9, 10.9])
    lows2 = np.array([9.5, 9.5, 9.5, 8.5, 9.2, 10.2, 10.1, 10.1])
    mid2 = find_nearest_fvg(highs2, lows2, bar_idx=7, search_above=False, ref_price=11.0, lookback=10)
    assert mid2 == pytest.approx(9.6)


def test_align_completed_higher_tf_has_zero_lookahead():
    # Two full UTC days of hourly bars
    ts = pd.date_range("2024-01-01 00:00", periods=48, freq="1h", tz="UTC")
    df = pd.DataFrame({
        "timestamp": ts,
        "open": np.arange(48, dtype=float) + 100.0,
        "high": np.arange(48, dtype=float) + 101.0,
        "low": np.arange(48, dtype=float) + 99.0,
        "close": np.arange(48, dtype=float) + 100.5,
    })
    aligned = align_completed_higher_tf(df, "1D")
    # Day 1 bars (0..23) have no prior completed day -> NaN
    assert aligned["htf_high"].iloc[:24].isna().all()
    # Day 2 bars (24..47) all see Day 1's exact max high (bar 23 high = 124.0) and min low (bar 0 low = 99.0)
    assert (aligned["htf_high"].iloc[24:] == 124.0).all()
    assert (aligned["htf_low"].iloc[24:] == 99.0).all()


# ---------- Strategy 3: Liquidity Sweep ----------

def _make_m15_sweep_fixture() -> pd.DataFrame:
    """3 days of M15 bars (288 bars) with explicit high-sweep (SHORT) and low-sweep (LONG) events."""
    ts = pd.date_range("2024-01-01 00:00", periods=288, freq="15min", tz="UTC")
    # Day 0: gentle wave around 1.1000 so MACD is warmed up and Day 0 range is [1.0980, 1.1020]
    i = np.arange(288)
    base = 1.1000 + 0.0015 * np.sin(i / 8.0)
    opens = base.copy()
    closes = base.copy()
    highs = base + 0.0005
    lows = base - 0.0005

    # Day 1 (bars 96..191): force a clear high sweep during London session (bar 130 = 08:30 UTC)
    # First drive MACD histogram downward by stepping closes down slightly before bar 130
    for k in range(120, 131):
        closes[k] = 1.1012 - 0.00015 * (k - 120)
        opens[k] = closes[k] + 0.0001
        highs[k] = opens[k] + 0.0002
        lows[k] = closes[k] - 0.0002
    # Bar 130: wick sweeps > 3 pips above Day 0 high (~1.1020), closes back below Day 0 high
    highs[130] = 1.1030
    closes[130] = 1.0995
    lows[130] = 1.0990
    # Following bars drop sharply to hit TP
    for k in range(131, 160):
        opens[k] = 1.0994 - 0.0004 * (k - 131)
        closes[k] = opens[k] - 0.0003
        highs[k] = opens[k] + 0.0001
        lows[k] = closes[k] - 0.0002

    # Day 2 (bars 192..287): settle near day1_low, then accelerate upward so MACD histogram rises at bar 230
    day1_low = float(lows[96:192].min())
    for k in range(192, 224):
        closes[k] = day1_low + 0.0004
        opens[k] = day1_low + 0.0004
        highs[k] = day1_low + 0.0006
        lows[k] = day1_low + 0.0002
    for k in range(224, 231):
        closes[k] = day1_low + 0.0005 + 0.00025 * (k - 224) ** 1.4
        opens[k] = closes[k - 1]
        highs[k] = max(opens[k], closes[k]) + 0.0002
        lows[k] = min(opens[k], closes[k]) - 0.0002
    # Bar 230: wick sweeps > 3 pips below day1_low, closes above day1_low
    lows[230] = day1_low - 0.0006
    for k in range(231, 260):
        opens[k] = closes[k - 1]
        closes[k] = opens[k] + 0.0004
        highs[k] = closes[k] + 0.0002
        lows[k] = opens[k] - 0.0001

    # Enforce strict OHLC invariants on every bar so CSV validation always passes
    highs = np.maximum(highs, np.maximum(opens, closes))
    lows = np.minimum(lows, np.minimum(opens, closes))

    return pd.DataFrame({
        "timestamp": ts,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": 1000.0,
    })


def test_liquidity_sweep_executes_short_and_long_with_sl_tp():
    df = _make_m15_sweep_fixture()
    res = run_liquidity_sweep(
        df,
        {"risk_per_trade_pct": 1.0, "pip_size": 0.0001, "min_sweep_pips": 3.0, "sl_buffer_pips": 2.5},
        initial_capital=10_000.0,
    )
    assert len(res.trades) >= 2
    directions = {t.direction for t in res.trades}
    assert directions == {-1, 1}
    assert any(t.exit_reason in ("take_profit", "stop_loss") for t in res.trades)
    # Cash accounting identity: final equity == initial + sum(net trade pnl)
    assert res.equity.iloc[-1] == pytest.approx(10_000.0 + sum(t.pnl for t in res.trades), rel=1e-9)


def test_liquidity_sweep_session_filter_blocks_off_hours():
    df = _make_m15_sweep_fixture()
    # Restrict session to 22..23 UTC (neither bar 131 nor bar 231 is in 22..23 UTC)
    res = run_liquidity_sweep(
        df,
        {"use_session_filter": True, "session_start_hour": 22, "session_end_hour": 23},
        initial_capital=10_000.0,
    )
    assert len(res.trades) == 0


def test_liquidity_sweep_invalid_params_rejected():
    df = _make_m15_sweep_fixture()
    with pytest.raises(StrategyConfigError):
        run_liquidity_sweep(df, {"macd_fast": 30, "macd_slow": 10})
    with pytest.raises(StrategyConfigError):
        run_liquidity_sweep(df, {"risk_per_trade_pct": 0})
    with pytest.raises(StrategyConfigError):
        run_liquidity_sweep(df, {"session_start_hour": 20, "session_end_hour": 7})


# ---------- Strategy 4: Yield Trend ----------

def _make_h1_yield_trend_fixture() -> pd.DataFrame:
    """600 H1 bars (~150 H4 bars) with a steady uptrend, pullbacks to H1 EMA, then a reversal."""
    n = 600
    ts = pd.date_range("2024-01-01 00:00", periods=n, freq="1h", tz="UTC")
    i = np.arange(n, dtype=float)
    # Gentle uptrend for 480 bars with periodic dips touching EMA, then sharp drop to trigger SAR exit
    trend = np.where(i < 480, 140.0 + 0.05 * i + 0.8 * np.sin(i / 6.0), 164.0 - 0.15 * (i - 480))
    opens = np.concatenate([[trend[0]], trend[:-1]])
    closes = trend
    highs = np.maximum(opens, closes) + 0.4
    lows = np.minimum(opens, closes) - 0.4
    return pd.DataFrame({
        "timestamp": ts,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": 1000.0,
    })


def test_yield_trend_enters_on_h4_structure_and_exits_on_sar_or_sl():
    df = _make_h1_yield_trend_fixture()
    # Use smaller H4 EMA (30) & lookback (15) so 150 H4 bars provide ample post-warmup history
    res = run_yield_trend(
        df,
        {"h4_ema_period": 30, "yield_lookback": 15, "h1_ema_period": 10, "risk_per_trade_pct": 1.0},
        initial_capital=10_000.0,
    )
    assert len(res.trades) >= 1
    assert any(t.direction == 1 for t in res.trades)
    assert any(t.exit_reason in ("sar_reversal", "stop_loss") for t in res.trades)
    assert res.equity.iloc[-1] == pytest.approx(10_000.0 + sum(t.pnl for t in res.trades), rel=1e-9)


def test_yield_trend_invalid_params_rejected():
    df = _make_h1_yield_trend_fixture()
    with pytest.raises(StrategyConfigError):
        run_yield_trend(df, {"sar_step": 0.5, "sar_maximum": 0.2})
    with pytest.raises(StrategyConfigError):
        run_yield_trend(df, {"yield_lookback": 1})


# ---------- API end-to-end (Backtest -> Monte Carlo) ----------

@pytest.mark.asyncio
async def test_api_backtest_and_monte_carlo_for_ported_eas(client: AsyncClient, auth_headers: dict):
    # 1. Liquidity Sweep via API -> Monte Carlo
    df_sweep = _make_m15_sweep_fixture()
    csv_sweep = df_sweep.assign(
        timestamp=df_sweep["timestamp"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    ).to_csv(index=False).encode()
    up1 = await client.post(
        "/api/v1/market-data/upload",
        headers=auth_headers,
        files={"file": ("eurusd_m15.csv", csv_sweep, "text/csv")},
    )
    assert up1.status_code == 201, up1.text
    ds1 = up1.json()["dataset"]["id"]

    bt1 = await client.post(
        "/api/v1/backtests/run",
        headers=auth_headers,
        json={
            "dataset_id": ds1,
            "strategy_type": "liquidity_sweep",
            "parameters": {"risk_per_trade_pct": 1.0, "pip_size": 0.0001, "min_sweep_pips": 3.0},
        },
    )
    assert bt1.status_code == 201, bt1.text
    run1 = bt1.json()
    assert run1["results"]["strategy_type"] == "liquidity_sweep"
    assert run1["results"]["metrics"]["num_trades"] >= 2
    assert any("Strategy3_Liquidity_Sweep.mq5" in a for a in run1["results"]["assumptions"])

    mc1 = await client.post(
        "/api/v1/monte-carlo/run",
        headers=auth_headers,
        json={"backtest_run_id": run1["id"], "num_simulations": 200, "seed": 42},
    )
    assert mc1.status_code == 201, mc1.text

    # 2. Yield Trend via API
    df_yt = _make_h1_yield_trend_fixture()
    csv_yt = df_yt.assign(
        timestamp=df_yt["timestamp"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    ).to_csv(index=False).encode()
    up2 = await client.post(
        "/api/v1/market-data/upload",
        headers=auth_headers,
        files={"file": ("usdjpy_h1.csv", csv_yt, "text/csv")},
    )
    assert up2.status_code == 201, up2.text
    ds2 = up2.json()["dataset"]["id"]

    bt2 = await client.post(
        "/api/v1/backtests/run",
        headers=auth_headers,
        json={
            "dataset_id": ds2,
            "strategy_type": "yield_trend",
            "parameters": {"h4_ema_period": 30, "yield_lookback": 15, "h1_ema_period": 10},
        },
    )
    assert bt2.status_code == 201, bt2.text
    run2 = bt2.json()
    assert run2["results"]["strategy_type"] == "yield_trend"
    assert run2["results"]["metrics"]["num_trades"] >= 1
    assert any("Strategy4_Yield_Trend.mq5" in a for a in run2["results"]["assumptions"])
