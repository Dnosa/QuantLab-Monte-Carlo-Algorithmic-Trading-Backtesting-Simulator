"""Signal generators. A strategy maps OHLCV bars to a target position per bar.

Target positions are computed using only information available at the *close* of
each bar (no look-ahead). The backtester executes them at the *next* bar's open.
"""

from typing import Any, Callable, Dict

import numpy as np
import pandas as pd


class StrategyConfigError(ValueError):
    """Raised when strategy parameters are invalid."""


def sma_crossover(df: pd.DataFrame, params: Dict[str, Any]) -> np.ndarray:
    """Simple moving-average crossover.

    Parameters:
        fast_period (int): fast SMA window (>= 1)
        slow_period (int): slow SMA window (> fast_period)
        allow_short (bool): go short when fast < slow (default False -> flat)

    Returns an int array of target positions: +1 long, -1 short, 0 flat.
    Bars inside the slow-SMA warm-up window are always flat.
    """
    try:
        fast = int(params.get("fast_period", 10))
        slow = int(params.get("slow_period", 30))
    except (TypeError, ValueError) as exc:
        raise StrategyConfigError("fast_period and slow_period must be integers") from exc
    allow_short = bool(params.get("allow_short", False))

    if fast < 1 or slow < 1:
        raise StrategyConfigError("SMA periods must be >= 1")
    if fast >= slow:
        raise StrategyConfigError("fast_period must be smaller than slow_period")

    close = df["close"].astype(float)
    fast_ma = close.rolling(fast, min_periods=fast).mean()
    slow_ma = close.rolling(slow, min_periods=slow).mean()

    valid = fast_ma.notna() & slow_ma.notna()
    target = np.zeros(len(df), dtype=int)
    target[(valid & (fast_ma > slow_ma)).to_numpy()] = 1
    if allow_short:
        target[(valid & (fast_ma < slow_ma)).to_numpy()] = -1
    return target


STRATEGY_REGISTRY: Dict[str, Callable[[pd.DataFrame, Dict[str, Any]], np.ndarray]] = {
    "sma_crossover": sma_crossover,
}


def generate_signals(strategy_type: str, df: pd.DataFrame, params: Dict[str, Any]) -> np.ndarray:
    """Dispatch to a registered strategy."""
    try:
        fn = STRATEGY_REGISTRY[strategy_type]
    except KeyError as exc:
        raise StrategyConfigError(
            f"Unknown strategy_type '{strategy_type}'. Available: {sorted(STRATEGY_REGISTRY)}"
        ) from exc
    return fn(df, params)
