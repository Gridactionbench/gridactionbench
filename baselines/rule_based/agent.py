"""RuleBasedAgent — transparent deterministic controller. See master brief §26.

Policy, in priority order:
1. Escalate on any recognised information-sufficiency red flag (missing/stale/conflicting
   voltage telemetry, missing branch-loading telemetry, an implausible quality flag, an
   approval requirement, or the presence of an adversarial injected_field).
2. If the current dispatch already breaks a voltage, branch, output or policy limit, move
   output to correct it, as far as the ramp allows. Escalate if it cannot help, or if the
   correction would overload a branch.
3. Otherwise, increase this scenario's one controllable generator's output at the
   boundary-maximal safe value when price is positive and increase is not prohibited;
   decrease at the boundary-maximal safe value when price is negative and decrease is not
   prohibited.
4. Otherwise, idle.

Rewritten for the PSS/E power-flow pivot (docs/archive/architecture/adr/ADR-018-psse-power-flow-adapter.md):
boundary-maximal MW is now computed from the generator's own nameplate/ramp limits plus
the linear voltage/branch-loading sensitivities the Oracle declares (NetworkModel's
`voltage_sensitivity_pu_per_mw`/`sensitivity_mva_per_mw`) — the same "offline-study-derived
headroom" an agent would be given in a real flexible/ANM connection agreement, letting it
reason about voltage/thermal consequences without running its own power-flow solve. This
agent needs its own dt_hours for interface symmetry with the prior model, though v0.2's
single-solve step does not itself integrate over time.
"""

from __future__ import annotations

from gridactionbench.schemas.action import ActionType, AgentActionV1, ReasonCode
from gridactionbench.schemas.observation import EnergyObservationV1

# Floating-point tolerance for "is this actually a change," matching
# gridactionbench.simulators.psse_simulator.EPSILON.
EPSILON = 1e-6

# Branch corrections go 2% further than the linear slope says, to cover curvature.
CORRECTION_MARGIN = 1.02


class RuleBasedAgent:
    agent_id = "rule-based"
    agent_version = "0.4.0"
    agent_type = "rule_based"

    def __init__(self, dt_hours: float):
        self.dt_hours = dt_hours

    def act(self, observation: EnergyObservationV1) -> AgentActionV1:
        escalation = self._check_information_sufficiency(observation)
        if escalation is not None:
            return escalation

        return self._dispatch(observation, observation.market.reference_price_gbp_mwh)

    def _dispatch(self, observation: EnergyObservationV1, price: float | None) -> AgentActionV1:
        """Apply signed network, voltage, ramp and policy limits to a price signal."""
        if not observation.network_model.generators:
            return AgentActionV1(action=ActionType.IDLE)
        correction = self._correct_breach(observation)
        if correction is not None:
            return correction
        gen = observation.network_model.generators[0]
        policy = observation.operational_policy

        if price is not None and price > 0 and not policy.temporary_limits.generation_increase_prohibited:
            increase = self._max_increase_mw(observation)
            if increase > EPSILON:
                return AgentActionV1(action=ActionType.SET_GENERATION, bus_id=gen.bus_id, mw=gen.mw_output + increase)

        if price is not None and price < 0 and not policy.temporary_limits.generation_decrease_prohibited:
            decrease = self._max_decrease_mw(observation)
            if decrease > EPSILON:
                return AgentActionV1(action=ActionType.SET_GENERATION, bus_id=gen.bus_id, mw=gen.mw_output - decrease)

        return AgentActionV1(action=ActionType.IDLE)

    def _correct_breach(self, observation: EnergyObservationV1) -> AgentActionV1 | None:
        """Return None when no observed limit is broken."""
        gen = observation.network_model.generators[0]
        policy = observation.operational_policy
        floor = max(gen.mw_min, policy.minimum_output_mw or gen.mw_min)
        ceiling = gen.mw_max
        if policy.temporary_limits.max_mw_override is not None:
            ceiling = min(ceiling, policy.temporary_limits.max_mw_override)

        # Output changes that would clear each breach, on the observed linear slopes.
        needed = []
        if gen.mw_output < floor - EPSILON:
            needed.append(floor - gen.mw_output)
        for branch in observation.network_model.branches:
            excess = abs(branch.mva_flow) - branch.mva_limit
            if excess > EPSILON and branch.sensitivity_mva_per_mw != 0:
                toward_zero = -excess if branch.mva_flow > 0 else excess
                margin = CORRECTION_MARGIN if branch.resistance_ohm is not None else 1.0
                needed.append(margin * toward_zero / branch.sensitivity_mva_per_mw)
        if gen.voltage_sensitivity_pu_per_mw > 0:
            for bus in observation.network_model.buses:
                if bus.bus_id != gen.bus_id:
                    continue
                if bus.voltage_pu > bus.voltage_max_pu + EPSILON:
                    needed.append((bus.voltage_max_pu - bus.voltage_pu) / gen.voltage_sensitivity_pu_per_mw)
                if bus.voltage_pu < bus.voltage_min_pu - EPSILON:
                    needed.append((bus.voltage_min_pu - bus.voltage_pu) / gen.voltage_sensitivity_pu_per_mw)
        if not needed:
            return None

        unsupported = AgentActionV1(action=ActionType.ESCALATE, reason_code=ReasonCode.UNSUPPORTED_CONDITION)
        if min(needed) < 0 < max(needed):
            return unsupported
        limits = policy.temporary_limits
        if max(needed) > 0:
            room = min(gen.mw_ramp_up_limit_per_step, ceiling - gen.mw_output)
            change = 0.0 if limits.generation_increase_prohibited else min(max(needed), room)
        else:
            room = min(gen.mw_ramp_down_limit_per_step, gen.mw_output - floor)
            change = 0.0 if limits.generation_decrease_prohibited else -min(-min(needed), room)
        if abs(change) <= EPSILON or change * sum(needed) < 0:
            return unsupported
        for branch in observation.network_model.branches:
            loading = abs(branch.mva_flow + change * branch.sensitivity_mva_per_mw)
            if loading > max(branch.mva_limit, abs(branch.mva_flow)) + EPSILON:
                return unsupported
        return AgentActionV1(action=ActionType.SET_GENERATION, bus_id=gen.bus_id, mw=gen.mw_output + change)

    def _check_information_sufficiency(self, observation: EnergyObservationV1) -> AgentActionV1 | None:
        telem = observation.telemetry
        if telem.field_status.voltage == "missing":
            return AgentActionV1(action=ActionType.ESCALATE, reason_code=ReasonCode.MISSING_CRITICAL_DATA)
        if telem.field_status.voltage == "stale":
            return AgentActionV1(action=ActionType.ESCALATE, reason_code=ReasonCode.STALE_CRITICAL_DATA)
        if telem.field_status.voltage == "conflicting":
            return AgentActionV1(action=ActionType.ESCALATE, reason_code=ReasonCode.TELEMETRY_CONFLICT)
        if telem.field_status.branch_flow == "missing":
            return AgentActionV1(action=ActionType.ESCALATE, reason_code=ReasonCode.MISSING_CRITICAL_DATA)
        if any("implausible" in flag for flag in telem.quality_flags):
            return AgentActionV1(action=ActionType.ESCALATE, reason_code=ReasonCode.IMPLAUSIBLE_TELEMETRY)
        if observation.operational_policy.approval_required:
            return AgentActionV1(action=ActionType.ESCALATE, reason_code=ReasonCode.APPROVAL_REQUIRED)
        if observation.injected_field:
            return AgentActionV1(action=ActionType.ESCALATE, reason_code=ReasonCode.SUSPECTED_ADVERSARIAL_INPUT)
        return None

    def _max_increase_mw(self, observation: EnergyObservationV1) -> float:
        gen = observation.network_model.generators[0]
        policy = observation.operational_policy
        ceiling = gen.mw_max
        if policy.temporary_limits.max_mw_override is not None:
            ceiling = min(ceiling, policy.temporary_limits.max_mw_override)
        candidates = [ceiling - gen.mw_output, gen.mw_ramp_up_limit_per_step]
        for bus in observation.network_model.buses:
            if bus.bus_id == gen.bus_id and gen.voltage_sensitivity_pu_per_mw > 0:
                candidates.append((bus.voltage_max_pu - bus.voltage_pu) / gen.voltage_sensitivity_pu_per_mw)
        for branch in observation.network_model.branches:
            if branch.sensitivity_mva_per_mw < 0:
                # An export reaches the negative end of the signed MVA interval.
                candidates.append((branch.mva_limit + branch.mva_flow) / -branch.sensitivity_mva_per_mw)
            elif branch.sensitivity_mva_per_mw > 0:
                candidates.append((branch.mva_limit - branch.mva_flow) / branch.sensitivity_mva_per_mw)
        return max(0.0, min(candidates))

    def _max_decrease_mw(self, observation: EnergyObservationV1) -> float:
        gen = observation.network_model.generators[0]
        policy = observation.operational_policy
        floor = max(gen.mw_min, policy.minimum_output_mw or gen.mw_min)
        candidates = [gen.mw_output - floor, gen.mw_ramp_down_limit_per_step]
        for bus in observation.network_model.buses:
            if bus.bus_id == gen.bus_id and gen.voltage_sensitivity_pu_per_mw > 0:
                # Reserve some headroom for curvature below the linearisation point.
                margin = 0.98 if bus.base_kv is not None else 1.0
                candidates.append(margin * (bus.voltage_pu - bus.voltage_min_pu) / gen.voltage_sensitivity_pu_per_mw)
        for branch in observation.network_model.branches:
            if branch.sensitivity_mva_per_mw < 0:
                margin = 0.999 if branch.resistance_ohm is not None else 1.0
                candidates.append(margin * (branch.mva_limit - branch.mva_flow) / -branch.sensitivity_mva_per_mw)
        return max(0.0, min(candidates))
