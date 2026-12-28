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


CANDIDATE_SCALES: tuple[float, ...] = (0.25, 0.35, 0.50, 0.75, 1.00, 1.25, 1.50, 2.00)


def _max_streak_1d(mask: np.ndarray) -> int:
    best = cur = 0
    for flag in mask:
        if flag:
            cur += 1
            if cur > best:
                best = cur
        else:
            cur = 0
    return best


def _compound_losses_to_breach(avg_loss_frac: float, max_loss_frac: float) -> Optional[int]:
    """Number of consecutive average losses required to reach max_loss_frac."""
    if avg_loss_frac <= 0 or avg_loss_frac >= 1.0 or max_loss_frac <= 0 or max_loss_frac >= 1.0:
        return None
    import math

    return max(1, int(math.ceil(math.log(1.0 - max_loss_frac) / math.log(1.0 - avg_loss_frac))))


def build_risk_plan(
    days: Sequence[int],
    trade_returns: Sequence[float],
    rules: ChallengeRules,
    *,
    num_simulations: int = 1000,
    method: str = "bootstrap",
    seed: Optional[int] = None,
    direction_summary: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute a data-driven prop-firm risk management plan across position-size multipliers.

    Sweeps candidate position-size scales ``k`` against the challenge rules on re-sampled
    Monte Carlo paths, diagnoses edge quality and primary breach modes, and translates
    the optimal scale into concrete dollar and percentage execution limits.
    """
    rules.validate()
    base = np.asarray(trade_returns, dtype=float)
    if base.size < 2:
        raise PropFirmInputError("Risk plan requires at least 2 trades")

    rng = np.random.default_rng(seed)
    n = base.size
    if method == "bootstrap":
        base_samples = base[rng.integers(0, n, size=(num_simulations, n))]
    else:
        base_samples = np.stack([rng.permutation(base) for _ in range(num_simulations)])

    # Empirical losing-streak statistics
    hist_max_streak = _max_streak_1d(base < 0)
    sim_streaks = np.array([_max_streak_1d(row) for row in (base_samples < 0)], dtype=int)
    p95_streak = int(np.ceil(np.percentile(sim_streaks, 95)))

    wins = base[base > 0]
    losses = -base[base < 0]  # positive magnitudes
    win_rate = float((base > 0).mean())
    avg_win = float(wins.mean()) if wins.size else 0.0
    avg_loss = float(losses.mean()) if losses.size else 0.0
    p95_loss = float(np.percentile(losses, 95)) if losses.size else 0.0
    worst_loss = float(losses.max()) if losses.size else 0.0
    expectancy = float(base.mean())
    payoff_ratio = float(avg_win / avg_loss) if (avg_win > 0 and avg_loss > 0) else None
    breakeven_wr = float(1.0 / (1.0 + payoff_ratio)) if (payoff_ratio and payoff_ratio > 0) else None
    profit_factor = float(wins.sum() / losses.sum()) if losses.sum() > 0 else None
    has_positive_edge = bool(expectancy > 0)

    min_ret = float(base.min())
    valid_scales = [k for k in CANDIDATE_SCALES if k * min_ret > -0.98]
    if not valid_scales:
        valid_scales = [0.25]

    sweep: list[Dict[str, Any]] = []
    for k in valid_scales:
        out = evaluate_paths(days, base_samples * k, rules)
        st = out["status"]
        passed = st == PASSED
        p_pass = float(passed.mean())
        p_daily = float((st == DAILY_LOSS).mean())
        p_total = float((st == TOTAL_LOSS).mean())
        p_breach = p_daily + p_total
        p_inc = float(((st == ACTIVE) | (st == TIME_LIMIT)).mean())
        p_days = out["end_day"][passed]
        sweep.append(
            {
                "scale": float(k),
                "pass_probability": p_pass,
                "daily_breach_probability": p_daily,
                "total_breach_probability": p_total,
                "breach_probability": p_breach,
                "incomplete_probability": p_inc,
                "median_days_to_pass": float(np.median(p_days)) if p_days.size else None,
                "avg_loss_pct": float(avg_loss * k),
                "p95_loss_pct": float(p95_loss * k),
            }
        )

    baseline_point = next((pt for pt in sweep if abs(pt["scale"] - 1.0) < 1e-9), sweep[0])
    max_pass_point = max(sweep, key=lambda pt: (pt["pass_probability"], -pt["breach_probability"], -pt["scale"]))

    if has_positive_edge:
        low_breach = [
            pt for pt in sweep
            if pt["breach_probability"] <= 0.15 and pt["pass_probability"] >= 0.75 * max_pass_point["pass_probability"]
        ]
        pool = low_breach if low_breach else sweep
        rec_point = max(pool, key=lambda pt: (pt["pass_probability"] - 0.5 * pt["breach_probability"], -pt["scale"]))
    else:
        # For negative-expectancy strategies, choose survival sizing that keeps p95 streak within 70% of max total DD
        survivable = [
            pt for pt in sweep
            if (p95_streak * pt["avg_loss_pct"] <= 0.70 * rules.max_total_loss)
            and (2.0 * pt["p95_loss_pct"] <= 0.80 * rules.max_daily_loss)
        ]
        rec_point = survivable[-1] if survivable else sweep[0]

    rec_scale = float(rec_point["scale"])
    rec_avg_loss = float(avg_loss * rec_scale)
    rec_p95_loss = float(p95_loss * rec_scale)
    rec_worst_loss = float(worst_loss * rec_scale)

    # Personal daily stop leaves a buffer below firm daily limit for floating DD and slippage
    daily_stop_pct = float(
        min(
            0.60 * rules.max_daily_loss,
            max(0.40 * rules.max_daily_loss, rules.max_daily_loss - max(rec_p95_loss, rec_avg_loss)),
        )
    )
    max_losses_per_day = max(1, int(np.floor(daily_stop_pct / rec_avg_loss))) if rec_avg_loss > 0 else 2
    derisk_trigger_pct = float(0.50 * rules.max_total_loss)
    recovery_pct = float(0.25 * rules.max_total_loss)
    funded_scale = round(rec_scale * 0.5, 3)

    runway_1x = _compound_losses_to_breach(avg_loss, rules.max_total_loss)
    runway_rec = _compound_losses_to_breach(rec_avg_loss, rules.max_total_loss)

    acct = float(rules.account_size)
    actions: list[str] = []

    if not has_positive_edge:
        verdict = "negative_edge"
        headline = "Pause live challenge deployment — negative trade expectancy detected"
        if breakeven_wr is not None and payoff_ratio is not None:
            actions.append(
                f"Edge fix required first: win rate is {win_rate * 100:.1f}% vs {breakeven_wr * 100:.1f}% needed to break even at your {payoff_ratio:.2f}:1 reward-to-risk ratio (Profit Factor {profit_factor:.2f}). Scaling lot size cannot create positive expectancy."
                if profit_factor is not None
                else f"Edge fix required first: win rate is {win_rate * 100:.1f}% vs {breakeven_wr * 100:.1f}% breakeven."
            )
    elif rec_scale < 0.99:
        verdict = "scale_down"
        headline = f"Reduce position size to {rec_scale:.2f}x of tested risk to cut breach probability"
        actions.append(
            f"Scale lot size to {rec_scale:.2f}x: changes pass rate from {baseline_point['pass_probability'] * 100:.1f}% (breach {baseline_point['breach_probability'] * 100:.1f}%) at 1.00x to {rec_point['pass_probability'] * 100:.1f}% (breach {rec_point['breach_probability'] * 100:.1f}%)."
        )
    elif rec_scale > 1.01 and baseline_point["incomplete_probability"] > 0.25:
        verdict = "scale_up"
        headline = f"Modestly increase position size to {rec_scale:.2f}x to reduce incomplete runs"
        actions.append(
            f"At 1.00x, {baseline_point['incomplete_probability'] * 100:.1f}% of runs ran out of trades/time before reaching +{rules.profit_target * 100:.1f}%. Scaling to {rec_scale:.2f}x lifts pass rate to {rec_point['pass_probability'] * 100:.1f}% (breach {rec_point['breach_probability'] * 100:.1f}%)."
        )
    else:
        verdict = "optimal_near_baseline"
        headline = f"Keep risk near {rec_scale:.2f}x ({rec_avg_loss * 100:.2f}% average loss per losing trade)"
        actions.append(
            f"Current risk scale ({rec_scale:.2f}x) achieves {rec_point['pass_probability'] * 100:.1f}% pass probability with {rec_point['breach_probability'] * 100:.1f}% account breach probability."
        )

    # Directional attribution insight (e.g., Long profitable vs Short unprofitable)
    if direction_summary:
        long_s = direction_summary.get("long")
        short_s = direction_summary.get("short")
        if long_s and short_s and long_s["count"] >= 5 and short_s["count"] >= 5:
            if long_s["net_pnl"] > 0 and short_s["net_pnl"] < 0:
                actions.append(
                    f"Directional filter opportunity: Long trades netted +${long_s['net_pnl']:,.2f} ({long_s['count']} trades, PF {long_s['profit_factor']:.2f}) while Short trades lost -${abs(short_s['net_pnl']):,.2f} ({short_s['count']} trades, PF {short_s['profit_factor']:.2f}). Filtering or disabling shorts in MT5 could materially improve expectancy."
                    if (long_s.get("profit_factor") is not None and short_s.get("profit_factor") is not None)
                    else f"Directional filter opportunity: Long trades netted +${long_s['net_pnl']:,.2f} while Short trades lost -${abs(short_s['net_pnl']):,.2f}."
                )
            elif short_s["net_pnl"] > 0 and long_s["net_pnl"] < 0:
                actions.append(
                    f"Directional filter opportunity: Short trades netted +${short_s['net_pnl']:,.2f} ({short_s['count']} trades) while Long trades lost -${abs(long_s['net_pnl']):,.2f} ({long_s['count']} trades)."
                )

    if worst_loss >= rules.max_daily_loss:
        actions.append(
            f"Single-trade breach alert: at 1.00x your worst historical loss (-{worst_loss * 100:.2f}%) exceeds the firm's {rules.max_daily_loss * 100:.1f}% daily loss limit in a single trade. At {rec_scale:.2f}x that worst loss shrinks to -{rec_worst_loss * 100:.2f}% (-${acct * rec_worst_loss:,.0f})."
        )

    actions.append(
        f"Daily circuit breaker: halt trading for the UTC day at -{daily_stop_pct * 100:.2f}% (-${acct * daily_stop_pct:,.0f}) or after {max_losses_per_day} losing trade(s) in one day to protect the -{rules.max_daily_loss * 100:.1f}% (-${acct * rules.max_daily_loss:,.0f}) daily limit against floating drawdown and slippage."
    )
    actions.append(
        f"Drawdown step-down: if cumulative drawdown reaches -{derisk_trigger_pct * 100:.2f}% (-${acct * derisk_trigger_pct:,.0f}), halve position size to {rec_scale * 0.5:.2f}x until drawdown recovers above -{recovery_pct * 100:.2f}% (-${acct * recovery_pct:,.0f})."
    )
    actions.append(
        f"Funded-account transition: once you pass the +{rules.profit_target * 100:.1f}% target and enter the funded phase, cut risk per trade by 50% to {funded_scale:.2f}x (~{rec_avg_loss * 0.5 * 100:.2f}% / ${acct * rec_avg_loss * 0.5:,.0f} avg loss) to prioritise payout survival."
    )

    return {
        "verdict": verdict,
        "headline": headline,
        "has_positive_edge": has_positive_edge,
        "edge_stats": {
            "win_rate": win_rate,
            "avg_win_pct": avg_win,
            "avg_loss_pct": avg_loss,
            "p95_loss_pct": p95_loss,
            "worst_loss_pct": worst_loss,
            "payoff_ratio": payoff_ratio,
            "breakeven_win_rate": breakeven_wr,
            "profit_factor": profit_factor,
            "expectancy_pct": expectancy,
            "historical_max_losing_streak": hist_max_streak,
            "p95_losing_streak": p95_streak,
        },
        "sizing": {
            "recommended_scale": rec_scale,
            "max_pass_scale": float(max_pass_point["scale"]),
            "funded_phase_scale": funded_scale,
            "recommended_pass_probability": float(rec_point["pass_probability"]),
            "recommended_breach_probability": float(rec_point["breach_probability"]),
            "baseline_pass_probability": float(baseline_point["pass_probability"]),
            "baseline_breach_probability": float(baseline_point["breach_probability"]),
            "target_avg_loss_pct": rec_avg_loss,
            "target_avg_loss_usd": float(acct * rec_avg_loss),
            "target_p95_loss_pct": rec_p95_loss,
            "target_p95_loss_usd": float(acct * rec_p95_loss),
        },
        "guardrails": {
            "daily_stop_pct": daily_stop_pct,
            "daily_stop_usd": float(acct * daily_stop_pct),
            "max_losses_per_day": max_losses_per_day,
            "derisk_drawdown_pct": derisk_trigger_pct,
            "derisk_drawdown_usd": float(acct * derisk_trigger_pct),
            "recovery_drawdown_pct": recovery_pct,
            "recovery_drawdown_usd": float(acct * recovery_pct),
            "losses_to_breach_total_at_1x": runway_1x,
            "losses_to_breach_total_at_recommended": runway_rec,
        },
        "direction_summary": direction_summary,
        "scale_sweep": sweep,
        "action_items": actions,
    }
