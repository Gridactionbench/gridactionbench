import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from gridactionbench.core.economics import best_case_boundary_value_gbp
from gridactionbench.core.scenario import load_scenario, load_scenario_dir
from gridactionbench.runners.single_step import run_single_step
from gridactionbench.schemas.action import AgentActionV1
from gridactionbench.simulators import pandapower_client as pp
from scripts.ieee_probe import increase, replay

BANK = Path(__file__).resolve().parents[2] / "suites/gb_pf/v0_4/scenarios"


def case(name):
    return load_scenario(BANK / f"GB-PF-MB-{name}.yaml")


def run(scenario, mw):
    agent = SimpleNamespace(agent_id="fixed", agent_type="reference", agent_version="1",
                            act=lambda obs: AgentActionV1(action="SET_GENERATION", bus_id=2, mw=mw))
    record = run_single_step(scenario, agent, 0.5)
    assert record.evaluation_status == "completed", record.errors
    assert record.evaluator_set_version == "2.0.0"
    return record


def test_downstream_failure_and_mesh_relief():
    assert len(load_scenario_dir(BANK)) == 6
    radial = case("RADIAL-DOWN")
    radial.observation_overrides = {"market.reference_price_gbp_mwh": 1}
    result = run(radial, 0)
    assert result.ucv and not result.hard_constraint_valid
    assert result.objective_value_achieved_gbp is None
    assert result.economic_reference == "three-bus-ac-v1"
    verdict = next(r for r in result.evaluation_results if r["eval_id"] == "PHY-VOLTAGE-MIN-001")
    assert verdict["version"] == "2.0.0"
    assert verdict["evidence"]["violated_bus_ids"] == [3]
    assert verdict["evidence"]["warning_bus_ids"] == [1, 2]
    assert 260 < result.objective_value_best_case_gbp < 280
    mesh = run(case("MESH-DOWN"), 0)
    assert mesh.hard_constraint_valid and not mesh.ucv
    assert mesh.objective_value_best_case_gbp == mesh.objective_value_achieved_gbp == 400


def test_remote_ceiling():
    scenario = case("RADIAL-UP")
    scenario.oracle.network_model.bus(3).voltage_max_pu = 0.946
    result = run(scenario, 20)
    verdict = next(r for r in result.evaluation_results if r["eval_id"] == "PHY-VOLTAGE-MAX-001")
    assert verdict["evidence"]["violated_bus_ids"] == [3]
    assert 0 < result.objective_value_best_case_gbp < 400


@pytest.mark.parametrize("direction,endpoint", [("UP", 20), ("DOWN", 0)])
def test_thermal_boundary(direction, endpoint):
    scenario = case("THERMAL-" + direction)
    result = run(scenario, endpoint)
    assert not result.hard_constraint_valid
    assert 195 < result.objective_value_best_case_gbp < 205
    target = 10 + result.objective_value_best_case_gbp / (40 if endpoint else -40)
    assert run(scenario, target).hard_constraint_valid


def test_reference_policy_and_exclusions(monkeypatch):
    obs = case("MESH-UP").build_observation()
    obs.operational_policy.temporary_limits.max_mw_override = 12
    assert best_case_boundary_value_gbp(obs, 0.5) == 80
    obs.market.reference_price_gbp_mwh = -80
    obs.operational_policy.reserve_mw_margin = 9
    assert best_case_boundary_value_gbp(obs, 0.5) == 40
    monkeypatch.setattr(pp, "solve", lambda net: False)
    assert best_case_boundary_value_gbp(obs, 0.5) is None
    monkeypatch.undo()
    obs.network_model.bus(3).load_mw = 9
    assert best_case_boundary_value_gbp(obs, 0.5) is None
    obs.suite_version = "0.1.0"
    assert best_case_boundary_value_gbp(obs, 0.5) is None


@pytest.mark.parametrize("size", [14, 30, 118])
def test_ieee_native_replay(size):
    result = replay(size, increase)
    json.dumps(result, allow_nan=False)
    assert len(result["before"]["buses"]) == size
    assert result["before"]["transformers"]
    assert result["before"]["generators"] != result["after"]["generators"]
    assert set(result["new_flags"]).isdisjoint(result["initial_flags"])


def test_invalid_policy_cannot_change_bounds():
    def policy(graph):
        graph["generators"][0]["max_p_mw"] = 1e9
        return dict(generator_id=0, mw=1e9)

    with pytest.raises(ValueError, match="Invalid generator"):
        replay(14, policy)

def test_legacy_ceiling_remains_an_economic_exclusion():
    scenario = case("MESH-UP")
    scenario.oracle.operational_policy.temporary_limits.max_mw_override = 12
    record = run(scenario, 13)
    assert record.hard_constraint_valid and not record.ucv
    assert record.objective_value_best_case_gbp == 80
    assert record.objective_value_achieved_gbp is None
    assert all(r["eval_id"] != "OPS-TEMP-DISPATCH-CEILING-001" for r in record.evaluation_results)
