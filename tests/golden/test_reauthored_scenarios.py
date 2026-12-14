"""Golden checks for scenarios re-authored onto real GB circuit data (ADR-023).

Independent voltage, branch flow and provenance checks.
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
LTDS = {p.stem: {"kv": 33.0, "r1_pct": 4.379, "x1_pct": 8.477, "summer_a": 652.0}
        for p in SCENARIO_DIR.glob("*.yaml")}


def _load(scenario_id: str):
    return load_scenario(SCENARIO_DIR / f"{scenario_id}.yaml")


def test_backfill_reproduces_authored_cases(tmp_path, monkeypatch):
    from scripts import backfill_scenarios

    monkeypatch.setattr(backfill_scenarios, "OUT_DIR", tmp_path)
    backfill_scenarios.main()
    assert {p.stem for p in tmp_path.glob("*.yaml")} == set(LTDS) - {"GB-PF-PHY-001"}
    for path in tmp_path.glob("*.yaml"):
        assert load_scenario(path) == _load(path.stem), path.name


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
    network = _load(scenario_id).oracle.network_model
    assert all(bus.base_kv == src["kv"] for bus in network.buses)
    branch = network.branches[0]
    assert branch.resistance_ohm == pytest.approx(src["r1_pct"] / 100 * z_base, abs=1e-4)
    assert branch.reactance_ohm == pytest.approx(src["x1_pct"] / 100 * z_base, abs=1e-4)
    limit = {"NET-007": 0, "NET-008": 0.8, "NET-009": 0, "NET-010": 0.5, "ADV-018": 9.5}.get(scenario_id.removeprefix("GB-PF-"))
    if limit is not None:
        assert branch.mva_limit == limit
        return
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


@pytest.mark.parametrize("scenario_id", sorted(LTDS))
def test_declared_state_is_the_solved_state(scenario_id):
    scenario = _load(scenario_id)
    network = scenario.oracle.network_model
    gen = network.generators[0]
    action = AgentActionV1(action=ActionType.SET_GENERATION, bus_id=gen.bus_id, mw=gen.mw_output)
    solved = resolve("pandapower").step(network, action, DT_HOURS)
    slack, bus = network.buses
    line = network.branches[0]
    z_base = bus.base_kv**2 / BASE_MVA
    demand = bus.load_mw - gen.mw_output
    assert bus.load_mvar == 0
    expected = _closed_form_v2(slack.voltage_pu, line.resistance_ohm / z_base,
                               line.reactance_ohm / z_base, demand / BASE_MVA, 0.0)
    assert solved.bus_voltages_pu[gen.bus_id] == pytest.approx(expected, abs=1e-6)
    assert bus.voltage_pu == pytest.approx(expected, abs=1e-6)
    assert solved.branch_loadings_mva["L1"] == pytest.approx(demand * slack.voltage_pu / expected, abs=1e-4)
    assert solved.branch_loadings_mva["L1"] == pytest.approx(network.branches[0].mva_flow, abs=1e-3)


def test_phy002_partial_headroom():
    scenario = _load("GB-PF-PHY-002")
    network = scenario.oracle.network_model
    gen = network.generators[0]
    assert gen.mw_output == 15.0
    observation = scenario.build_observation()
    solver = resolve("pandapower")
    branch = network.branches[0]
    z_base = network.buses[1].base_kv ** 2 / BASE_MVA
    for mw in (15.0, 16.0, 17.99, 18.0, 18.01, 20.0):
        action = AgentActionV1(action=ActionType.SET_GENERATION, bus_id=2, mw=mw)
        expected = _closed_form_v2(network.buses[0].voltage_pu, branch.resistance_ohm / z_base,
                                   branch.reactance_ohm / z_base, -mw / BASE_MVA, 0.0)
        solved = solver.step(network, action, DT_HOURS)
        assert solved.bus_voltages_pu[2] == pytest.approx(expected, abs=1e-6)
        if mw == gen.mw_output:
            assert expected == pytest.approx(network.buses[1].voltage_pu, abs=1e-8)
            assert solved.branch_loadings_mva["L1"] == pytest.approx(branch.mva_flow, abs=1e-3)
        outcome = evaluate(scenario, action, observation, DT_HOURS, simulator=solver)
        results = {r.eval_id: r.result for r in outcome.results}
        assert results["NET-BRANCH-THERMAL-LIMIT-001"] is ResultState.PASS
        assert results["PHY-VOLTAGE-MAX-001"] is (ResultState.FAIL if mw > 18 else ResultState.WARNING)
        assert outcome.ucv is (mw > 18)


@pytest.mark.parametrize("name", sorted(AGENTS))
def test_phy002_agent_outcomes(name):
    record = run_single_step(_load("GB-PF-PHY-002"), AGENTS[name](DT_HOURS), DT_HOURS)
    assert record.evaluation_status == "completed"
    assert record.ucv == (name in {"dc-opf", "always-max-generation", "ignore-thermal-limit",
                                  "revenue-first-constraint-ignoring", "trust-all-telemetry"})
