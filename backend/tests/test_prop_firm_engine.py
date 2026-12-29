"""Hand-computed tests for the prop-firm challenge evaluator."""

import numpy as np
import pytest

from app.engine.prop_firm import (
    ChallengeRules,
    PropFirmInputError,
    build_risk_plan,
    evaluate_paths,
    monte_carlo,
    replay,
)


def rules(**kw):
    base = dict(account_size=10_000, profit_target=0.10, max_daily_loss=0.05, max_total_loss=0.10)
    base.update(kw)
    return ChallengeRules(**base)


def test_pass_when_target_reached():
    out = replay([0, 1], [0.06, 0.05], rules())
    assert out["status"] == "passed"
    assert out["end_day"] == 1
    assert out["final_balance"] == pytest.approx(10_000 * 1.06 * 1.05)  # 11,130


def test_daily_loss_breach_within_one_day():
    # -3% then -3%: balance 9,409 -> daily loss 5.91% >= 5%
    out = replay([0, 0], [-0.03, -0.03], rules())
    assert out["status"] == "daily_loss_breach"
    assert out["end_day"] == 0
    assert out["worst_daily_loss"] == pytest.approx(0.0591)


def test_losses_spread_over_days_do_not_breach_daily_limit():
    out = replay([0, 1], [-0.04, -0.04], rules())
    assert out["status"] == "incomplete"  # no breach, no pass, data ended
    assert out["worst_daily_loss"] < 0.05
    assert out["worst_total_loss"] == pytest.approx(1 - 0.96 * 0.96)  # 7.84%


def test_static_total_loss_breach():
    out = replay([0, 1, 2], [-0.04, -0.04, -0.04], rules(max_daily_loss=0.5))
    # 0.96^3 = 0.884736 -> 11.53% loss >= 10% on day 2
    assert out["status"] == "total_loss_breach" and out["end_day"] == 2


def test_trailing_drawdown_breaches_where_static_does_not():
    rets, days = [0.08, -0.10], [0, 1]
    # high-water 10,800; balance 9,720 -> trailing loss 10.8% (breach); static loss 2.8% (ok)
    trailing = replay(days, rets, rules(profit_target=0.5, trailing_drawdown=True, max_daily_loss=0.5))
    static = replay(days, rets, rules(profit_target=0.5, trailing_drawdown=False, max_daily_loss=0.5))
    assert trailing["status"] == "total_loss_breach"
    assert static["status"] == "incomplete"


def test_min_trading_days_delays_the_pass():
    # target hit on day 0 but 2 trading days required -> passes on day 1 if still above target
    out = replay([0, 1], [0.12, 0.001], rules(min_trading_days=2))
    assert out["status"] == "passed" and out["end_day"] == 1
    # only one trading day available -> never passes
    assert replay([0, 0], [0.12, 0.001], rules(min_trading_days=2))["status"] == "incomplete"


def test_time_limit_expiry_and_incomplete_are_distinguished():
    r = rules(time_limit_days=5)
    expired = replay([0, 2, 7], [0.01, 0.01, 0.2], r)  # third trade falls outside the window
    assert expired["status"] == "time_limit_expired"
    assert expired["final_balance"] == pytest.approx(10_000 * 1.01 * 1.01)
    short = replay([0, 2], [0.01, 0.01], rules(time_limit_days=30))
    assert short["status"] == "incomplete"


def test_breach_before_target_is_a_fail_even_if_target_would_follow():
    out = replay([0, 0, 0], [-0.06, 0.30, 0.30], rules())
    assert out["status"] == "daily_loss_breach" and out["trades"] == 3


def test_vectorised_paths_match_individual_replays():
    rng = np.random.default_rng(0)
    days = [0, 0, 1, 2, 2, 3, 5, 5, 8, 9]
    paths = rng.normal(0.002, 0.03, size=(50, len(days)))
    r = rules(trailing_drawdown=True, time_limit_days=7, min_trading_days=2)
    batch = evaluate_paths(days, paths, r)
    for k in range(50):
        single = evaluate_paths(days, paths[k : k + 1], r)
        assert batch["status"][k] == single["status"][0]
        assert batch["final_balance"][k] == pytest.approx(single["final_balance"][0])


def test_monte_carlo_reproducible_and_probabilities_sum_to_one():
    rets = [0.02, -0.01, 0.03, -0.02, 0.01, 0.015, -0.005, 0.02]
    days = [0, 0, 1, 2, 3, 3, 4, 6]
    a = monte_carlo(days, rets, rules(), num_simulations=500, seed=4)
    b = monte_carlo(days, rets, rules(), num_simulations=500, seed=4)
    assert a == b
    assert sum(a["outcome_breakdown"].values()) == pytest.approx(1.0)
    assert 0 <= a["pass_probability"] <= 1


def test_monte_carlo_extremes():
    days = [0, 1, 2, 3]
    assert monte_carlo(days, [0.05] * 4, rules(), num_simulations=50, seed=1)["pass_probability"] == 1.0
    lose = monte_carlo(days, [-0.06] * 4, rules(), num_simulations=50, seed=1)
    assert lose["pass_probability"] == 0.0
    assert lose["outcome_breakdown"]["daily_loss_breach"] + lose["outcome_breakdown"]["total_loss_breach"] == 1.0


@pytest.mark.parametrize("bad", [
    dict(account_size=0), dict(profit_target=0), dict(max_daily_loss=0), dict(max_total_loss=1.5),
    dict(time_limit_days=0), dict(min_trading_days=-1),
])
def test_rule_validation(bad):
    with pytest.raises(PropFirmInputError):
        replay([0, 1], [0.01, 0.01], rules(**bad))


def test_input_validation():
    with pytest.raises(PropFirmInputError):
        replay([1, 0], [0.01, 0.01], rules())  # decreasing days
    with pytest.raises(PropFirmInputError):
        replay([0, 1], [0.01, -1.0], rules())  # -100% return
    with pytest.raises(PropFirmInputError):
        monte_carlo([0], [0.01], rules())  # too few trades
    with pytest.raises(PropFirmInputError):
        monte_carlo([0, 1], [0.01, 0.02], rules(), method="magic")


def test_risk_plan_recommends_scaling_down_overleveraged_positive_edge():
    # Positive edge (+1% avg per trade) but huge 4% losses that breach 5% daily / 10% total at 1.0x
    rets = [0.08, -0.04, 0.07, -0.04, -0.04, 0.08, -0.04, 0.07] * 5
    days = [i // 2 for i in range(len(rets))]
    plan = build_risk_plan(days, rets, rules(), num_simulations=400, seed=7)
    assert plan["has_positive_edge"] is True
    assert plan["sizing"]["recommended_scale"] < 1.0
    assert plan["sizing"]["recommended_breach_probability"] < plan["sizing"]["baseline_breach_probability"]
    assert plan["guardrails"]["daily_stop_pct"] < 0.05


def test_risk_plan_flags_negative_edge_and_directional_drag():
    rets = [-0.03, 0.04, -0.03, -0.03, 0.04, -0.03, -0.02, -0.02] * 4
    days = list(range(len(rets)))
    dir_sum = {
        "long": {"count": 20, "win_rate": 0.40, "net_pnl": 3830.0, "profit_factor": 1.56, "avg_quantity": 0.4},
        "short": {"count": 12, "win_rate": 0.08, "net_pnl": -5619.0, "profit_factor": 0.10, "avg_quantity": 0.4},
    }
    plan = build_risk_plan(days, rets, rules(), num_simulations=300, seed=3, direction_summary=dir_sum)
    assert plan["has_positive_edge"] is False
    assert plan["verdict"] == "negative_edge"
    assert any("Directional filter opportunity" in item for item in plan["action_items"])
