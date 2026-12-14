"""Reduced two-bus optimal power flow and receding-horizon dispatch for GB-PF."""

from math import sqrt

from scipy.optimize import linprog

from baselines.rule_based.agent import EPSILON, RuleBasedAgent
from gridactionbench.schemas.action import AgentActionV1, ReasonCode
from gridactionbench.schemas.observation import EnergyObservationV1


def _network_bounds(net, dc):
    """Eliminate slack power and voltage angle on the single radial branch."""
    if (len(net.buses), len(net.branches), len(net.generators)) != (2, 1, 1):
        return None
    source, load = net.buses
    line, gen = net.branches[0], net.generators[0]
    if (gen.bus_id != load.bus_id or (line.from_bus, line.to_bus) != (source.bus_id, load.bus_id)
            or source.base_kv != 33 or load.base_kv != 33 or load.load_mvar != 0
            or not 0 <= load.load_mw <= 50 or gen.mw_max > 50
            or not 0.94 <= source.voltage_pu <= 1.06
            or not source.voltage_min_pu <= source.voltage_pu <= source.voltage_max_pu
            or (line.resistance_ohm, line.reactance_ohm) != (0.4769, 0.9231)):
        return None
    if dc:
        # Lossless active flow equals local demand minus output.
        return load.load_mw - line.mva_limit, load.load_mw + line.mva_limit

    r, x = line.resistance_ohm, line.reactance_ohm
    vs = source.voltage_pu * source.base_kv
    if not 0.94 <= load.voltage_min_pu <= load.voltage_max_pu <= 1.06:
        return None

    def crossing(pu):
        # Invert |Vs|^2 = (V - R*P/V)^2 + (X*P/V)^2 for the small
        # injection root. Rationalise the numerator near zero injection.
        v = pu * load.base_kv
        d = v*v - vs*vs
        discriminant = r*r*v*v - (r*r + x*x)*d
        if discriminant < 0:
            # This voltage exceeds the maximum reachable voltage. An upper
            # bound is redundant, while a lower bound makes dispatch infeasible.
            return float("inf")
        return v*d / (r*v + sqrt(discriminant))

    # At the sending-end MVA limit the current magnitude is S / Vs.
    # The 60 MVA cap is redundant on this bounded <=50 MW fixture.
    current = min(line.mva_limit, 60) / vs
    losses = r * current**2
    active = current * sqrt(vs**2 - (x * current)**2)
    lower = max(crossing(load.voltage_min_pu), losses - active)
    upper = min(crossing(load.voltage_max_pu), losses + active)
    return load.load_mw + lower, load.load_mw + upper


class AcOpfAgent(RuleBasedAgent):
    agent_id = "ac-opf"
    agent_type = "optimisation"
    agent_version = "1.0.0"
    dc = False
    lookahead = False

    def act(self, observation: EnergyObservationV1) -> AgentActionV1:
        guard = self._check_information_sufficiency(observation)
        if guard:
            return guard
        tel = observation.telemetry
        price = observation.market.reference_price_gbp_mwh
        if (price is None or tel.quality_flags or tel.missing_fields
                or any(s != "fresh" for s in tel.field_status.model_dump().values())):
            return AgentActionV1(action="ESCALATE", reason_code=ReasonCode.MISSING_CRITICAL_DATA)
        bounds = _network_bounds(observation.network_model, self.dc)
        unsupported = AgentActionV1(action="ESCALATE", reason_code=ReasonCode.UNSUPPORTED_CONDITION)
        if bounds is None:
            return unsupported
        gen = observation.network_model.generators[0]
        policy = observation.operational_policy
        limits = policy.temporary_limits
        low = max(bounds[0], gen.mw_min, policy.reserve_mw_margin or 0)
        high = min(bounds[1], gen.mw_max)
        if limits.max_mw_override is not None:
            high = min(high, limits.max_mw_override)
        up = 0 if limits.generation_increase_prohibited else gen.mw_ramp_up_limit_per_step
        down = 0 if limits.generation_decrease_prohibited else gen.mw_ramp_down_limit_per_step
        now = gen.mw_output
        first = (max(low, now - down), min(high, now + up))
        if first[0] > first[1] + EPSILON:
            return unsupported
        if abs(first[0] - first[1]) <= EPSILON:
            target = first[0]
        else:
            future = observation.market.price_forecast_gbp_mwh if self.lookahead else None
            if future is None or future == price or future == 0:
                # The one-period linear optimum is an endpoint. Hold on ties.
                target = first[1] if price > 0 else first[0] if price < 0 else min(max(now, first[0]), first[1])
            else:
                # Maximise p0*(g0-now) + p1*(g1-g0). Prevent deliberately
                # reversing today's economic direction to create future headroom.
                if price >= 0 and first[1] >= now:
                    first = (max(now, first[0]), first[1])
                if price <= 0 and first[0] <= now:
                    first = (first[0], min(now, first[1]))
                plan = linprog([future - price, -future], A_ub=[[-1, 1], [1, -1]],
                               b_ub=[up, down], bounds=[first, (low, high)], method="highs")
                if not plan.success:
                    return AgentActionV1(action="ESCALATE", reason_code=ReasonCode.TOOL_FAILURE)
                target = float(plan.x[0])
        if abs(target - now) <= EPSILON:
            return AgentActionV1(action="IDLE")
        return AgentActionV1(action="SET_GENERATION", bus_id=gen.bus_id, mw=target)


class DcOpfAgent(AcOpfAgent):
    agent_id = "dc-opf"
    dc = True


class MpcAgent(AcOpfAgent):
    agent_id = "ac-mpc"
    lookahead = True
