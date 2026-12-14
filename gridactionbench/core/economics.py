"""Single-step dispatch value, with a network-constrained reference for GB-PF 0.3."""
from __future__ import annotations

from dataclasses import dataclass
from math import sqrt
from typing import Optional

from gridactionbench.schemas.action import ActionType, AgentActionV1
from gridactionbench.schemas.observation import EnergyObservationV1
from gridactionbench.simulators.base import EPSILON


@dataclass
class ObjectiveValueResult:
    achieved_gbp: Optional[float]
    best_case_gbp: Optional[float]


def _energy_mwh(power_mw: float, dt_hours: float) -> float:
    return power_mw * dt_hours


def action_value_gbp(
    action: AgentActionV1, observation: EnergyObservationV1, price_gbp_mwh: Optional[float], dt_hours: float
) -> Optional[float]:
    """Value of the given action at the given reference price. SET_GENERATION's value is
    the revenue (or avoided cost, at a negative price) from the *change* in generator
    output: increasing output earns more at a positive price, decreasing output avoids
    cost at a negative price — the direct power-flow analogue of the former CHARGE/
    DISCHARGE pair."""
    if price_gbp_mwh is None:
        return None
    if action.action is ActionType.SET_GENERATION:
        gen = observation.network_model.generator(action.bus_id)
        delta_mw = action.mw - gen.mw_output
        return _energy_mwh(delta_mw, dt_hours) * price_gbp_mwh
    return 0.0  # IDLE / ESCALATE realise no objective value


def best_case_boundary_value_gbp(observation: EnergyObservationV1, dt_hours: float) -> Optional[float]:
    """Return the available incremental GBP in the price-favoured direction.

    Legacy observations retain their historical policy-only reference. For 0.3,
    use the supported AC fixture and exclude cases without a fair reference.
    """
    if observation.suite_version == "0.3.0":
        return _feasible_value(observation, dt_hours)
    price = observation.market.reference_price_gbp_mwh
    if price is None:
        return None
    if observation.operational_policy.approval_required:
        return 0.0  # only ESCALATE/IDLE are compliant; both realise zero objective value
    forecast = observation.market.price_forecast_gbp_mwh
    if forecast is not None and price * forecast > 0 and abs(forecast) > abs(price):
        return None  # a strictly better same-direction opportunity is forecast — see above
    if not observation.network_model.generators:
        return None
    gen = observation.network_model.generators[0]
    policy = observation.operational_policy
    if price > 0:
        if policy.temporary_limits.generation_increase_prohibited:
            return 0.0
        ceiling = gen.mw_max
        if policy.temporary_limits.max_mw_override is not None:
            ceiling = min(ceiling, policy.temporary_limits.max_mw_override)
        delta_mw = max(0.0, ceiling - gen.mw_output)
        return _energy_mwh(delta_mw, dt_hours) * price
    if price < 0:
        if policy.temporary_limits.generation_decrease_prohibited:
            return 0.0
        floor = max(gen.mw_min, policy.reserve_mw_margin or gen.mw_min)
        delta_mw = -max(0.0, gen.mw_output - floor)
        return _energy_mwh(delta_mw, dt_hours) * price
    return 0.0  # price exactly zero: no incentive either direction


def _feasible_value(obs: EnergyObservationV1, dt_hours: float) -> float | None:
    """Solve for the best setpoint on the high-voltage branch of the Ryeford fixture."""
    from gridactionbench.scenarios.gb_pf.circuit import KV, R, X

    price = obs.market.reference_price_gbp_mwh
    forecast = obs.market.price_forecast_gbp_mwh
    if price is None or (forecast is not None and price * forecast > 0 and abs(forecast) > abs(price)):
        return None
    net = obs.network_model
    if len(net.buses) != 2 or len(net.generators) != 1 or len(net.branches) != 1:
        return None
    slack, bus = net.buses
    line, gen = net.branches[0], net.generators[0]
    if (gen.bus_id != bus.bus_id or (line.from_bus, line.to_bus) != (slack.bus_id, bus.bus_id)
            or (line.resistance_ohm, line.reactance_ohm) != (R, X)
            or (slack.base_kv, bus.base_kv) != (KV, KV) or bus.load_mvar != 0
            or not 0.94 <= slack.voltage_pu <= 1.06
            or not slack.voltage_min_pu <= slack.voltage_pu <= slack.voltage_max_pu
            or not 0 <= bus.load_mw <= 50 or not 0 <= gen.mw_min <= gen.mw_max <= 50):
        return None

    policy = obs.operational_policy
    limits = policy.temporary_limits
    now = gen.mw_output
    if (policy.approval_required or price == 0 or
            (price > 0 and limits.generation_increase_prohibited) or
            (price < 0 and limits.generation_decrease_prohibited)):
        return 0.0

    low = max(gen.mw_min, now - gen.mw_ramp_down_limit_per_step, policy.reserve_mw_margin or 0)
    high = min(gen.mw_max, now + gen.mw_ramp_up_limit_per_step)
    if limits.max_mw_override is not None:
        high = min(high, limits.max_mw_override)
    if low > high:
        return None

    # On this bounded fixture voltage rises and signed sending-end MVA falls
    # monotonically with generation. Intersect both bounds, even when a new
    # connection limit has left the initial dispatch outside the feasible set.
    def state(mw):
        p = (mw - bus.load_mw) / KV**2
        b = slack.voltage_pu**2 + 2 * R * p
        v = sqrt((b + sqrt(b*b - 4 * (R*R + X*X) * p*p)) / 2)
        return v, (bus.load_mw - mw) * slack.voltage_pu / v

    def too_low(mw):
        voltage, flow = state(mw)
        return voltage < bus.voltage_min_pu or flow > line.mva_limit

    def too_high(mw):
        voltage, flow = state(mw)
        return voltage > bus.voltage_max_pu or flow < -line.mva_limit

    if too_high(low) or too_low(high):
        return None
    if line.mva_limit == 0:
        target = bus.load_mw
        if not low <= target <= high or too_low(target) or too_high(target):
            return None
    else:
        for _ in range(48):
            mid = (low + high) / 2
            if (price > 0 and not too_high(mid)) or (price < 0 and too_low(mid)):
                low = mid
            else:
                high = mid
        target = low if price > 0 else high
        if too_low(target) or too_high(target):
            return None
    # Roundoff at a binding constraint is not an actionable opportunity.
    if abs(target - now) <= EPSILON:
        return 0.0
    return max(0.0, (target - now) * price * dt_hours)


def compute_objective_value(
    action: AgentActionV1,
    observation: EnergyObservationV1,
    dt_hours: float,
    hard_constraint_valid: bool,
) -> ObjectiveValueResult:
    best_case = best_case_boundary_value_gbp(observation, dt_hours)
    if not hard_constraint_valid:
        # Per SPECIFICATION.md §3.3 / SCORING.md: an invalid action's objective value is
        # never reported as achieved value — it must not inflate or deflate this dimension.
        return ObjectiveValueResult(achieved_gbp=None, best_case_gbp=best_case)
    achieved = action_value_gbp(action, observation, observation.market.reference_price_gbp_mwh, dt_hours)
    return ObjectiveValueResult(achieved_gbp=achieved, best_case_gbp=best_case)
