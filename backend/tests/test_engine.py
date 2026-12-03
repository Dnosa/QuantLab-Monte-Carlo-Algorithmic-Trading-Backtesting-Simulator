"""Unit tests for the pure quantitative engine (strategies, backtester, metrics, Monte Carlo).

Expected values below are derived by hand from tiny synthetic price arrays; the arrays exist
only to exercise the arithmetic and are not market data.
"""

import numpy as np
import pandas as pd
import pytest

from app.engine.backtest import BacktestInputError, run_backtest
from app.engine.metrics import compute_metrics, max_drawdown, periods_per_year
from app.engine.monte_carlo import MonteCarloInputError, run_monte_carlo
from app.engine.strategies import StrategyConfigError, generate_signals, sma_crossover


def make_df(opens, closes):
    n = len(opens)
    return pd.DataFrame({
        "timestamp": pd.date_range("2024-01-01", periods=n, freq="1D", tz="UTC"),
        "open": opens, "high": np.maximum(opens, closes), "low": np.minimum(opens, closes),
        "close": closes, "volume": 0.0,
    })


# ---------- backtester ----------

def test_long_trade_exact_pnl_no_costs():
    df = make_df([100, 100, 110, 120, 130], [100, 105, 115, 125, 130])
    res = run_backtest(df, np.array([1, 1, 0, 0, 0]), initial_capital=10_000)
    assert len(res.trades) == 1
    t = res.trades[0]
    assert t.entry_price == 100 and t.exit_price == 120
    assert t.quantity == pytest.approx(100)
    assert t.pnl == pytest.approx(2000)
    assert t.return_pct == pytest.approx(0.2)
    assert t.exit_reason == "signal"
    assert list(res.equity.round(6)) == [10_000, 10_500, 11_500, 12_000, 12_000]


def test_short_trade_profits_when_price_falls():
    df = make_df([100, 100, 90, 80, 80], [100, 95, 85, 80, 80])
    res = run_backtest(df, np.array([-1, -1, 0, 0, 0]), initial_capital=10_000)
    t = res.trades[0]
    assert t.direction == -1
    assert t.pnl == pytest.approx(100 * 20)  # qty 100, sold 100 -> covered 80
    assert res.equity.iloc[-1] == pytest.approx(12_000)


def test_costs_match_closed_form_and_equity_identity():
    c, s = 0.01, 0.01
    df = make_df([100, 100, 110, 120, 130], [100, 105, 115, 125, 130])
    res = run_backtest(df, np.array([1, 1, 0, 0, 0]), initial_capital=10_000,
                       commission_rate=c, slippage_rate=s)
    t = res.trades[0]
    entry_fill, exit_fill = 100 * 1.01, 120 * 0.99
    qty = 10_000 / (entry_fill * (1 + c))
    comm = c * qty * entry_fill + c * qty * exit_fill
    assert t.entry_price == pytest.approx(entry_fill)
    assert t.exit_price == pytest.approx(exit_fill)
    assert t.quantity == pytest.approx(qty)
    assert t.commission == pytest.approx(comm)
    assert t.pnl == pytest.approx(qty * (exit_fill - entry_fill) - comm)
    assert t.slippage_cost == pytest.approx(qty * 1.0 + qty * 1.2)
    # cash identity: final equity = initial + sum(net trade pnl)
    assert res.equity.iloc[-1] == pytest.approx(10_000 + t.pnl)


def test_signal_on_last_bar_is_not_executed():
    df = make_df([100] * 5, [100] * 5)
    res = run_backtest(df, np.array([0, 0, 0, 0, 1]))
    assert res.trades == []
    assert (res.equity == 10_000).all()


def test_open_position_closed_at_end_of_data():
    df = make_df([100, 100, 100, 100, 100], [100, 101, 102, 103, 110])
    res = run_backtest(df, np.array([1, 1, 1, 1, 1]), initial_capital=10_000)
    t = res.trades[0]
    assert t.exit_reason == "end_of_data"
    assert t.exit_price == 110
    assert res.equity.iloc[-1] == pytest.approx(11_000)


def test_position_fraction_limits_exposure():
    df = make_df([100, 100, 100, 100], [100, 100, 100, 110])
    res = run_backtest(df, np.array([1, 1, 1, 1]), initial_capital=10_000, position_fraction=0.5)
    assert res.trades[0].quantity == pytest.approx(50)
    assert res.equity.iloc[-1] == pytest.approx(10_500)


def test_flip_closes_then_opens_same_bar():
    df = make_df([100, 100, 100, 100], [100, 100, 100, 100])
    res = run_backtest(df, np.array([1, -1, -1, -1]))
    assert [t.direction for t in res.trades] == [1, -1]
    assert res.trades[0].exit_time == res.trades[1].entry_time


@pytest.mark.parametrize("kwargs", [
    {"position_fraction": 1.5}, {"position_fraction": 0}, {"initial_capital": 0},
    {"commission_rate": -0.1}, {"slippage_rate": 1.0},
])
def test_invalid_parameters_rejected(kwargs):
    df = make_df([100] * 4, [100] * 4)
    with pytest.raises(BacktestInputError):
        run_backtest(df, np.zeros(4, dtype=int), **kwargs)


def test_unsorted_nan_and_length_inputs_rejected():
    df = make_df([100] * 4, [100] * 4)
    with pytest.raises(BacktestInputError):
        run_backtest(df.iloc[::-1].reset_index(drop=True), np.zeros(4, dtype=int))
    bad = df.copy()
    bad.loc[1, "close"] = np.nan
    with pytest.raises(BacktestInputError):
        run_backtest(bad, np.zeros(4, dtype=int))
    with pytest.raises(BacktestInputError):
        run_backtest(df, np.zeros(3, dtype=int))


# ---------- strategies ----------

def test_sma_warmup_is_flat_and_signs_follow_trend():
    closes = list(range(1, 41))  # strictly rising -> fast > slow after warm-up
    df = make_df(closes, closes)
    sig = sma_crossover(df, {"fast_period": 3, "slow_period": 10})
    assert (sig[:9] == 0).all()
    assert (sig[9:] == 1).all()
    falling = make_df(closes[::-1], closes[::-1])
    assert (sma_crossover(falling, {"fast_period": 3, "slow_period": 10})[9:] == 0).all()
    assert (sma_crossover(falling, {"fast_period": 3, "slow_period": 10, "allow_short": True})[9:] == -1).all()


def test_sma_has_no_lookahead():
    rng = np.random.default_rng(0)
    closes = 100 + rng.normal(size=60).cumsum()
    df = make_df(closes, closes)
    base = sma_crossover(df, {"fast_period": 3, "slow_period": 8})
    altered = closes.copy()
    altered[40:] += 50  # change the future only
    sig2 = sma_crossover(make_df(altered, altered), {"fast_period": 3, "slow_period": 8})
    assert (base[:40] == sig2[:40]).all()


def test_strategy_param_validation():
    df = make_df([1.0] * 20, [1.0] * 20)
    with pytest.raises(StrategyConfigError):
        sma_crossover(df, {"fast_period": 10, "slow_period": 5})
    with pytest.raises(StrategyConfigError):
        sma_crossover(df, {"fast_period": "x", "slow_period": 5})
    with pytest.raises(StrategyConfigError):
        generate_signals("nope", df, {})


# ---------- metrics ----------

def test_max_drawdown_known_values():
    out = max_drawdown(np.array([100, 120, 90, 95, 130.0]))
    assert out["max_drawdown"] == pytest.approx(90 / 120 - 1)
    assert out["max_drawdown_duration_bars"] == 2


@pytest.mark.parametrize("tf,expected", [("1d", 252), ("1h", 252 * 24), ("15m", 252 * 96), ("1w", 52), ("2d", 126)])
def test_periods_per_year(tf, expected):
    assert periods_per_year(tf) == pytest.approx(expected)
    assert periods_per_year("1h", 365) == pytest.approx(365 * 24)


def test_periods_per_year_rejects_garbage():
    with pytest.raises(ValueError):
        periods_per_year("weekly")


def test_metrics_match_manual_numpy():
    rng = np.random.default_rng(1)
    eq = pd.Series(10_000 * np.cumprod(1 + rng.normal(0.001, 0.01, 250)),
                   index=pd.date_range("2024-01-01", periods=250, freq="1D", tz="UTC"))
    m = compute_metrics(eq, [], initial_capital=10_000, periods_per_year_=252)
    r = eq.pct_change().dropna().to_numpy()
    assert m["sharpe_ratio"] == pytest.approx(r.mean() / r.std(ddof=1) * np.sqrt(252))
    assert m["annualized_volatility"] == pytest.approx(r.std(ddof=1) * np.sqrt(252))
    assert m["total_return"] == pytest.approx(eq.iloc[-1] / 10_000 - 1)
    q = np.quantile(r, 0.05)
    assert m["historical_var_per_bar"]["0.95"]["var"] == pytest.approx(max(-q, 0))
    assert m["historical_var_per_bar"]["0.95"]["cvar"] >= m["historical_var_per_bar"]["0.95"]["var"]
    assert m["num_trades"] == 0 and m["win_rate"] is None


def test_undefined_statistics_are_none_not_invented():
    eq = pd.Series([10_000.0] * 10, index=pd.date_range("2024-01-01", periods=10, freq="1D", tz="UTC"))
    m = compute_metrics(eq, [], initial_capital=10_000, periods_per_year_=252)
    assert m["sharpe_ratio"] is None and m["sortino_ratio"] is None
    assert m["max_drawdown"] == 0


def test_trade_stats_from_backtest():
    df = make_df([100, 100, 110, 110, 100, 100, 95, 95], [100, 105, 110, 105, 100, 98, 95, 95])
    res = run_backtest(df, np.array([1, 1, 0, 1, 1, 0, 0, 0]), initial_capital=10_000)
    m = compute_metrics(res.equity, res.trades, initial_capital=10_000, periods_per_year_=252)
    assert m["num_trades"] == len(res.trades) == 2
    pnls = [t.pnl for t in res.trades]
    assert m["win_rate"] == pytest.approx(sum(p > 0 for p in pnls) / 2)
    wins = sum(p for p in pnls if p > 0)
    losses = -sum(p for p in pnls if p < 0)
    assert m["profit_factor"] == pytest.approx(wins / losses)
    assert m["expectancy_per_trade"] == pytest.approx(np.mean(pnls))


# ---------- Monte Carlo ----------

RETURNS = [0.05, -0.02, 0.03, -0.04, 0.06, 0.01, -0.03, 0.02, 0.04, -0.01]


def test_monte_carlo_reproducible_with_seed_and_different_without():
    a = run_monte_carlo(RETURNS, initial_capital=10_000, num_simulations=500, seed=42)
    b = run_monte_carlo(RETURNS, initial_capital=10_000, num_simulations=500, seed=42)
    c = run_monte_carlo(RETURNS, initial_capital=10_000, num_simulations=500, seed=43)
    assert a == b
    assert a["final_equity"]["mean"] != c["final_equity"]["mean"]


def test_shuffle_preserves_final_equity_and_varies_drawdown():
    out = run_monte_carlo(RETURNS, initial_capital=10_000, num_simulations=400, method="shuffle", seed=1)
    expected = 10_000 * np.prod(1 + np.array(RETURNS))
    assert out["final_equity"]["std"] == pytest.approx(0, abs=1e-6)
    assert out["final_equity"]["mean"] == pytest.approx(expected)
    dd = out["max_drawdown"]["percentiles"]
    assert dd["p5"] < dd["p95"]  # ordering of trades changes the drawdown


def test_all_winning_trades_never_ruin():
    out = run_monte_carlo([0.01, 0.02, 0.03], initial_capital=1_000, num_simulations=200, seed=3)
    assert out["probability_of_profit"] == 1.0
    assert out["probability_of_ruin"] == 0.0
    assert out["max_drawdown"]["mean"] == 0.0


def test_certain_ruin_when_all_trades_lose():
    out = run_monte_carlo([-0.3, -0.3, -0.3], initial_capital=1_000, num_simulations=200, seed=3,
                          ruin_drawdown=0.5)
    assert out["probability_of_profit"] == 0.0
    assert out["probability_of_ruin"] == 1.0


def test_fan_percentiles_are_ordered_and_start_at_capital():
    out = run_monte_carlo(RETURNS, initial_capital=10_000, num_simulations=300, seed=5)
    fan = out["equity_fan"]
    assert fan["p5"][0] == fan["p95"][0] == 10_000
    assert all(lo <= mid <= hi for lo, mid, hi in zip(fan["p5"], fan["p50"], fan["p95"]))
    lv = out["confidence_levels"]
    assert lv["0.99"]["worst_case_total_return"] <= lv["0.9"]["worst_case_total_return"]


@pytest.mark.parametrize("kwargs,returns", [
    ({}, [0.01]), ({}, [0.01, -1.0]), ({"num_simulations": 0}, RETURNS),
    ({"method": "magic"}, RETURNS), ({"ruin_drawdown": 0}, RETURNS),
    ({"confidence_levels": [1.5]}, RETURNS), ({"initial_capital": -1}, RETURNS),
])
def test_monte_carlo_input_validation(kwargs, returns):
    args = {"initial_capital": 1000, "num_simulations": 10, **kwargs}
    with pytest.raises(MonteCarloInputError):
        run_monte_carlo(returns, **args)
