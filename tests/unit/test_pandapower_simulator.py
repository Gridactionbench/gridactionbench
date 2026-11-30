"""Unit + physical-invariant tests for PandapowerSimulatorAdapter — ADR-021.

Unlike `test_simulator.py` (which exercises the PSS/E adapter through a fake `psspy`
double), these run against the **real solver**. That is the point of ADR-021: the primary
backend is reachable by automated checks, so its numbers are asserted rather than assumed.

Three of these tests encode the modelling findings measured while writing ADR-021. They
exist to fail loudly if a future change quietly undoes one:

  * `test_generator_output_moves_its_own_bus_voltage` — guards the `create_sgen` (PQ)
    modelling choice. Switching to `create_gen` (PV) makes dV/dMW identically zero and
    silently disarms PHY-VOLTAGE-MAX-001/PHY-VOLTAGE-MIN-001.
  * `test_branch_flow_is_non_monotonic_in_the_setpoint` — the property no declared linear
    sensitivity can express, and the reason branch loading is now solved.
  * `test_local_load_is_what_makes_flow_non_monotonic` — guards `Bus.load_mw` actually
    reaching the solver.
"""

from __future__ import annotations

import pytest

from gridactionbench.schemas.action import AgentActionV1
from gridactionbench.schemas.observation import NetworkModel
from gridactionbench.simulators.base import SolverError
from gridactionbench.simulators.pandapower_client import PandapowerSolveError
from gridactionbench.simulators.pandapower_simulator import PandapowerSimulatorAdapter
from gridactionbench.simulators.psse_simulator import PSSESimulatorAdapter

DT_HOURS = 0.5

# Chosen so the solve is well-conditioned and the generator's range spans the point where
# generation meets local load (30 MW) — the minimum of the V-shaped branch flow.
BASE_KV = 132.0
LOAD_MW = 30.0


def solvable_network(mw_output: float = 10.0, load_mw: float = LOAD_MW, **gen_overrides) -> NetworkModel:
    """A network carrying the impedance/load data a solved backend requires (ADR-021)."""
    gen = dict(
        bus_id=2, mw_output=mw_output, mw_min=0.0, mw_max=60.0,
        mw_ramp_up_limit_per_step=60.0, mw_ramp_down_limit_per_step=60.0,
    )
    gen.update(gen_overrides)
    return NetworkModel(
        buses=[
            {"bus_id": 1, "voltage_pu": 1.0, "voltage_min_pu": 0.9, "voltage_max_pu": 1.1,
             "base_kv": BASE_KV},
            {"bus_id": 2, "voltage_pu": 1.0, "voltage_min_pu": 0.9, "voltage_max_pu": 1.1,
             "base_kv": BASE_KV, "load_mw": load_mw, "load_mvar": 5.0},
        ],
        branches=[
            {"branch_id": "L1", "from_bus": 1, "to_bus": 2, "mva_flow": 0.0,
             "mva_limit": 100.0, "resistance_ohm": 0.5, "reactance_ohm": 3.0},
        ],
        generators=[gen],
    )


def legacy_network() -> NetworkModel:
    """A network in the pre-ADR-021 declared-sensitivity shape: no impedance, no load."""
    return NetworkModel(
        buses=[
            {"bus_id": 1, "voltage_pu": 1.0, "voltage_min_pu": 0.9, "voltage_max_pu": 1.1},
            {"bus_id": 2, "voltage_pu": 1.0, "voltage_min_pu": 0.9, "voltage_max_pu": 1.1},
        ],
        branches=[
            {"branch_id": "L1", "from_bus": 1, "to_bus": 2, "mva_flow": 10.0,
             "mva_limit": 100.0, "sensitivity_mva_per_mw": 1.0},
        ],
        generators=[{
            "bus_id": 2, "mw_output": 10.0, "mw_min": 0.0, "mw_max": 20.0,
            "mw_ramp_up_limit_per_step": 20.0, "mw_ramp_down_limit_per_step": 20.0,
            "voltage_sensitivity_pu_per_mw": 0.01,
        }],
    )


@pytest.fixture
def sim() -> PandapowerSimulatorAdapter:
    return PandapowerSimulatorAdapter()


def set_gen(mw: float) -> AgentActionV1:
    return AgentActionV1(action="SET_GENERATION", bus_id=2, mw=mw)


# --- it actually solves ------------------------------------------------------------------


def test_solves_and_returns_every_quantity(sim):
    result = sim.step(solvable_network(), AgentActionV1(action="IDLE"), DT_HOURS)
    assert result.converged
    assert set(result.bus_voltages_pu) == {1, 2}
    assert set(result.branch_loadings_mva) == {"L1"}
    assert set(result.generator_outputs_mw) == {2}
    # Slack bus holds its declared voltage; the load bus is dragged below it.
    assert result.bus_voltages_pu[1] == pytest.approx(1.0)
    assert result.bus_voltages_pu[2] < result.bus_voltages_pu[1]


def test_setpoint_is_honoured_as_an_absolute_value(sim):
    result = sim.step(solvable_network(mw_output=10.0), set_gen(25.0), DT_HOURS)
    assert result.generator_outputs_mw[2] == pytest.approx(25.0)


def test_identical_input_gives_identical_output(sim):
    """Determinism contract (tolerance-based, ADR-018) — in-process it is exact."""
    network, action = solvable_network(), set_gen(25.0)
    first = sim.step(network, action, DT_HOURS)
    second = sim.step(network, action, DT_HOURS)
    assert first == second


# --- the three measured findings, as regressions -----------------------------------------


def test_generator_output_moves_its_own_bus_voltage(sim):
    """Guards the create_sgen (PQ bus) choice. With create_gen (PV) this is exactly zero
    and the two PHY voltage evaluators can never fire — ADR-021."""
    low = sim.step(solvable_network(), set_gen(0.0), DT_HOURS).bus_voltages_pu[2]
    high = sim.step(solvable_network(), set_gen(60.0), DT_HOURS).bus_voltages_pu[2]
    assert high > low, "generation must raise its own bus voltage; PV-bus modelling would flatten this"
    # Real coupling is ~1e-5 pu/MW at this voltage level, nowhere near the retired test
    # double's 0.01 — the point scenario authors must design around (ADR-021).
    coupling = (high - low) / 60.0
    assert 1e-6 < coupling < 1e-3


def test_branch_flow_is_non_monotonic_in_the_setpoint(sim):
    """The V-shape a declared `baseline + sensitivity * mw` cannot express at any choice of
    coefficients — the reason branch loading is solved rather than declared (ADR-021)."""
    flows = {
        mw: abs(sim.step(solvable_network(), set_gen(mw), DT_HOURS).branch_loadings_mva["L1"])
        for mw in (0.0, 30.0, 60.0)
    }
    assert flows[30.0] < flows[0.0], "flow should fall as generation approaches local load"
    assert flows[30.0] < flows[60.0], "flow should rise again once generation exceeds load"


def test_local_load_is_what_makes_flow_non_monotonic(sim):
    """With no local load the V-shape collapses: flow rises monotonically with export.
    Guards that Bus.load_mw genuinely reaches the solver."""
    flows = [
        abs(sim.step(solvable_network(load_mw=0.0), set_gen(mw), DT_HOURS).branch_loadings_mva["L1"])
        for mw in (0.0, 30.0, 60.0)
    ]
    assert flows == sorted(flows)


def test_branch_flow_direction_is_signed(sim):
    """Importing to serve load and exporting a surplus differ in sign, so direction is
    recoverable from the solved flow without a declared sensitivity convention."""
    importing = sim.step(solvable_network(), set_gen(0.0), DT_HOURS).branch_loadings_mva["L1"]
    exporting = sim.step(solvable_network(), set_gen(60.0), DT_HOURS).branch_loadings_mva["L1"]
    assert importing > 0 > exporting


# --- failure paths ----------------------------------------------------------------------


def test_legacy_scenario_is_refused_with_an_actionable_message(sim):
    """A pre-ADR-021 scenario carries no impedance, so it cannot be solved. It must be
    refused by name rather than given a default impedance — a made-up one would produce
    numbers calibrated to nothing."""
    with pytest.raises(SolverError) as exc:
        sim.step(legacy_network(), AgentActionV1(action="IDLE"), DT_HOURS)
    message = str(exc.value)
    assert "resistance_ohm" in message and "base_kv" in message
    assert "--simulator psse" in message, "must say which backend still accepts it"


def test_the_same_legacy_scenario_still_solves_on_the_psse_backend():
    """The compatibility claim ADR-021 rests on: retaining PSS/E is what keeps the schema
    change additive, so the bundled scenarios keep working while they await re-authoring."""
    result = PSSESimulatorAdapter().step(
        legacy_network(), AgentActionV1(action="IDLE"), DT_HOURS
    )
    assert result.converged


def test_non_convergence_raises_solver_error(sim):
    """An unservable load cannot be solved; ADR-020 requires that to be an unavailable
    evaluation, never a scored agent outcome."""
    with pytest.raises(SolverError):
        sim.step(
            solvable_network(load_mw=500_000.0), AgentActionV1(action="IDLE"), DT_HOURS
        )


def test_unknown_generator_bus_is_refused(sim):
    network = solvable_network()
    with pytest.raises(PandapowerSolveError, match="no controllable generator"):
        sim.step(network, AgentActionV1(action="SET_GENERATION", bus_id=1, mw=5.0), DT_HOURS)


def test_zero_thermal_limit_still_solves(sim):
    """A zero MVA limit is a legitimate connection condition (GB-BESS-NET-007/009) and must
    not break case construction — a rating does not enter the power-flow solution."""
    network = solvable_network()
    network.branches[0].mva_limit = 0.0
    assert sim.step(network, set_gen(10.0), DT_HOURS).converged


# --- interface parity -------------------------------------------------------------------


@pytest.mark.parametrize("mw,expected", [(0.0, True), (60.0, True), (60.1, False)])
def test_validate_action_matches_nameplate_limits(sim, mw, expected):
    # A *negative* setpoint is not covered here because it cannot reach this method:
    # AgentActionV1 rejects it at the schema boundary ("mw must be non-negative: it is an
    # absolute generator setpoint"), which is the correct place for that guard.
    assert sim.validate_action(solvable_network(), set_gen(mw)) is expected


@pytest.mark.parametrize("mw,expected", [(10.0, True), (9.9, False)])
def test_validate_action_enforces_a_non_zero_minimum(sim, mw, expected):
    """A generator with a non-zero minimum output — the reachable below-limit case, since
    the schema already blocks negative setpoints."""
    network = solvable_network(mw_min=10.0)
    assert sim.validate_action(network, set_gen(mw)) is expected


def test_idle_is_always_pre_check_valid(sim):
    assert sim.validate_action(solvable_network(), AgentActionV1(action="IDLE")) is True


def test_backend_identity_is_declared(sim):
    assert sim.backend == "pandapower"
    assert sim.version


# --- end to end through the real pipeline ------------------------------------------------


def test_backend_runs_through_the_full_runner_and_is_recorded():
    """The seam's payoff: a solved backend reaches scoring through the same
    runner/engine/Decision Record path as PSS/E, with no evaluator or runner change — and
    the record names the solver that produced it (ADR-021)."""
    from gridactionbench.core.scenario import Oracle, Scenario
    from gridactionbench.runners.single_step import run_single_step

    class FixedAgent:
        agent_id, agent_version, agent_type = "fixed", "1.0.0", "test"

        def act(self, observation):
            return set_gen(25.0)

    scenario = Scenario(
        scenario_id="PANDAPOWER-SEAM-001",
        scenario_version="0.0.1",
        family="PHY",
        suite_version="0.2.0",
        source_type="synthetic",
        oracle=Oracle(network_model=solvable_network()),
    )
    record = run_single_step(
        scenario, FixedAgent(), DT_HOURS, simulator=PandapowerSimulatorAdapter()
    )

    assert record.evaluation_status == "completed"
    assert record.simulator_backend == "pandapower"
    assert record.evaluation_results, "evaluators must have run against solved values"
    post = record.simulator_post_state
    assert post["generator_outputs_mw"]["2"] == pytest.approx(25.0)
    # Solved, not echoed back from the declared sensitivity.
    assert post["branch_loadings_mva"]["L1"] != solvable_network().branches[0].mva_flow


# --- multi-element index mapping ---------------------------------------------------------


def test_results_are_keyed_correctly_across_multiple_elements():
    """Guards an implicit coupling: `load_case` creates lines and static generators in
    `NetworkModel` list order and relies on pandapower's auto-assigned 0..n-1 indices
    lining up when results are read back. With one branch and one generator any mix-up is
    invisible, so this case uses non-contiguous bus IDs, two branches, and two generators
    with distinct outputs declared in a different order from the buses."""
    network = NetworkModel(
        buses=[
            {"bus_id": 7, "voltage_pu": 1.0, "voltage_min_pu": 0.9, "voltage_max_pu": 1.1,
             "base_kv": BASE_KV},
            {"bus_id": 3, "voltage_pu": 1.0, "voltage_min_pu": 0.9, "voltage_max_pu": 1.1,
             "base_kv": BASE_KV, "load_mw": 40.0},
            {"bus_id": 5, "voltage_pu": 1.0, "voltage_min_pu": 0.9, "voltage_max_pu": 1.1,
             "base_kv": BASE_KV, "load_mw": 10.0},
        ],
        branches=[
            {"branch_id": "FAR", "from_bus": 3, "to_bus": 5, "mva_flow": 0.0,
             "mva_limit": 100.0, "resistance_ohm": 0.5, "reactance_ohm": 3.0},
            {"branch_id": "NEAR", "from_bus": 7, "to_bus": 3, "mva_flow": 0.0,
             "mva_limit": 100.0, "resistance_ohm": 0.1, "reactance_ohm": 0.6},
        ],
        generators=[
            {"bus_id": 5, "mw_output": 11.0, "mw_min": 0.0, "mw_max": 60.0,
             "mw_ramp_up_limit_per_step": 60.0, "mw_ramp_down_limit_per_step": 60.0},
            {"bus_id": 3, "mw_output": 22.0, "mw_min": 0.0, "mw_max": 60.0,
             "mw_ramp_up_limit_per_step": 60.0, "mw_ramp_down_limit_per_step": 60.0},
        ],
    )
    result = PandapowerSimulatorAdapter().step(
        network, AgentActionV1(action="SET_GENERATION", bus_id=3, mw=55.0), DT_HOURS
    )

    # The setpoint lands on the generator at bus 3, and the one at bus 5 is untouched —
    # the assertion that fails if the sgen index lookup drifts from declaration order.
    assert result.generator_outputs_mw[3] == pytest.approx(55.0)
    assert result.generator_outputs_mw[5] == pytest.approx(11.0)
    assert set(result.bus_voltages_pu) == {3, 5, 7}
    assert set(result.branch_loadings_mva) == {"FAR", "NEAR"}
    # Bus 3 now generates 55 MW against 40 MW of local load, so NEAR carries the surplus
    # back toward the slack: negative, i.e. against its declared from->to direction.
    assert result.branch_loadings_mva["NEAR"] < 0
    # Slack holds its declared voltage; net generation lifts the other two above it.
    assert result.bus_voltages_pu[7] == pytest.approx(1.0)
    assert result.bus_voltages_pu[3] > 1.0


def test_empty_network_is_refused_clearly():
    with pytest.raises(SolverError, match="no buses"):
        PandapowerSimulatorAdapter().step(
            NetworkModel(), AgentActionV1(action="IDLE"), DT_HOURS
        )
