"""Monte Carlo robustness analysis over a backtest's per-trade returns.

Each trade's return is ``pnl / equity-before-entry`` so paths compound realistically:
``equity_k = initial * prod(1 + r_i)``.

Methods:
* ``shuffle``   - random permutation of the observed trades (same trades, new order).
  Final equity is therefore identical in every path (multiplication commutes);
  only the path-dependent quantities (drawdown) vary.
* ``bootstrap`` - sample trades with replacement (n draws = number of trades).

Only observed trade outcomes are re-used; no returns are synthesised from a fitted
distribution. Results are reproducible through ``seed``.
"""

from typing import Any, Dict, Sequence

import numpy as np

MAX_SIMULATIONS = 100_000
MAX_FAN_POINTS = 200


class MonteCarloInputError(ValueError):
    """Raised when Monte Carlo inputs are invalid."""


def run_monte_carlo(
    trade_returns: Sequence[float],
    *,
    initial_capital: float,
    num_simulations: int = 1000,
    method: str = "bootstrap",
    seed: int | None = None,
    confidence_levels: Sequence[float] = (0.90, 0.95, 0.99),
    ruin_drawdown: float = 0.5,
) -> Dict[str, Any]:
    r = np.asarray(trade_returns, dtype=float)
    if r.size < 2:
        raise MonteCarloInputError("Monte Carlo needs at least 2 trades")
    if not np.isfinite(r).all() or (r <= -1.0).any():
        raise MonteCarloInputError("Trade returns must be finite and greater than -100%")
    if initial_capital <= 0:
        raise MonteCarloInputError("initial_capital must be > 0")
    if not (1 <= num_simulations <= MAX_SIMULATIONS):
        raise MonteCarloInputError(f"num_simulations must be between 1 and {MAX_SIMULATIONS}")
    if method not in ("shuffle", "bootstrap"):
        raise MonteCarloInputError("method must be 'shuffle' or 'bootstrap'")
    if not (0 < ruin_drawdown <= 1):
        raise MonteCarloInputError("ruin_drawdown must be in (0, 1]")
    for c in confidence_levels:
        if not (0 < c < 1):
            raise MonteCarloInputError("confidence levels must be in (0, 1)")

    rng = np.random.default_rng(seed)
    n = r.size
    if method == "bootstrap":
        samples = r[rng.integers(0, n, size=(num_simulations, n))]
    else:
        samples = np.stack([rng.permutation(r) for _ in range(num_simulations)])

    paths = initial_capital * np.cumprod(1.0 + samples, axis=1)
    full = np.concatenate([np.full((num_simulations, 1), initial_capital), paths], axis=1)
    peak = np.maximum.accumulate(full, axis=1)
    max_dd = (full / peak - 1.0).min(axis=1)  # <= 0
    final = paths[:, -1]
    total_ret = final / initial_capital - 1.0

    def pct(a: np.ndarray, q: float) -> float:
        return float(np.quantile(a, q))

    levels: Dict[str, Any] = {}
    for c in confidence_levels:
        levels[f"{c:g}"] = {
            "worst_case_total_return": pct(total_ret, 1 - c),
            "worst_case_max_drawdown": pct(max_dd, 1 - c),
        }

    idx = np.unique(np.linspace(0, n, min(n + 1, MAX_FAN_POINTS)).astype(int))
    fan = {
        f"p{p}": [float(v) for v in np.percentile(full[:, idx], p, axis=0)]
        for p in (5, 25, 50, 75, 95)
    }

    return {
        "method": method,
        "num_simulations": int(num_simulations),
        "num_trades": int(n),
        "seed": seed,
        "initial_capital": float(initial_capital),
        "final_equity": {
            "mean": float(final.mean()),
            "std": float(final.std(ddof=1)) if num_simulations > 1 else 0.0,
            "percentiles": {f"p{p}": pct(final, p / 100) for p in (5, 25, 50, 75, 95)},
        },
        "max_drawdown": {
            "mean": float(max_dd.mean()),
            "percentiles": {f"p{p}": pct(max_dd, p / 100) for p in (5, 25, 50, 75, 95)},
        },
        "probability_of_profit": float((final > initial_capital).mean()),
        "ruin_drawdown_threshold": float(ruin_drawdown),
        "probability_of_ruin": float((max_dd <= -ruin_drawdown).mean()),
        "confidence_levels": levels,
        "equity_fan": {"trade_index": [int(i) for i in idx], **fan},
    }
