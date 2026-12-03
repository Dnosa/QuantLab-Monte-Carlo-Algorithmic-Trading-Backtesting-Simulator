"""Performance and risk metrics computed from an equity curve and trade list.

Conventions:
* Returns are simple per-bar returns of the equity curve.
* ``periods_per_year`` is an explicit input; use :func:`periods_per_year` to derive it
  from a timeframe string under a stated trading-calendar assumption.
* Undefined statistics (e.g. Sharpe with zero volatility, profit factor with no
  losing trades) are returned as ``None`` - never as a made-up number.
* VaR / CVaR are historical (empirical), per bar, reported as positive loss fractions.
"""

import math
import re
from typing import Any, Dict, Optional, Sequence

import numpy as np
import pandas as pd

from app.engine.backtest import TradeRecord


def periods_per_year(timeframe: str, trading_days_per_year: float = 252.0) -> float:
    """Bars per year for strings like '5m', '1h', '1d', '1w'.

    Assumes ``trading_days_per_year`` full 24h days for intraday frames (use 365 for
    24/7 markets such as crypto, ~260 for 24/5 forex). Weeks are 52 per year.
    """
    m = re.fullmatch(r"\s*(\d+)\s*([mhdw])\s*", timeframe.lower())
    if not m:
        raise ValueError(f"Unsupported timeframe '{timeframe}' (expected e.g. 5m, 1h, 1d, 1w)")
    n, unit = int(m.group(1)), m.group(2)
    if n <= 0:
        raise ValueError("Timeframe multiplier must be positive")
    if unit == "m":
        return trading_days_per_year * 1440.0 / n
    if unit == "h":
        return trading_days_per_year * 24.0 / n
    if unit == "d":
        return trading_days_per_year / n
    return 52.0 / n


def _f(x: Any) -> Optional[float]:
    """JSON-safe float (None for NaN/inf/None)."""
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def max_drawdown(equity: np.ndarray) -> Dict[str, Any]:
    """Maximum drawdown (negative fraction) and its longest duration in bars."""
    eq = np.asarray(equity, dtype=float)
    peak = np.maximum.accumulate(eq)
    dd = eq / peak - 1.0
    longest = cur = 0
    for v in dd:
        cur = cur + 1 if v < 0 else 0
        longest = max(longest, cur)
    return {"max_drawdown": float(dd.min()), "max_drawdown_duration_bars": int(longest)}


def compute_metrics(
    equity: pd.Series,
    trades: Sequence[TradeRecord],
    *,
    initial_capital: float,
    periods_per_year_: float,
    risk_free_rate: float = 0.0,
    var_levels: Sequence[float] = (0.95, 0.99),
) -> Dict[str, Any]:
    eq = equity.to_numpy(dtype=float)
    out: Dict[str, Any] = {
        "initial_capital": float(initial_capital),
        "final_equity": _f(eq[-1]),
        "total_return": _f(eq[-1] / initial_capital - 1.0),
        "bars": int(len(eq)),
        "periods_per_year": _f(periods_per_year_),
    }

    # CAGR from calendar span
    span_years = (equity.index[-1] - equity.index[0]).total_seconds() / (365.25 * 86400)
    if span_years > 0 and eq[-1] > 0:
        out["cagr"] = _f((eq[-1] / initial_capital) ** (1.0 / span_years) - 1.0)
    else:
        out["cagr"] = None

    out.update(max_drawdown(eq))

    rets = pd.Series(eq).pct_change().dropna().to_numpy()
    if len(rets) >= 2:
        rf_per = risk_free_rate / periods_per_year_
        excess = rets - rf_per
        std = rets.std(ddof=1)
        out["annualized_volatility"] = _f(std * math.sqrt(periods_per_year_))
        out["sharpe_ratio"] = _f(excess.mean() / std * math.sqrt(periods_per_year_)) if std > 0 else None
        downside = np.minimum(excess, 0.0)
        dd_dev = math.sqrt(float(np.mean(downside**2)))
        out["sortino_ratio"] = _f(excess.mean() / dd_dev * math.sqrt(periods_per_year_)) if dd_dev > 0 else None
        mdd = out["max_drawdown"]
        out["calmar_ratio"] = _f(out["cagr"] / abs(mdd)) if (out["cagr"] is not None and mdd < 0) else None
        var: Dict[str, Any] = {}
        for lvl in var_levels:
            q = float(np.quantile(rets, 1.0 - lvl))
            tail = rets[rets <= q]
            var[f"{lvl:g}"] = {
                "var": _f(max(-q, 0.0)),
                "cvar": _f(max(-float(tail.mean()), 0.0)) if len(tail) else None,
            }
        out["historical_var_per_bar"] = var
    else:
        for k in ("annualized_volatility", "sharpe_ratio", "sortino_ratio", "calmar_ratio"):
            out[k] = None
        out["historical_var_per_bar"] = {}

    # Trade statistics
    pnls = np.array([t.pnl for t in trades], dtype=float)
    out["num_trades"] = int(len(pnls))
    if len(pnls):
        wins, losses = pnls[pnls > 0], pnls[pnls < 0]
        gross_loss = -losses.sum()
        out.update(
            win_rate=_f(len(wins) / len(pnls)),
            average_win=_f(wins.mean()) if len(wins) else None,
            average_loss=_f(losses.mean()) if len(losses) else None,
            profit_factor=_f(wins.sum() / gross_loss) if gross_loss > 0 else None,
            expectancy_per_trade=_f(pnls.mean()),
            total_commission=_f(sum(t.commission for t in trades)),
            total_slippage_cost=_f(sum(t.slippage_cost for t in trades)),
        )
    else:
        out.update(
            win_rate=None, average_win=None, average_loss=None, profit_factor=None,
            expectancy_per_trade=None, total_commission=0.0, total_slippage_cost=0.0,
        )
    return out
