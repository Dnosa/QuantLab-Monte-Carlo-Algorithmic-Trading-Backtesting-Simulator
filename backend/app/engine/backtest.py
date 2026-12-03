"""Event-driven, bar-by-bar backtester.

Execution model (documented assumptions):
* A target position decided at the close of bar ``t`` is filled at the OPEN of bar ``t+1``
  (no look-ahead). The signal on the final bar cannot be executed and is ignored.
* Slippage is a proportional adverse price move applied to every fill.
* Commission is ``commission_rate * notional`` charged on every fill (entry and exit).
* Position size = ``position_fraction`` of current cash equity (no leverage, so
  ``0 < position_fraction <= 1``), sized so entry commission can always be paid.
* Equity is marked to market at each bar's close.
* A position still open on the last bar is closed at that bar's close and flagged
  ``exit_reason="end_of_data"``.
* Fractional units are allowed. No margin, financing, spread or session modelling.
"""

from dataclasses import dataclass
from typing import List

import numpy as np
import pandas as pd


class BacktestInputError(ValueError):
    """Raised when backtest inputs are invalid."""


@dataclass
class TradeRecord:
    direction: int  # +1 long, -1 short
    entry_time: pd.Timestamp
    exit_time: pd.Timestamp
    entry_price: float  # actual fill incl. slippage
    exit_price: float
    quantity: float
    gross_pnl: float
    commission: float  # entry + exit
    slippage_cost: float  # entry + exit, in currency
    pnl: float  # net of commission (slippage is already inside fill prices)
    return_pct: float  # pnl / cash equity before entry
    exit_reason: str  # "signal" | "end_of_data"


@dataclass
class BacktestResult:
    trades: List[TradeRecord]
    equity: pd.Series  # indexed by bar timestamp
    initial_capital: float


def run_backtest(
    df: pd.DataFrame,
    target_positions: np.ndarray,
    *,
    initial_capital: float = 10_000.0,
    commission_rate: float = 0.0,
    slippage_rate: float = 0.0,
    position_fraction: float = 1.0,
) -> BacktestResult:
    for col in ("timestamp", "open", "close"):
        if col not in df.columns:
            raise BacktestInputError(f"DataFrame is missing required column '{col}'")
    if len(df) < 2:
        raise BacktestInputError("At least 2 bars are required to backtest")
    if len(target_positions) != len(df):
        raise BacktestInputError("target_positions length must equal number of bars")
    if not df["timestamp"].is_monotonic_increasing:
        raise BacktestInputError("Bars must be sorted by ascending timestamp")
    if initial_capital <= 0:
        raise BacktestInputError("initial_capital must be > 0")
    if not (0 < position_fraction <= 1):
        raise BacktestInputError("position_fraction must be in (0, 1] (no leverage)")
    if not (0 <= commission_rate < 1) or not (0 <= slippage_rate < 1):
        raise BacktestInputError("commission_rate and slippage_rate must be in [0, 1)")

    ts = pd.DatetimeIndex(df["timestamp"])
    opens = df["open"].to_numpy(dtype=float)
    closes = df["close"].to_numpy(dtype=float)
    if np.isnan(opens).any() or np.isnan(closes).any():
        raise BacktestInputError("open/close contain NaN; refusing to invent prices")
    targets = np.asarray(target_positions, dtype=int)
    n = len(df)

    cash = float(initial_capital)
    pos = 0
    qty = 0.0
    entry_fill = 0.0
    entry_time = ts[0]
    entry_comm = 0.0
    entry_slip = 0.0
    equity_before = cash
    equity = np.empty(n, dtype=float)
    trades: List[TradeRecord] = []

    def close_position(raw_price: float, when: pd.Timestamp, reason: str) -> None:
        nonlocal cash, pos, qty
        fill = raw_price * (1.0 - slippage_rate * pos)  # long sells lower, short buys higher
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
        if i > 0:
            desired = int(np.sign(targets[i - 1]))
            if desired != pos:
                if pos != 0:
                    close_position(opens[i], ts[i], "signal")
                if desired != 0:
                    raw = opens[i]
                    fill = raw * (1.0 + slippage_rate * desired)
                    equity_before = cash
                    qty = cash * position_fraction / (fill * (1.0 + commission_rate))
                    entry_comm = commission_rate * qty * fill
                    entry_slip = qty * abs(fill - raw)
                    cash -= entry_comm
                    pos = desired
                    entry_fill = fill
                    entry_time = ts[i]
        equity[i] = cash + (pos * qty * (closes[i] - entry_fill) if pos else 0.0)

    if pos != 0:
        close_position(closes[-1], ts[-1], "end_of_data")
        equity[-1] = cash

    return BacktestResult(
        trades=trades,
        equity=pd.Series(equity, index=ts, name="equity"),
        initial_capital=float(initial_capital),
    )
