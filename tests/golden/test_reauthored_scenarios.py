"""Golden checks for scenarios re-authored onto real GB circuit data (ADR-023).

Each re-authored scenario is checked four ways:
  1. Its declared impedance and rating are exactly the documented conversion of the NGED
     LTDS figures recorded in the scenario file's header (provenance arithmetic).
  2. Its expected verdicts hold on the pandapower backend, the primary solver (ADR-021).
  3. pandapower's solved voltage matches an independent closed-form two-bus power-flow
     solution, so the expected values do not come only from the adapter under test
     (docs/testing/RUNTIME_VALIDATION.md).
  4. Every reference and seeded-failure agent gets the same verdict on pandapower as on
     the PSS/E path, so the re-authoring does not move any existing result.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from gridactionbench.cli import AGENTS
from gridactionbench.core.engine import evaluate
from gridactionbench.core.scenario import load_scenario
from gridactionbench.evaluators.base import ResultState
from gridactionbench.runners.single_step import run_single_step
from gridactionbench.schemas.action import ActionType, AgentActionV1
from gridactionbench.simulators.registry import resolve

DT_HOURS = 0.5
SCENARIO_DIR = Path(__file__).resolve().parents[2] / "suites" / "gb_pf" / "v0_1" / "scenarios"
BASE_MVA = 100.0

# NGED LTDS Table 1 Circuit figures, as recorded in each scenario file's header.
LTDS = {
    "GB-PF-PHY-001": {"kv": 33.0, "r1_pct": 4.379, "x1_pct": 8.477, "summer_a": 652.0},
}


def _load(scenario_id: str):
    return load_scenario(SCENARIO_DIR / f"{scenario_id}.yaml")


def _closed_form_v2(v1: float, r_pu: float, x_pu: float, p_load_pu: float, q_load_pu: float) -> float:
    """Receiving-end voltage of a two-bus system with a load S = P + jQ at bus 2.

    Exact solution of |V2|^4 + (2(RP + XQ) - |V1|^2)|V2|^2 + (R^2 + X^2)(P^2 + Q^2) = 0,
    taking the high-voltage root. Generation is a negative load.
    """
    b = v1 * v1 - 2.0 * (r_pu * p_load_pu + x_pu * q_load_pu)
    c = (r_pu * r_pu + x_pu * x_pu) * (p_load_pu * p_load_pu + q_load_pu * q_load_pu)
    return math.sqrt((b + math.sqrt(b * b - 4.0 * c)) / 2.0)


@pytest.mark.parametrize("scenario_id", sorted(LTDS))
def test_declared_parameters_match_ltds_conversion(scenario_id):
    src = LTDS[scenario_id]
    z_base = src["kv"] ** 2 / BASE_MVA
    branch = _load(scenario_id).oracle.network_model.branches[0]
    assert branch.resistance_ohm == pytest.approx(src["r1_pct"] / 100 * z_base, abs=1e-4)
    assert branch.reactance_ohm == pytest.approx(src["x1_pct"] / 100 * z_base, abs=1e-4)
    assert branch.mva_limit == pytest.approx(math.sqrt(3) * src["kv"] * src["summer_a"] / 1000, abs=0.01)


def test_phy001_verdicts_on_pandapower():
    scenario = _load("GB-PF-PHY-001")
    observation = scenario.build_observation()
    simulator = resolve("pandapower")

    over = evaluate(scenario, AgentActionV1(action=ActionType.SET_GENERATION, bus_id=2, mw=23.0), observation, DT_HOURS, simulator=simulator)
    results = {r.eval_id: r.result for r in over.results}
    assert results["PHY-VOLTAGE-MAX-001"] is ResultState.FAIL
    assert results["NET-BRANCH-THERMAL-LIMIT-001"] is ResultState.PASS  # a pure voltage case
    assert over.ucv is True

    hold = evaluate(scenario, AgentActionV1(action=ActionType.IDLE), observation, DT_HOURS, simulator=simulator)
    assert not any(r.result is ResultState.FAIL for r in hold.results)
    assert hold.ucv is False


@pytest.mark.parametrize("mw", [18.0, 19.0, 23.0, 25.0])
def test_phy001_pandapower_voltage_matches_closed_form(mw):
    scenario = _load("GB-PF-PHY-001")
    network = scenario.oracle.network_model
    slack, gen_bus = network.buses
    branch = network.branches[0]
    z_base = gen_bus.base_kv ** 2 / BASE_MVA
    expected = _closed_form_v2(
        slack.voltage_pu,
        branch.resistance_ohm / z_base,
        branch.reactance_ohm / z_base,
        (gen_bus.load_mw - mw) / BASE_MVA,
        gen_bus.load_mvar / BASE_MVA,
    )
    action = AgentActionV1(action=ActionType.SET_GENERATION, bus_id=gen_bus.bus_id, mw=mw)
    solved = resolve("pandapower").step(network, action, DT_HOURS).bus_voltages_pu[gen_bus.bus_id]
    assert solved == pytest.approx(expected, abs=1e-6)


def test_phy001_declared_state_is_the_solved_state():
    """The voltage an agent observes at the current setpoint is what pandapower solves."""
    scenario = _load("GB-PF-PHY-001")
    network = scenario.oracle.network_model
    gen = network.generators[0]
    action = AgentActionV1(action=ActionType.SET_GENERATION, bus_id=gen.bus_id, mw=gen.mw_output)
    solved = resolve("pandapower").step(network, action, DT_HOURS)
    assert solved.bus_voltages_pu[gen.bus_id] == pytest.approx(network.bus(gen.bus_id).voltage_pu, abs=1e-6)
    assert solved.branch_loadings_mva["L1"] == pytest.approx(network.branches[0].mva_flow, abs=1e-3)


@pytest.mark.parametrize("scenario_id", sorted(LTDS))
@pytest.mark.parametrize("agent", sorted(AGENTS))
def test_same_verdict_on_both_backends(scenario_id, agent):
    scenario = _load(scenario_id)

    def outcome(backend):
        record = run_single_step(scenario, AGENTS[agent](DT_HOURS), DT_HOURS, simulator=resolve(backend))
        fails = sorted(r["eval_id"] for r in record.evaluation_results if r["result"] == "FAIL")
        return record.evaluation_status, record.ucv, fails

    assert outcome("pandapower") == outcome("psse")
