"""Technical indicators and multi-timeframe helpers matching MQL5 definitions.

All functions are causal (no look-ahead): the value at index ``i`` depends only on
bars ``0 .. i``.
"""

from typing import Optional, Tuple

import numpy as np
import pandas as pd


def ema(series: pd.Series, period: int) -> pd.Series:
    """Exponential moving average with standard smoothing ``alpha = 2 / (period + 1)``.

    Warm-up bars before ``period`` are NaN (matches MQL5 ``iMA(..., MODE_EMA)``).
    """
    if period < 1:
        raise ValueError("EMA period must be >= 1")
    return series.astype(float).ewm(span=period, adjust=False, min_periods=period).mean()


def macd(
    series: pd.Series,
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9,
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """MACD matching MQL5 ``iMACD``: EMA(fast) - EMA(slow), with SMA signal line.

    Returns ``(main, signal, histogram)``.
    """
    if fast_period < 1 or slow_period < 1 or signal_period < 1:
        raise ValueError("MACD periods must be >= 1")
    if fast_period >= slow_period:
        raise ValueError("fast_period must be smaller than slow_period")
    fast_ema = ema(series, fast_period)
    slow_ema = ema(series, slow_period)
    main = fast_ema - slow_ema
    signal = main.rolling(signal_period, min_periods=signal_period).mean()
    hist = main - signal
    return main, signal, hist


def linear_regression_slope(series: pd.Series, window: int) -> pd.Series:
    """Rolling ordinary least-squares slope in price-per-bar (matches ``CalcLinRegSlope``)."""
    if window < 2:
        raise ValueError("Linear regression window must be >= 2")
    values = series.to_numpy(dtype=float)
    n = len(values)
    out = np.full(n, np.nan, dtype=float)
    if n < window:
        return pd.Series(out, index=series.index, name="linreg_slope")

    x = np.arange(window, dtype=float)
    x_centered = x - x.mean()
    denom = float(np.dot(x_centered, x_centered))
    if denom <= 0:
        return pd.Series(out, index=series.index, name="linreg_slope")

    # Vectorised sliding window dot product
    windows = np.lib.stride_tricks.sliding_window_view(values, window)
    slopes = (windows @ x_centered) / denom
    out[window - 1 :] = slopes
    return pd.Series(out, index=series.index, name="linreg_slope")


def parabolic_sar(
    high: pd.Series,
    low: pd.Series,
    step: float = 0.02,
    maximum: float = 0.2,
) -> pd.Series:
    """Wilder's Parabolic SAR (matches MQL5 ``iSAR``)."""
    if step <= 0 or maximum <= 0 or step > maximum:
        raise ValueError("Parabolic SAR requires 0 < step <= maximum")
    h = high.to_numpy(dtype=float)
    lo = low.to_numpy(dtype=float)
    n = len(h)
    sar = np.full(n, np.nan, dtype=float)
    if n < 2:
        return pd.Series(sar, index=high.index, name="sar")

    # Initial trend from first two bars
    bull = h[1] >= h[0]
    ep = h[1] if bull else lo[1]
    sar[0] = lo[0] if bull else h[0]
    sar[1] = lo[0] if bull else h[0]
    af = step

    for i in range(2, n):
        prev_sar = sar[i - 1]
        cand = prev_sar + af * (ep - prev_sar)
        if bull:
            # SAR cannot rise above the lows of the previous two bars
            cand = min(cand, lo[i - 1], lo[i - 2])
            if lo[i] < cand:
                # Reversal to bearish
                bull = False
                sar[i] = max(ep, h[i - 1], h[i])
                ep = lo[i]
                af = step
            else:
                sar[i] = cand
                if h[i] > ep:
                    ep = h[i]
                    af = min(af + step, maximum)
        else:
            # SAR cannot fall below the highs of the previous two bars
            cand = max(cand, h[i - 1], h[i - 2])
            if h[i] > cand:
                # Reversal to bullish
                bull = True
                sar[i] = min(ep, lo[i - 1], lo[i])
                ep = h[i]
                af = step
            else:
                sar[i] = cand
                if lo[i] < ep:
                    ep = lo[i]
                    af = min(af + step, maximum)

    return pd.Series(sar, index=high.index, name="sar")


def find_nearest_fvg(
    highs: np.ndarray,
    lows: np.ndarray,
    bar_idx: int,
    *,
    search_above: bool,
    ref_price: float,
    lookback: int = 50,
) -> Optional[float]:
    """Scan the last ``lookback`` closed bars up to ``bar_idx`` for the nearest Fair Value Gap.

    Matches ``FindNearestFVG`` in ``Strategy3_Liquidity_Sweep.mq5``:
    * Bearish FVG (``search_above=True``, BUY TP): ``low[k-2] > high[k]``, midpoint > ``ref_price``.
    * Bullish FVG (``search_above=False``, SELL TP): ``high[k-2] < low[k]``, midpoint < ``ref_price``.
    """
    if bar_idx < 2 or lookback < 1:
        return None
    start = max(2, bar_idx - lookback + 1)
    best_mid: Optional[float] = None
    best_dist = float("inf")

    for k in range(bar_idx, start - 1, -1):
        if search_above:
            if lows[k - 2] > highs[k]:
                mid = 0.5 * (lows[k - 2] + highs[k])
                if mid > ref_price:
                    dist = mid - ref_price
                    if dist < best_dist:
                        best_dist = dist
                        best_mid = mid
        else:
            if highs[k - 2] < lows[k]:
                mid = 0.5 * (highs[k - 2] + lows[k])
                if mid < ref_price:
                    dist = ref_price - mid
                    if dist < best_dist:
                        best_dist = dist
                        best_mid = mid
    return best_mid


def align_completed_higher_tf(
    df: pd.DataFrame,
    rule: str,
) -> pd.DataFrame:
    """Resample OHLCV to a higher timeframe (e.g. '1D', '4h') and align each base bar
    strictly to the last *completed* higher-timeframe bar (zero look-ahead).

    Returns a DataFrame indexed identically to ``df`` with columns
    ``htf_open, htf_high, htf_low, htf_close`` plus the resampled frame's period start.
    """
    ts = pd.DatetimeIndex(df["timestamp"])
    indexed = pd.DataFrame(
        {
            "open": df["open"].to_numpy(dtype=float),
            "high": df["high"].to_numpy(dtype=float),
            "low": df["low"].to_numpy(dtype=float),
            "close": df["close"].to_numpy(dtype=float),
        },
        index=ts,
    )
    htf = indexed.resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}
    ).dropna(subset=["open", "high", "low", "close"])

    # A higher-TF bar starting at ``t0`` with span ``rule`` is only completed once
    # we reach the next higher-TF bucket (i.e. shift(1) in bucket space).
    htf_shifted = htf.shift(1)
    bucket = ts.floor(rule)
    aligned = htf_shifted.reindex(bucket).reset_index(drop=True)
    aligned.columns = ["htf_open", "htf_high", "htf_low", "htf_close"]
    return aligned
