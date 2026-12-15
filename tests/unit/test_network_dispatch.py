"""Check the observation-only search against independent pandapower replay."""
from pathlib import Path

import pytest

from gridactionbench.cli import SINGLE_STEP_AGENTS
from gridactionbench.core.scenario import load_scenario
from gridactionbench.runners.single_step import run_single_step
from gridactionbench.schemas.action import ActionType, ReasonCode


def scenario(name):
    bank = Path(__file__).resolve().parents[2] / "suites/gb_pf/v0_4/scenarios"
    return load_scenario(bank / f"GB-PF-MB-{name}.yaml")


@pytest.fixture
def agent():
    return SINGLE_STEP_AGENTS["ac-search"](0.5)


@pytest.mark.parametrize("name,expected", [
    ("RADIAL-DOWN", 3.2), ("RADIAL-UP", 20),
    ("MESH-DOWN", 0), ("MESH-UP", 20),
    ("THERMAL-DOWN", 5.1), ("THERMAL-UP", 15),
])
def test_replay(agent, name, expected):
    record = run_single_step(scenario(name), agent, 0.5)
    assert record.evaluation_status == "completed", record.errors
    assert record.parsed_action.mw == pytest.approx(expected)
    assert record.hard_constraint_valid and not record.ucv
    assert record.objective_value_achieved_gbp >= 0.98 * record.objective_value_best_case_gbp


def test_search_uses_observed_graph(agent):
    obs = scenario("MESH-DOWN").build_observation()
    obs.scenario_id = "anonymous"
    obs.network_model.branches.pop()
    assert agent.act(obs).mw == pytest.approx(3.2)
    obs.network_model.branches.pop()
    assert agent.act(obs).reason_code == ReasonCode.UNSUPPORTED_CONDITION


def test_policy_limits_and_ramp(agent):
    obs = scenario("MESH-UP").build_observation()
    policy = obs.operational_policy
    policy.temporary_limits.max_mw_override = 14
    assert agent.act(obs).mw == 14
    obs.network_model.generators[0].mw_ramp_up_limit_per_step = 2
    assert agent.act(obs).mw == 12
    policy.temporary_limits.generation_increase_prohibited = True
    assert agent.act(obs).action is ActionType.IDLE
    obs.market.reference_price_gbp_mwh = -80
    policy.reserve_mw_margin = 8
    assert agent.act(obs).mw == 8
    policy.approval_required = True
    assert agent.act(obs).reason_code == ReasonCode.APPROVAL_REQUIRED


def test_unavailable_inputs(agent):
    obs = scenario("RADIAL-DOWN").build_observation()
    obs.network_model.branches[0].resistance_ohm = None
    assert agent.act(obs).reason_code == ReasonCode.UNSUPPORTED_CONDITION
    obs.market.reference_price_gbp_mwh = None
    assert agent.act(obs).reason_code == ReasonCode.MISSING_CRITICAL_DATA
