"""MT5 Expert Advisor ports implemented as stateful bar-by-bar strategies with SL/TP/trailing.

Execution model (documented assumptions):
* Entry signals are evaluated on the CLOSE of bar ``t`` and filled at the OPEN of bar ``t+1``
  (zero look-ahead).
* Position sizing: ``qty = (equity * risk_per_trade_pct / 100) / abs(entry_fill - sl)``,
  capped so notional never exceeds ``max_notional_multiple * equity`` (default 10x, configurable)
  to prevent division-by-tiny-SL blowups on synthetic/noisy data.
* Intra-bar SL/TP checks on bar ``i``:
  - Gap-through open: if ``open[i]`` is already beyond SL (or TP), fill at ``open[i]``.
  - If BOTH SL and TP fall within ``[low[i], high[i]]`` on the same bar, we conservatively
    assume **SL is hit first**.
  - Slippage is applied adversely to entries, stop-loss fills, and market/signal exits;
    take-profit limit fills receive no adverse slippage.
* Commission is ``commission_rate * notional`` on both entry and exit.
* Open positions on the final bar are closed at that bar's close (``exit_reason="end_of_data"``).
"""

from typing import Any, Callable, Dict, List, Optional

import numpy as np
import pandas as pd

from app.engine.backtest import BacktestInputError, BacktestResult, TradeRecord
from app.engine.indicators import (
    align_completed_higher_tf,
    ema,
    find_nearest_fvg,
    linear_regression_slope,
    macd,
    parabolic_sar,
)
from app.engine.strategies import StrategyConfigError


def _validate_ohlc_df(df: pd.DataFrame, initial_capital: float, commission_rate: float, slippage_rate: float) -> None:
    for col in ("timestamp", "open", "high", "low", "close"):
        if col not in df.columns:
            raise BacktestInputError(f"DataFrame is missing required column '{col}'")
    if len(df) < 2:
        raise BacktestInputError("At least 2 bars are required to backtest")
    if not df["timestamp"].is_monotonic_increasing:
        raise BacktestInputError("Bars must be sorted by ascending timestamp")
    if initial_capital <= 0:
        raise BacktestInputError("initial_capital must be > 0")
    if not (0 <= commission_rate < 1) or not (0 <= slippage_rate < 1):
        raise BacktestInputError("commission_rate and slippage_rate must be in [0, 1)")
    for col in ("open", "high", "low", "close"):
        if np.isnan(df[col].to_numpy(dtype=float)).any():
            raise BacktestInputError(f"{col} contains NaN; refusing to invent prices")


def _size_position(
    cash: float,
    entry_fill: float,
    sl_price: float,
    risk_per_trade_pct: float,
    commission_rate: float,
    max_notional_multiple: float,
) -> float:
    sl_dist = abs(entry_fill - sl_price)
    if sl_dist <= 0 or cash <= 0:
        return 0.0
    risk_amount = cash * (risk_per_trade_pct / 100.0)
    raw_qty = risk_amount / sl_dist
    max_qty = (cash * max_notional_multiple) / (entry_fill * (1.0 + commission_rate))
    return float(min(raw_qty, max_qty))


def run_liquidity_sweep(
    df: pd.DataFrame,
    params: Dict[str, Any],
    *,
    initial_capital: float = 10_000.0,
    commission_rate: float = 0.0,
    slippage_rate: float = 0.0,
) -> BacktestResult:
    """Port of ``Strategy3_Liquidity_Sweep.mq5`` (Turtle Soup / Liquidity Sweep).

    Parameters:
        risk_per_trade_pct (float): % of equity risked per trade (default 1.0)
        pip_size (float): price per pip (default 0.0001 for 5-digit FX; use 0.01 for JPY)
        min_sweep_pips (float): minimum sweep beyond previous UTC day high/low (default 3.0)
        sl_buffer_pips (float): SL buffer beyond sweep candle wick (default 2.5)
        macd_fast (int): MACD fast EMA period (default 12)
        macd_slow (int): MACD slow EMA period (default 26)
        macd_signal (int): MACD signal SMA period (default 9)
        fvg_lookback (int): bars to scan for nearest FVG take-profit (default 50)
        fallback_rr (float): R:R multiple when no FVG is found (default 3.0)
        use_session_filter (bool): restrict entries to UTC session hours (default True)
        session_start_hour (int): inclusive UTC start hour (default 7)
        session_end_hour (int): exclusive UTC end hour (default 20)
        max_notional_multiple (float): leverage cap on risk-based sizing (default 10.0)
    """
    _validate_ohlc_df(df, initial_capital, commission_rate, slippage_rate)

    try:
        risk_pct = float(params.get("risk_per_trade_pct", 1.0))
        pip_size = float(params.get("pip_size", 0.0001))
        min_sweep_pips = float(params.get("min_sweep_pips", 3.0))
        sl_buffer_pips = float(params.get("sl_buffer_pips", 2.5))
        macd_fast = int(params.get("macd_fast", 12))
        macd_slow = int(params.get("macd_slow", 26))
        macd_signal = int(params.get("macd_signal", 9))
        fvg_lookback = int(params.get("fvg_lookback", 50))
        fallback_rr = float(params.get("fallback_rr", 3.0))
        use_session = bool(params.get("use_session_filter", True))
        start_hour = int(params.get("session_start_hour", 7))
        end_hour = int(params.get("session_end_hour", 20))
        max_mult = float(params.get("max_notional_multiple", 10.0))
    except (TypeError, ValueError) as exc:
        raise StrategyConfigError(f"Invalid liquidity_sweep parameters: {exc}") from exc

    if risk_pct <= 0 or risk_pct > 100:
        raise StrategyConfigError("risk_per_trade_pct must be in (0, 100]")
    if pip_size <= 0 or min_sweep_pips < 0 or sl_buffer_pips < 0 or fallback_rr <= 0:
        raise StrategyConfigError("pip_size, fallback_rr must be > 0 and buffers >= 0")
    if macd_fast < 1 or macd_slow <= macd_fast or macd_signal < 1:
        raise StrategyConfigError("MACD requires 1 <= macd_fast < macd_slow and macd_signal >= 1")
    if fvg_lookback < 1 or max_mult <= 0:
        raise StrategyConfigError("fvg_lookback >= 1 and max_notional_multiple > 0 required")
    if not (0 <= start_hour <= 23 and 1 <= end_hour <= 24 and start_hour < end_hour):
        raise StrategyConfigError("Session hours must satisfy 0 <= start_hour < end_hour <= 24")

    ts = pd.DatetimeIndex(df["timestamp"])
    opens = df["open"].to_numpy(dtype=float)
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    closes = df["close"].to_numpy(dtype=float)
    n = len(df)

    # Previous completed UTC day's High/Low
    prev_day = align_completed_higher_tf(df, "1D")
    pd_high = prev_day["htf_high"].to_numpy(dtype=float)
    pd_low = prev_day["htf_low"].to_numpy(dtype=float)

    # MACD histogram (MQL5: EMA fast/slow, SMA signal)
    _, _, hist_series = macd(df["close"], macd_fast, macd_slow, macd_signal)
    hist = hist_series.to_numpy(dtype=float)

    min_sweep = min_sweep_pips * pip_size
    sl_buffer = sl_buffer_pips * pip_size

    cash = float(initial_capital)
    pos = 0
    qty = 0.0
    entry_fill = 0.0
    entry_time = ts[0]
    entry_comm = 0.0
    entry_slip = 0.0
    equity_before = cash
    sl_price = 0.0
    tp_price = 0.0
    equity = np.empty(n, dtype=float)
    trades: List[TradeRecord] = []

    def close_position(raw_price: float, when: pd.Timestamp, reason: str, apply_slippage: bool) -> None:
        nonlocal cash, pos, qty
        fill = raw_price * (1.0 - slippage_rate * pos) if apply_slippage else raw_price
        exit_comm = commission_rate * qty * fill
        exit_slip = qty * abs(fill - raw_price)
        gross = pos * qty * (fill - entry_fill)
        cash += gross - exit_comm
        net = gross - entry_comm - exit_comm
        trades.append(
            TradeRecord(
                direction=pos,
                entry_time=entry_time,
                exit_time=when,
                entry_price=entry_fill,
                exit_price=fill,
                quantity=qty,
                gross_pnl=gross,
                commission=entry_comm + exit_comm,
                slippage_cost=entry_slip + exit_slip,
                pnl=net,
                return_pct=net / equity_before if equity_before else 0.0,
                exit_reason=reason,
            )
        )
        pos = 0
        qty = 0.0

    for i in range(n):
        # 1. Check intra-bar SL / TP for an open position on bar i
        if pos != 0:
            if pos == 1:
                if opens[i] <= sl_price:
                    close_position(opens[i], ts[i], "stop_loss", True)
                elif opens[i] >= tp_price:
                    close_position(opens[i], ts[i], "take_profit", False)
                elif lows[i] <= sl_price:
                    # Conservative tie-breaker: SL before TP if both touched in bar i
                    close_position(sl_price, ts[i], "stop_loss", True)
                elif highs[i] >= tp_price:
                    close_position(tp_price, ts[i], "take_profit", False)
            else:
                if opens[i] >= sl_price:
                    close_position(opens[i], ts[i], "stop_loss", True)
                elif opens[i] <= tp_price:
                    close_position(opens[i], ts[i], "take_profit", False)
                elif highs[i] >= sl_price:
                    close_position(sl_price, ts[i], "stop_loss", True)
                elif lows[i] <= tp_price:
                    close_position(tp_price, ts[i], "take_profit", False)

        # 2. Evaluate new entry from closed bar (i - 1), filled at opens[i]
        if pos == 0 and i >= 2:
            prev = i - 1
            in_session = (not use_session) or (start_hour <= ts[i].hour < end_hour)
            if (
                in_session
                and np.isfinite(pd_high[prev])
                and np.isfinite(pd_low[prev])
                and np.isfinite(hist[prev])
                and np.isfinite(hist[prev - 1])
            ):
                high_sweep = (
                    highs[prev] >= pd_high[prev] + min_sweep
                    and closes[prev] < pd_high[prev]
                    and hist[prev] < hist[prev - 1]
                )
                low_sweep = (
                    lows[prev] <= pd_low[prev] - min_sweep
                    and closes[prev] > pd_low[prev]
                    and hist[prev] > hist[prev - 1]
                )

                direction = -1 if high_sweep else (1 if low_sweep else 0)
                if direction != 0:
                    raw = opens[i]
                    fill = raw * (1.0 + slippage_rate * direction)
                    cand_sl = (highs[prev] + sl_buffer) if direction == -1 else (lows[prev] - sl_buffer)
                    sl_dist = (cand_sl - fill) if direction == -1 else (fill - cand_sl)

                    if sl_dist > 0:
                        fvg_tp = find_nearest_fvg(
                            highs, lows, prev,
                            search_above=(direction == 1),
                            ref_price=fill,
                            lookback=fvg_lookback,
                        )
                        cand_tp = (
                            fvg_tp
                            if fvg_tp is not None
                            else (fill + direction * sl_dist * fallback_rr)
                        )
                        sized = _size_position(cash, fill, cand_sl, risk_pct, commission_rate, max_mult)
                        if sized > 0:
                            equity_before = cash
                            qty = sized
                            entry_fill = fill
                            entry_time = ts[i]
                            entry_comm = commission_rate * qty * fill
                            entry_slip = qty * abs(fill - raw)
                            cash -= entry_comm
                            pos = direction
                            sl_price = cand_sl
                            tp_price = cand_tp

                            # Check whether bar i itself hits SL/TP after opening at opens[i]
                            if pos == 1:
                                if lows[i] <= sl_price:
                                    close_position(sl_price, ts[i], "stop_loss", True)
                                elif highs[i] >= tp_price:
                                    close_position(tp_price, ts[i], "take_profit", False)
                            else:
                                if highs[i] >= sl_price:
                                    close_position(sl_price, ts[i], "stop_loss", True)
                                elif lows[i] <= tp_price:
                                    close_position(tp_price, ts[i], "take_profit", False)

        equity[i] = cash + (pos * qty * (closes[i] - entry_fill) if pos else 0.0)

    if pos != 0:
        close_position(closes[-1], ts[-1], "end_of_data", True)
        equity[-1] = cash

    return BacktestResult(
        trades=trades,
        equity=pd.Series(equity, index=ts, name="equity"),
        initial_capital=float(initial_capital),
    )


def run_yield_trend(
    df: pd.DataFrame,
    params: Dict[str, Any],
    *,
    initial_capital: float = 10_000.0,
    commission_rate: float = 0.0,
    slippage_rate: float = 0.0,
) -> BacktestResult:
    """Port of ``Strategy4_Yield_Trend.mq5`` (Macro Yield Differential Trend-Following).

    Parameters:
        h4_ema_period (int): H4 EMA structural trend period (default 200)
        yield_lookback (int): H4 linear-regression lookback bars (default 50)
        h1_ema_period (int): base-timeframe pullback EMA period (default 20)
        sar_step (float): Parabolic SAR step (default 0.02)
        sar_maximum (float): Parabolic SAR max acceleration (default 0.2)
        risk_per_trade_pct (float): % of equity risked per trade (default 1.0)
        max_notional_multiple (float): leverage cap on risk-based sizing (default 10.0)

    Note: The MQL5 BoJ economic calendar 50% partial-close filter is omitted because
    OHLCV datasets do not include an economic news calendar feed.
    """
    _validate_ohlc_df(df, initial_capital, commission_rate, slippage_rate)

    try:
        h4_ema_period = int(params.get("h4_ema_period", 200))
        yield_lookback = int(params.get("yield_lookback", 50))
        h1_ema_period = int(params.get("h1_ema_period", 20))
        sar_step = float(params.get("sar_step", 0.02))
        sar_max = float(params.get("sar_maximum", 0.2))
        risk_pct = float(params.get("risk_per_trade_pct", 1.0))
        max_mult = float(params.get("max_notional_multiple", 10.0))
    except (TypeError, ValueError) as exc:
        raise StrategyConfigError(f"Invalid yield_trend parameters: {exc}") from exc

    if h4_ema_period < 1 or yield_lookback < 2 or h1_ema_period < 1:
        raise StrategyConfigError("EMA periods must be >= 1 and yield_lookback >= 2")
    if sar_step <= 0 or sar_max <= 0 or sar_step > sar_max:
        raise StrategyConfigError("Parabolic SAR requires 0 < sar_step <= sar_maximum")
    if risk_pct <= 0 or risk_pct > 100 or max_mult <= 0:
        raise StrategyConfigError("risk_per_trade_pct in (0, 100] and max_notional_multiple > 0 required")

    ts = pd.DatetimeIndex(df["timestamp"])
    opens = df["open"].to_numpy(dtype=float)
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    closes = df["close"].to_numpy(dtype=float)
    n = len(df)

    # Structural layer on completed 4h bars (zero look-ahead)
    indexed = pd.DataFrame({"close": closes}, index=ts)
    h4 = indexed["close"].resample("4h", label="left", closed="left").last().dropna()
    h4_ema_series = ema(h4, h4_ema_period)
    h4_slope_series = linear_regression_slope(h4, yield_lookback)
    h4_frame = pd.DataFrame(
        {"h4_close": h4, "h4_ema": h4_ema_series, "h4_slope": h4_slope_series}
    ).shift(1)  # shift(1) guarantees each base bar sees only the last COMPLETED H4 bar
    aligned_h4 = h4_frame.reindex(ts.floor("4h")).reset_index(drop=True)
    h4_close = aligned_h4["h4_close"].to_numpy(dtype=float)
    h4_ema = aligned_h4["h4_ema"].to_numpy(dtype=float)
    h4_slope = aligned_h4["h4_slope"].to_numpy(dtype=float)

    # Base-timeframe (H1) pullback EMA and Parabolic SAR
    h1_ema = ema(df["close"], h1_ema_period).to_numpy(dtype=float)
    sar = parabolic_sar(df["high"], df["low"], step=sar_step, maximum=sar_max).to_numpy(dtype=float)

    cash = float(initial_capital)
    pos = 0
    qty = 0.0
    entry_fill = 0.0
    entry_time = ts[0]
    entry_comm = 0.0
    entry_slip = 0.0
    equity_before = cash
    sl_price = 0.0
    pending_sar_exit = False
    equity = np.empty(n, dtype=float)
    trades: List[TradeRecord] = []

    def close_position(raw_price: float, when: pd.Timestamp, reason: str) -> None:
        nonlocal cash, pos, qty, pending_sar_exit
        fill = raw_price * (1.0 - slippage_rate * pos)
        exit_comm = commission_rate * qty * fill
        exit_slip = qty * abs(fill - raw_price)
        gross = pos * qty * (fill - entry_fill)
        cash += gross - exit_comm
        net = gross - entry_comm - exit_comm
        trades.append(
            TradeRecord(
                direction=pos,
                entry_time=entry_time,
                exit_time=when,
                entry_price=entry_fill,
                exit_price=fill,
                quantity=qty,
                gross_pnl=gross,
                commission=entry_comm + exit_comm,
                slippage_cost=entry_slip + exit_slip,
                pnl=net,
                return_pct=net / equity_before if equity_before else 0.0,
                exit_reason=reason,
            )
        )
        pos = 0
        qty = 0.0
        pending_sar_exit = False

    for i in range(n):
        # 1. Execute pending SAR reversal exit or intra-bar SL on bar i
        if pos != 0:
            if pending_sar_exit:
                close_position(opens[i], ts[i], "sar_reversal")
            elif pos == 1:
                if opens[i] <= sl_price:
                    close_position(opens[i], ts[i], "stop_loss")
                elif lows[i] <= sl_price:
                    close_position(sl_price, ts[i], "stop_loss")
            else:
                if opens[i] >= sl_price:
                    close_position(opens[i], ts[i], "stop_loss")
                elif highs[i] >= sl_price:
                    close_position(sl_price, ts[i], "stop_loss")

        # 2. If flat, check entry signal from closed bar (i - 1), filled at opens[i]
        if pos == 0 and i >= 1:
            prev = i - 1
            if (
                np.isfinite(h4_close[prev])
                and np.isfinite(h4_ema[prev])
                and np.isfinite(h4_slope[prev])
                and np.isfinite(h1_ema[prev])
                and np.isfinite(sar[prev])
            ):
                bullish_struct = (h4_close[prev] > h4_ema[prev]) and (h4_slope[prev] > 0.0)
                bearish_struct = (h4_close[prev] < h4_ema[prev]) and (h4_slope[prev] < 0.0)
                ema_touched = (lows[prev] <= h1_ema[prev]) and (h1_ema[prev] <= highs[prev])
                sar_bull = sar[prev] < closes[prev]
                sar_bear = sar[prev] > closes[prev]

                direction = 1 if (bullish_struct and ema_touched and sar_bull) else (
                    -1 if (bearish_struct and ema_touched and sar_bear) else 0
                )
                if direction != 0:
                    raw = opens[i]
                    fill = raw * (1.0 + slippage_rate * direction)
                    cand_sl = h4_ema[prev]
                    valid_sl = (cand_sl < fill) if direction == 1 else (cand_sl > fill)
                    if valid_sl:
                        sized = _size_position(cash, fill, cand_sl, risk_pct, commission_rate, max_mult)
                        if sized > 0:
                            equity_before = cash
                            qty = sized
                            entry_fill = fill
                            entry_time = ts[i]
                            entry_comm = commission_rate * qty * fill
                            entry_slip = qty * abs(fill - raw)
                            cash -= entry_comm
                            pos = direction
                            sl_price = cand_sl
                            pending_sar_exit = False

                            # Check intra-bar SL on the entry bar itself
                            if pos == 1 and lows[i] <= sl_price:
                                close_position(sl_price, ts[i], "stop_loss")
                            elif pos == -1 and highs[i] >= sl_price:
                                close_position(sl_price, ts[i], "stop_loss")

        # 3. Manage open position at close of bar i: SAR reversal or SAR trailing ratchet
        if pos != 0 and np.isfinite(sar[i]):
            if pos == 1:
                if sar[i] > closes[i]:
                    pending_sar_exit = True
                elif sar[i] > sl_price:
                    sl_price = sar[i]  # ratchet up only
            else:
                if sar[i] < closes[i]:
                    pending_sar_exit = True
                elif sar[i] < sl_price:
                    sl_price = sar[i]  # ratchet down only

        equity[i] = cash + (pos * qty * (closes[i] - entry_fill) if pos else 0.0)

    if pos != 0:
        close_position(closes[-1], ts[-1], "end_of_data")
        equity[-1] = cash

    return BacktestResult(
        trades=trades,
        equity=pd.Series(equity, index=ts, name="equity"),
        initial_capital=float(initial_capital),
    )


EA_STRATEGY_REGISTRY: Dict[str, Callable[..., BacktestResult]] = {
    "liquidity_sweep": run_liquidity_sweep,
    "yield_trend": run_yield_trend,
}

EA_ASSUMPTIONS: Dict[str, List[str]] = {
    "liquidity_sweep": [
        "Port of Strategy3_Liquidity_Sweep.mq5 (single symbol per uploaded dataset).",
        "Signals evaluate on bar close and fill at the next bar's open (no look-ahead).",
        "Previous-day High/Low are computed from strictly completed prior UTC days.",
        "Risk-based sizing uses risk_per_trade_pct / SL distance, capped at max_notional_multiple * equity.",
        "If both SL and TP fall inside the same bar, SL is conservatively assumed to hit first.",
    ],
    "yield_trend": [
        "Port of Strategy4_Yield_Trend.mq5 (H4 EMA-200 + LinReg slope structure, H1 EMA-20 pullback + SAR).",
        "H4 indicators are shifted by 1 completed 4h bar so base bars never see future H4 data.",
        "Initial SL is placed at H4 EMA-200 and ratcheted via Parabolic SAR; SAR reversal exits at next bar's open.",
        "The MQL5 BoJ economic calendar 50% partial-close filter is omitted (no news calendar in OHLCV data).",
    ],
}
