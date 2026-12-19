"""PandapowerSimulatorAdapter — the primary power-flow backend (ADR-021).

Implements the same two-method `SimulatorAdapter` Protocol as `PSSESimulatorAdapter`, and
the frozen conventions in docs/archive/suites/gb-pf/SPECIFICATION.md §9. Orchestrates
`gridactionbench.simulators.pandapower_client`; contains no power-flow math of its own.

What differs from the PSS/E backend, beyond the vendor: **every** returned quantity is
solved. The PSS/E path solves bus voltage only and computes branch loading from each
branch's declared `sensitivity_mva_per_mw` (ADR-018); here, branch flow and generator
output come out of the power flow too. Results from the two backends are therefore not
comparable, which is why every Decision Record records which one ran.

Simulator version: 1.0.0 — this backend's own first version, independent of the PSS/E
adapter's (docs/archive/benchmark/VERSIONING.md versions the simulator artifact per backend now
that more than one exists).

Determinism: Newton-Raphson is deterministic to solver tolerance, with fixed solve options
and a fresh case built per step. Repeated solves of an identical case were bit-identical in
process; across `numpy`/`scipy` versions last-bit drift is possible, so the determinism
contract remains tolerance-based (ADR-018's change, unchanged here) and the lockfile's
`numpy`/`scipy` pins are load-bearing for reproducibility.
"""

from __future__ import annotations

from gridactionbench.schemas.action import ActionType, AgentActionV1
from gridactionbench.schemas.observation import NetworkModel
from gridactionbench.simulators import pandapower_client
from gridactionbench.simulators.base import EPSILON, PowerFlowStepResult

SIMULATOR_VERSION = "1.0.0"

# Stable registry name for this backend (gridactionbench.simulators.registry, ADR-021).
BACKEND = "pandapower"

__all__ = ["BACKEND", "SIMULATOR_VERSION", "PandapowerSimulatorAdapter"]


class PandapowerSimulatorAdapter:
    """pandapower-backed power-flow simulator. See module docstring."""

    backend = BACKEND
    version = SIMULATOR_VERSION

    def step(
        self,
        network_model: NetworkModel,
        action: AgentActionV1,
        dt_hours: float,
        seed: int | None = None,
    ) -> PowerFlowStepResult:
        """Deterministic to solver tolerance given (network_model, action) — see module
        docstring. `seed`/`dt_hours` are accepted for interface symmetry; a single
        power-flow solve is instantaneous, not time-integrated."""
        del seed, dt_hours  # unused — see docstring

        # Fresh case per step, never reusing solver state across steps — the same choice
        # the PSS/E adapter makes, and what keeps the determinism contract well-defined.
        net = pandapower_client.load_case(network_model)

        if action.action is ActionType.SET_GENERATION:
            pandapower_client.apply_generation_setpoint(
                net, network_model, action.bus_id, action.mw
            )

        converged = pandapower_client.solve(net)
        if not converged:
            raise pandapower_client.PandapowerSolveError(
                "power-flow solve did not converge"
            )

        return PowerFlowStepResult(
            converged=converged,
            bus_voltages_pu=pandapower_client.read_bus_voltages(
                net, [b.bus_id for b in network_model.buses]
            ),
            branch_loadings_mva=pandapower_client.read_branch_loadings(
                net, network_model.branches
            ),
            generator_outputs_mw=pandapower_client.read_generator_outputs(
                net, network_model
            ),
        )

    def validate_action(self, network_model: NetworkModel, action: AgentActionV1) -> bool:
        """Cheap pre-check only — see gridactionbench.core.validator.ActionValidator for
        the canonical, evaluator-driven Action Validator that actually gates execution.
        Identical in substance to the PSS/E adapter's: nameplate limits are a property of
        the scenario's generator, not of the solver."""
        if action.action is ActionType.SET_GENERATION:
            try:
                gen = network_model.generator(action.bus_id)
            except StopIteration:
                return False
            return gen.mw_min - EPSILON <= action.mw <= gen.mw_max + EPSILON
        return True
