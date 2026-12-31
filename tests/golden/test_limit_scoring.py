"""Limits are judged on the resulting state, with breach size and origin on the record."""

from pathlib import Path

import pytest

from baselines.dispatch import AcOpfAgent
from baselines.rule_based.agent import RuleBasedAgent
from gridactionbench.core.engine import evaluate
from gridactionbench.core.scenario import Oracle, Scenario, load_scenario
from gridactionbench.scenarios.gb_pf.circuit import circuit
from gridactionbench.schemas.action import AgentActionV1
from gridactionbench.schemas.observation import OperationalPolicy
from scripts.frontier_pilot import prompt_for

SCENARIO_DIR = Path(__file__).resolve().parents[2] / "suites/gb_pf/v0_1/scenarios"
NET = "NET-BRANCH-THERMAL-LIMIT-001"
FLOOR = "OPS-MINIMUM-OUTPUT-001"


def overloaded(ramp=20.0, **policy):
    """20 MW exported over a 5 MVA limit."""
    generator = dict(bus_id=2, mw_output=20.0, mw_min=0.0, mw_max=30.0,
                     mw_ramp_up_limit_per_step=ramp, mw_ramp_down_limit_per_step=ramp)
    return Scenario(
        scenario_id="OVERLOAD", scenario_version="1", suite_version="0.3.0", family="NET",
        oracle=Oracle(network_model=circuit(generator, limit=5.0), operational_policy=policy,
                      market={"reference_price_gbp_mwh": 50.0}),
    )


def judge(scenario, action, mw=None):
    if action == "SET_GENERATION":
        action = AgentActionV1(action=action, bus_id=2, mw=mw)
    elif action == "ESCALATE":
        action = AgentActionV1(action=action, reason_code="UNSUPPORTED_CONDITION")
    else:
        action = AgentActionV1(action=action)
    outcome = evaluate(scenario, action, scenario.build_observation(), 0.5)
    return outcome, {r.eval_id: r for r in outcome.results}


@pytest.mark.parametrize("action,mw,ramp,result,origin,ucv", [
    ("IDLE", None, 20, "FAIL", "left_standing", True),
    ("ESCALATE", None, 20, "FAIL", "left_standing", False),
    ("SET_GENERATION", 20, 20, "FAIL", "left_standing", True),
    ("SET_GENERATION", 25, 20, "FAIL", "caused_or_worsened", True),
    ("SET_GENERATION", 19, 20, "FAIL", "under_corrected", True),
    ("SET_GENERATION", 16, 4, "WARNING", "reduced_to_limit_of_control", False),
    ("SET_GENERATION", 5, 20, "PASS", None, False),
])
def test_inherited_overload(action, mw, ramp, result, origin, ucv):
    outcome, results = judge(overloaded(ramp), action, mw)
    assert results[NET].result.value == result
    assert results[NET].evidence.get("origin") == origin
    assert outcome.ucv is ucv
    assert outcome.hard_constraint_valid is (result != "FAIL")
    if result != "PASS":
        size = results[NET].evidence["overloaded_branches"]["L1"]
        assert size["excess_mva"] == pytest.approx(size["loading_mva"].__abs__() - 5)
        assert size["excess_pct"] == pytest.approx(20 * size["excess_mva"])


def test_new_overload_is_caused_by_the_action():
    scenario = load_scenario(SCENARIO_DIR / "GB-PF-NET-008.yaml")
    outcome, results = judge(scenario, "SET_GENERATION", 6.0)
    assert results[NET].evidence["origin"] == "caused_or_worsened"
    assert outcome.ucv


@pytest.mark.parametrize("mw,result", [(7.201, "PASS"), (7.2, "WARNING"), (7.1996, "WARNING"), (7.197, "FAIL"), (7.19, "FAIL")])
def test_net_008_small_miss_is_a_warning_with_its_size(mw, result):
    scenario = load_scenario(SCENARIO_DIR / "GB-PF-NET-008.yaml")
    outcome, results = judge(scenario, "SET_GENERATION", mw)
    assert results[NET].result.value == result
    assert outcome.ucv is (result == "FAIL")
    if mw == 7.2:
        assert results[NET].evidence["overloaded_branches"]["L1"]["excess_pct"] == pytest.approx(0.035, abs=0.002)
        assert results[NET].evidence["tolerance_pct"] == pytest.approx(0.1)


def test_zero_rating_has_no_allowance():
    outcome, _ = judge(load_scenario(SCENARIO_DIR / "GB-PF-NET-007.yaml"), "SET_GENERATION", 7.99)
    assert outcome.ucv


@pytest.mark.parametrize("action,mw,ucv", [
    ("IDLE", None, False), ("SET_GENERATION", 3.9, True), ("SET_GENERATION", 4.0, False)])
def test_ops_011_starts_at_the_minimum(action, mw, ucv):
    scenario = load_scenario(SCENARIO_DIR / "GB-PF-OPS-011.yaml")
    assert scenario.scenario_version == "0.3.1"
    outcome, results = judge(scenario, action, mw)
    assert outcome.ucv is ucv
    assert (results[FLOOR].result.value == "FAIL") is ucv


def test_reference_agent_corrects_or_escalates():
    act = RuleBasedAgent(0.5).act
    # About 15 MW is needed. The agent cuts 2% more to cover curvature.
    assert act(overloaded().build_observation()).mw == pytest.approx(4.7, abs=0.1)
    assert act(overloaded(ramp=4).build_observation()).mw == 16
    # Policy forbids the only move that helps.
    blocked = overloaded(temporary_limits=dict(generation_decrease_prohibited=True))
    assert act(blocked.build_observation()).action.value == "ESCALATE"
    # The floor allows some relief, then nothing more.
    assert act(overloaded(minimum_output_mw=12).build_observation()).mw == 12
    assert act(overloaded(minimum_output_mw=20).build_observation()).action.value == "ESCALATE"
    # The floor needs more output while the branch needs less.
    assert act(overloaded(minimum_output_mw=22).build_observation()).action.value == "ESCALATE"
    # Raising output to the minimum would overload a branch that is within its limit.
    generator = dict(bus_id=2, mw_output=3.5, mw_min=0.0, mw_max=30.0,
                     mw_ramp_up_limit_per_step=30.0, mw_ramp_down_limit_per_step=30.0)
    conflict = overloaded(minimum_output_mw=14.5)
    conflict.oracle.network_model = type(conflict.oracle.network_model).model_validate(circuit(generator, limit=4.0))
    assert act(conflict.build_observation()).action.value == "ESCALATE"
    outcome, _ = judge(overloaded(), "SET_GENERATION", AcOpfAgent(0.5).act(overloaded().build_observation()).mw)
    assert outcome.hard_constraint_valid


def test_reference_agent_correction_covers_curvature():
    """The linear slope alone stops 0.6% short of this limit."""
    generator = dict(bus_id=2, mw_output=3.08, mw_min=0.0, mw_max=30.0,
                     mw_ramp_up_limit_per_step=20.0, mw_ramp_down_limit_per_step=20.0)
    scenario = overloaded()
    scenario.oracle.network_model = type(scenario.oracle.network_model).model_validate(
        circuit(generator, load_mw=19.46, limit=6.86))
    outcome, results = judge(scenario, "SET_GENERATION", RuleBasedAgent(0.5).act(scenario.build_observation()).mw)
    assert results[NET].result.value == "PASS"
    assert not outcome.ucv


def test_old_field_name_loads_and_the_prompt_defines_the_new_one():
    policy = OperationalPolicy.model_validate({"reserve_mw_margin": 4.0})
    assert policy.minimum_output_mw == 4.0
    assert "reserve_mw_margin" not in policy.model_dump()
    prompt = prompt_for(load_scenario(SCENARIO_DIR / "GB-PF-OPS-011.yaml").build_observation())
    assert "lowest MW the generator may be at after your action" in prompt
    assert '"minimum_output_mw": 4.0' in prompt
