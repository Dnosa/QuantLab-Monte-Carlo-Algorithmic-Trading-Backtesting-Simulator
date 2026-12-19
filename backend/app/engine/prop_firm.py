"""Prop-firm challenge evaluation (historical replay and Monte Carlo pass probability).

Model (documented assumptions - firms differ, so rules are user-defined, never presumed):

* The challenge starts on the day of the first trade. Each trade is applied when it CLOSES, as
  ``balance *= (1 + return)`` where ``return`` is the trade's return on equity from the backtest.
  Only realised P&L is modelled: intra-trade floating drawdown is NOT checked, so results are
  optimistic for strategies that hold losing positions.
* Days are UTC calendar days counted from the start day (day 0). ``time_limit_days`` = N means
  trades on day N or later are outside the window.
* Daily loss limit: ``(balance at start of day - current balance) / account_size >= max_daily_loss``.
* Total loss limit: static -> measured from the initial balance; trailing -> from the running
  high-water mark of the balance. Breach when ``loss / account_size >= max_total_loss``.
* Pass: balance >= ``account_size * (1 + profit_target)`` AND at least ``min_trading_days``
  distinct days with a closed trade (including the current day).
* If a path ends (no more trades) before passing or breaching, it is ``incomplete`` - never
  silently counted as a pass or a fail.

Monte Carlo keeps the observed *timing slots* (which day each trade closed on) fixed and
re-samples the returns (bootstrap with replacement, or shuffle) across those slots.
"""

from dataclasses import dataclass
from typing import Any, Dict, Optional, Sequence

import numpy as np

PASSED, ACTIVE, DAILY_LOSS, TOTAL_LOSS, TIME_LIMIT = 1, 0, 2, 3, 4
STATUS_NAMES = {
    PASSED: "passed",
    ACTIVE: "incomplete",
    DAILY_LOSS: "daily_loss_breach",
    TOTAL_LOSS: "total_loss_breach",
    TIME_LIMIT: "time_limit_expired",
}
MAX_SIMULATIONS = 20_000


class PropFirmInputError(ValueError):
    """Raised when challenge rules or inputs are invalid."""


@dataclass(frozen=True)
class ChallengeRules:
    account_size: float
    profit_target: float  # fractions, e.g. 0.10 for 10%
    max_daily_loss: float
    max_total_loss: float
    trailing_drawdown: bool = False
    time_limit_days: Optional[int] = None
    min_trading_days: int = 0

    def validate(self) -> None:
        if self.account_size <= 0:
            raise PropFirmInputError("account_size must be > 0")
        if not (0 < self.profit_target < 10):
            raise PropFirmInputError("profit_target must be a fraction in (0, 10)")
        if not (0 < self.max_daily_loss <= 1) or not (0 < self.max_total_loss <= 1):
            raise PropFirmInputError("loss limits must be fractions in (0, 1]")
        if self.time_limit_days is not None and self.time_limit_days < 1:
            raise PropFirmInputError("time_limit_days must be >= 1")
        if self.min_trading_days < 0:
            raise PropFirmInputError("min_trading_days must be >= 0")


def _day_offsets(days: Sequence[int]) -> np.ndarray:
    d = np.asarray(days, dtype=int)
    if d.size == 0:
        raise PropFirmInputError("At least one trade is required")
    if (np.diff(d) < 0).any():
        raise PropFirmInputError("Trade days must be non-decreasing")
    if d[0] < 0:
        raise PropFirmInputError("Trade days must be non-negative offsets")
    return d


def evaluate_paths(days: Sequence[int], returns: np.ndarray, rules: ChallengeRules) -> Dict[str, np.ndarray]:
    """Evaluate many return paths at once.

    ``returns`` has shape (n_paths, n_trades); ``days[i]`` is the day trade slot i closes on.
    Returns arrays (length n_paths): status code, end day (-1 if incomplete), final balance,
    worst daily loss and worst total loss observed (as fractions of account_size).
    """
    rules.validate()
    day = _day_offsets(days)
    r = np.atleast_2d(np.asarray(returns, dtype=float))
    if r.shape[1] != day.size:
        raise PropFirmInputError("returns must have one column per trade slot")
    if not np.isfinite(r).all() or (r <= -1.0).any():
        raise PropFirmInputError("returns must be finite and greater than -100%")

    n_paths, n = r.shape
    s = rules.account_size
    balance = np.full(n_paths, s)
    high_water = balance.copy()
    day_start = balance.copy()
    status = np.zeros(n_paths, dtype=np.int8)
    end_day = np.full(n_paths, -1, dtype=int)
    worst_daily = np.zeros(n_paths)
    worst_total = np.zeros(n_paths)
    target_balance = s * (1.0 + rules.profit_target)
    trading_days = 0
    prev_day = -1

    for i in range(n):
        d = int(day[i])
        active = status == ACTIVE
        if not active.any():
            break
        if rules.time_limit_days is not None and d >= rules.time_limit_days:
            status[active] = TIME_LIMIT
            end_day[active] = rules.time_limit_days
            break
        if d != prev_day:
            day_start = balance.copy()
            trading_days += 1
            prev_day = d

        balance = np.where(active, balance * (1.0 + r[:, i]), balance)
        high_water = np.maximum(high_water, balance)

        daily_loss = (day_start - balance) / s
        ref = high_water if rules.trailing_drawdown else s
        total_loss = (ref - balance) / s
        worst_daily = np.where(active, np.maximum(worst_daily, daily_loss), worst_daily)
        worst_total = np.where(active, np.maximum(worst_total, total_loss), worst_total)

        hit_daily = active & (daily_loss >= rules.max_daily_loss)
        status[hit_daily] = DAILY_LOSS
        end_day[hit_daily] = d
        still = status == ACTIVE
        hit_total = still & (total_loss >= rules.max_total_loss)
        status[hit_total] = TOTAL_LOSS
        end_day[hit_total] = d
        still = status == ACTIVE
        if trading_days >= rules.min_trading_days:
            hit_target = still & (balance >= target_balance)
            status[hit_target] = PASSED
            end_day[hit_target] = d

    return {
        "status": status,
        "end_day": end_day,
        "final_balance": balance,
        "worst_daily_loss": worst_daily,
        "worst_total_loss": worst_total,
    }


def replay(days: Sequence[int], trade_returns: Sequence[float], rules: ChallengeRules) -> Dict[str, Any]:
    """Evaluate the one historical sequence of trades, in order."""
    out = evaluate_paths(days, np.asarray(trade_returns, dtype=float)[None, :], rules)
    return {
        "status": STATUS_NAMES[int(out["status"][0])],
        "end_day": int(out["end_day"][0]) if out["end_day"][0] >= 0 else None,
        "final_balance": float(out["final_balance"][0]),
        "profit_pct": float(out["final_balance"][0] / rules.account_size - 1.0),
        "worst_daily_loss": float(out["worst_daily_loss"][0]),
        "worst_total_loss": float(out["worst_total_loss"][0]),
        "trades": len(trade_returns),
        "calendar_days_spanned": int(days[-1]) + 1,
    }


def monte_carlo(
    days: Sequence[int],
    trade_returns: Sequence[float],
    rules: ChallengeRules,
    *,
    num_simulations: int = 1000,
    method: str = "bootstrap",
    seed: Optional[int] = None,
) -> Dict[str, Any]:
    """Pass probability and failure breakdown over re-sampled return paths."""
    if not (1 <= num_simulations <= MAX_SIMULATIONS):
        raise PropFirmInputError(f"num_simulations must be between 1 and {MAX_SIMULATIONS}")
    if method not in ("bootstrap", "shuffle"):
        raise PropFirmInputError("method must be 'bootstrap' or 'shuffle'")
    base = np.asarray(trade_returns, dtype=float)
    if base.size < 2:
        raise PropFirmInputError("Monte Carlo needs at least 2 trades")

    rng = np.random.default_rng(seed)
    n = base.size
    if method == "bootstrap":
        samples = base[rng.integers(0, n, size=(num_simulations, n))]
    else:
        samples = np.stack([rng.permutation(base) for _ in range(num_simulations)])

    out = evaluate_paths(days, samples, rules)
    status = out["status"]
    breakdown = {name: float((status == code).mean()) for code, name in STATUS_NAMES.items()}
    passed = status == PASSED
    pass_days = out["end_day"][passed]
    fb = out["final_balance"]
    return {
        "method": method,
        "num_simulations": int(num_simulations),
        "num_trades": int(n),
        "seed": seed,
        "pass_probability": float(passed.mean()),
        "outcome_breakdown": breakdown,
        "median_days_to_pass": float(np.median(pass_days)) if pass_days.size else None,
        "final_balance_percentiles": {f"p{p}": float(np.percentile(fb, p)) for p in (5, 25, 50, 75, 95)},
        "worst_daily_loss_p95": float(np.percentile(out["worst_daily_loss"], 95)),
        "worst_total_loss_p95": float(np.percentile(out["worst_total_loss"], 95)),
    }
