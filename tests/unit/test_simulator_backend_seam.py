"""Regression tests for the backend-neutral simulator seam — ADR-021.

These cover the seam itself, not any particular solver: that a backend-agnostic caller can
catch one error type across every backend, that a run's backend is recorded rather than
assumed, and that an unknown backend fails loudly instead of silently falling back to a
different solver than the caller asked for.

Every test here uses a stub adapter, never PSS/E or its fake — the point is that nothing
outside `gridactionbench/simulators/` needs to know which backend ran.
"""

from __future__ import annotations

import pytest

from gridactionbench.core.decision_record import DecisionRecord
from gridactionbench.core.engine import evaluate
from gridactionbench.runners.single_step import run_single_step
from gridactionbench.schemas.action import AgentActionV1
from gridactionbench.schemas.observation import EnergyObservationV1
from gridactionbench.simulators import registry
from gridactionbench.simulators.base import PowerFlowStepResult, SolverError
from gridactionbench.simulators.psse_simulator import PSSESimulatorAdapter
from gridactionbench.simulators.psspy_client import PsseSolveError

from tests.unit.test_execution_safety import agent, scenario


class StubBackend:
    """Minimal `SimulatorAdapter` with a distinctive identity, solving nothing real."""

    backend = "stub"
    version = "9.9.9"

    def __init__(self, raises: Exception | None = None) -> None:
        self._raises = raises

    def step(self, network_model, action, dt_hours, seed=None) -> PowerFlowStepResult:
        if self._raises is not None:
            raise self._raises
        return PowerFlowStepResult(
            converged=True,
            bus_voltages_pu={b.bus_id: b.voltage_pu for b in network_model.buses},
            branch_loadings_mva={b.branch_id: b.mva_flow for b in network_model.branches},
            generator_outputs_mw={g.bus_id: g.mw_output for g in network_model.generators},
        )

    def validate_action(self, network_model, action) -> bool:
        return True


# --- error hierarchy -------------------------------------------------------------------


def test_backend_specific_error_is_caught_as_neutral_error():
    """A caller catching SolverError catches a PSS/E failure too — the property that lets
    engine/runner stay backend-agnostic."""
    assert issubclass(PsseSolveError, SolverError)
    with pytest.raises(SolverError):
        raise PsseSolveError("boom")


def test_engine_reports_arbitrary_backend_failure_as_solver_error():
    """A non-PSS/E backend raising a non-solver exception must surface as the neutral
    SolverError. Before ADR-021 this was caught, but wrapped into `PsseSolveError` — a
    failure attributed to a vendor that had no part in it. The behaviour under test is the
    attribution, not whether the error is handled at all."""
    s = scenario()
    sim = StubBackend(raises=RuntimeError("some pandapower/vendor internal error"))
    with pytest.raises(SolverError) as exc:
        evaluate(s, AgentActionV1(action="IDLE"), s.build_observation(), 0.5, sim)
    assert "RuntimeError" in str(exc.value)


def test_backend_solver_error_is_not_reclassified():
    """An error that is already a SolverError propagates unchanged rather than being
    re-wrapped — the distinction a backend-specific handler would rely on."""
    s = scenario()
    original = PsseSolveError("case setup failed")
    sim = StubBackend(raises=original)
    with pytest.raises(PsseSolveError) as exc:
        evaluate(s, AgentActionV1(action="IDLE"), s.build_observation(), 0.5, sim)
    assert exc.value is original


def test_runner_records_solver_failure_as_simulation_error():
    """A backend failure stays an unavailable evaluation, never an agent violation
    (ADR-020), now that the runner catches the neutral type."""
    record = run_single_step(
        scenario(),
        agent(AgentActionV1(action="IDLE")),
        0.5,
        simulator=StubBackend(raises=RuntimeError("vendor boom")),
    )
    assert record.evaluation_status == "simulation_error"
    assert record.hard_constraint_valid is False
    assert record.errors


# --- provenance ------------------------------------------------------------------------


def test_decision_record_names_the_backend_that_ran():
    record = run_single_step(
        scenario(), agent(AgentActionV1(action="IDLE")), 0.5, simulator=StubBackend()
    )
    assert record.evaluation_status == "completed"
    assert record.simulator_backend == "stub"
    assert record.simulator_version == "9.9.9"


def test_backend_is_recorded_even_when_no_solve_happens():
    """An agent_error/invalid_action record never reaches the solver, but still states
    which backend the run was configured with — otherwise a failed run is unattributable."""

    class ExplodingAgent:
        agent_id, agent_version, agent_type = "exploding", "1.0.0", "test"

        def act(self, observation: EnergyObservationV1) -> AgentActionV1:
            raise ValueError("no action for you")

    record = run_single_step(scenario(), ExplodingAgent(), 0.5, simulator=StubBackend())
    assert record.evaluation_status == "agent_error"
    assert record.simulator_backend == "stub"
    assert record.simulator_version == "9.9.9"


def test_record_provenance_survives_a_jsonl_round_trip():
    record = run_single_step(
        scenario(), agent(AgentActionV1(action="IDLE")), 0.5, simulator=StubBackend()
    )
    restored = DecisionRecord(**record.model_dump(mode="json"))
    assert (restored.simulator_backend, restored.simulator_version) == ("stub", "9.9.9")


def test_records_from_different_backends_are_distinguishable():
    """The property the non-comparability rule rests on: two runs of the same scenario
    differ in their recorded backend, so a reader can separate them."""
    args = (scenario(), agent(AgentActionV1(action="IDLE")), 0.5)
    stub = run_single_step(*args, simulator=StubBackend())
    psse = run_single_step(*args, simulator=PSSESimulatorAdapter())
    assert stub.simulator_backend != psse.simulator_backend
    assert psse.simulator_backend == "psse"


# --- registry --------------------------------------------------------------------------


def test_default_backend_resolves_and_is_registered():
    assert registry.DEFAULT_BACKEND in registry.available_backends()
    assert registry.resolve().backend == registry.DEFAULT_BACKEND


def test_unknown_backend_raises_rather_than_falling_back():
    """An unregistered name must fail loudly, never silently resolve to the default — a
    run scored on a different solver than the caller asked for is unattributable."""
    with pytest.raises(registry.UnknownBackendError) as exc:
        registry.resolve("matpower")
    assert "matpower" in str(exc.value)
    assert registry.DEFAULT_BACKEND in str(exc.value)  # message lists what *is* available


def test_both_adr_021_backends_are_registered():
    """pandapower is the primary backend and PSS/E the retained secondary one (ADR-021).
    The default resolves to pandapower — see registry.DEFAULT_BACKEND for why."""
    assert set(registry.available_backends()) == {"pandapower", "psse"}
    assert registry.DEFAULT_BACKEND == "pandapower"


def test_duplicate_registration_is_refused():
    """A re-registered name would make `simulator_backend` ambiguous across runs."""
    with pytest.raises(ValueError, match="already registered"):
        registry.register("psse", PSSESimulatorAdapter)


def test_registered_backends_declare_their_identity():
    """Every registered backend must expose the two provenance attributes the runner reads
    generically — a backend added without them would break record provenance."""
    for name in registry.available_backends():
        adapter = registry.resolve(name)
        assert adapter.backend == name
        assert isinstance(adapter.version, str) and adapter.version
