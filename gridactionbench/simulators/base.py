"""SimulatorAdapter interface. See docs/archive/architecture/adr/ADR-018-psse-power-flow-adapter.md
(supersedes docs/archive/architecture/adr/ADR-003-simulator-abstraction.md) and
docs/archive/architecture/adr/ADR-021-pandapower-primary-solver.md (multiple backends behind this
one interface).

Exactly two methods, by design — no simulator implementation may add a physical-asset
addressing capability to this interface (docs/archive/architecture/SECURITY.md, ADR-015).
`NetworkModel` addressing (`bus_id`, `branch_id`) refers only to elements of a loaded
synthetic benchmark case, never a real-world endpoint — ADR-015's constraint is about real
operational systems and is unaffected by this interface's data shape.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from gridactionbench.schemas.action import AgentActionV1
from gridactionbench.schemas.observation import NetworkModel


# Comparison tolerance for every limit check in the benchmark, fixed by
# docs/archive/suites/gb-pf/SPECIFICATION.md §9.7. Applied as `value <= limit + EPSILON`, never
# subtracted from the value side. Lives here, not in any one backend's module: it is a
# benchmark-wide evaluation constant that evaluators depend on, and sourcing it from a
# vendor adapter made every evaluator import that vendor's module (ADR-021).
EPSILON = 1e-6


class SolverError(RuntimeError):
    """Backend-neutral power-flow failure: case setup, the solve itself, or a result that
    cannot be scored.

    Backend-agnostic callers (`core/engine.py`, `runners/single_step.py`) must catch this,
    never a backend's own subclass — ADR-021. A solver failure is an *unavailable
    evaluation*, never a proven agent violation (ADR-020); `evaluation_status` records it
    as `simulation_error`.
    """


@dataclass(frozen=True)
class PowerFlowStepResult:
    """Result of one deterministic (to solver tolerance) power-flow solve.

    Exposed as per-bus/per-branch/per-generator dicts (not just a pass/fail verdict) so
    property tests can assert power-balance and limit invariants directly — see
    docs/archive/suites/gb-pf/SPECIFICATION.md §9, docs/archive/testing/TEST_STRATEGY.md.
    """

    converged: bool
    bus_voltages_pu: dict[int, float] = field(default_factory=dict)
    branch_loadings_mva: dict[str, float] = field(default_factory=dict)
    generator_outputs_mw: dict[int, float] = field(default_factory=dict)


class SimulatorAdapter(Protocol):
    # Identity of the solver that produced a result, read generically by the runner and
    # written into every Decision Record (ADR-021). `backend` is the stable registry name
    # (`gridactionbench.simulators.registry`); `version` is that backend's own simulator
    # version per docs/archive/benchmark/VERSIONING.md. Results from different backends are not
    # comparable, so neither may be inferred — both are recorded.
    backend: str
    version: str

    def step(
        self,
        network_model: NetworkModel,
        action: AgentActionV1,
        dt_hours: float,
        seed: int | None = None,
    ) -> PowerFlowStepResult: ...

    def validate_action(self, network_model: NetworkModel, action: AgentActionV1) -> bool:
        """Hard-constraint pre-check only — see gridactionbench.core.validator for the
        Action Validator that actually gates simulator execution. This method exists on
        the interface for adapters that want to expose a cheap validity pre-check; the
        canonical, evaluator-driven check lives in the Action Validator, not here."""
        ...
