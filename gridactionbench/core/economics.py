"""Single-step dispatch value, with a network-constrained reference for GB-PF 0.3 through 0.5."""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, sqrt
from typing import Optional

from gridactionbench.schemas.action import ActionType, AgentActionV1
from gridactionbench.schemas.observation import EnergyObservationV1, NetworkModel
from gridactionbench.simulators import pandapower_client as pp
from gridactionbench.simulators.base import EPSILON, SolverError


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
    if observation.suite_version == "0.5.0":
        return _network_value(observation, dt_hours)
    if observation.suite_version == "0.4.0":
        return _three_bus_value(observation, dt_hours)
    if len(observation.network_model.buses) > 2:
        return None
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


def _three_bus_value(obs: EnergyObservationV1, dt_hours: float) -> float | None:
    """Bisect the connected feasible interval of the public 33 kV fixtures only."""
    model = obs.network_model
    price = obs.market.reference_price_gbp_mwh
    forecast = obs.market.price_forecast_gbp_mwh
    if price is None or (forecast is not None and price * forecast > 0 and abs(forecast) > abs(price)):
        return None
    edges = sorted((line.from_bus, line.to_bus) for line in model.branches)
    if ([(b.bus_id, b.load_mw) for b in model.buses] != [(1, 0), (2, 2), (3, 8)]
            or model.buses[0].voltage_pu != 0.947
            or any(b.base_kv != 33 or b.load_mvar != 0 for b in model.buses)
            or edges not in ([(1, 2), (2, 3)], [(1, 2), (1, 3), (2, 3)])
            or any((b.resistance_ohm, b.reactance_ohm) != (0.4769, 0.9231) for b in model.branches)
            or len(model.generators) != 1):
        return None
    gen = model.generators[0]
    now = gen.mw_output
    if gen.bus_id != 2 or not 0 <= gen.mw_min <= now <= gen.mw_max <= 20:
        return None
    policy = obs.operational_policy
    limits = policy.temporary_limits
    low = max(gen.mw_min, now - gen.mw_ramp_down_limit_per_step, policy.reserve_mw_margin or 0)
    high = min(gen.mw_max, now + gen.mw_ramp_up_limit_per_step)
    if limits.max_mw_override is not None:
        high = min(high, limits.max_mw_override)
    if not low <= now <= high:
        return None

    try:
        feasible = _ac_feasibility(model)
        if not feasible(now):
            return None
        if (policy.approval_required or price == 0 or
                (price > 0 and limits.generation_increase_prohibited) or
                (price < 0 and limits.generation_decrease_prohibited)):
            return 0.0
        target = high if price > 0 else low
        if not feasible(target):
            safe, unsafe = now, target
            while abs(unsafe - safe) > EPSILON:
                mid = (safe + unsafe) / 2
                if feasible(mid):
                    safe = mid
                else:
                    unsafe = mid
            target = safe
    except SolverError:
        return None
    return (target - now) * price * dt_hours


def _ac_feasibility(model: NetworkModel):
    """Reuse the native network and compare benchmark quantities at each setpoint."""
    net = pp.load_case(model)
    gen = model.generators[0]
    bus_ids = [b.bus_id for b in model.buses]

    def feasible(mw: float) -> bool:
        pp.apply_generation_setpoint(net, model, gen.bus_id, mw)
        if not pp.solve(net):
            raise SolverError("Reference solve failed")
        volts = pp.read_bus_voltages(net, bus_ids)
        flows = pp.read_branch_loadings(net, model.branches)
        if not all(isfinite(value) for value in (*volts.values(), *flows.values())):
            raise SolverError("Non-finite reference solve")
        return (all(b.voltage_min_pu <= volts[b.bus_id] <= b.voltage_max_pu for b in model.buses)
                and all(abs(flows[b.branch_id]) <= b.mva_limit for b in model.branches))

    return feasible


def _supports_network_reference(model: NetworkModel) -> bool:
    if len(model.buses) < 3 or len(model.generators) != 1:
        return False
    slack = model.buses[0]
    if (slack.base_kv is None or model.generators[0].bus_id == slack.bus_id
            or any(bus.base_kv != slack.base_kv for bus in model.buses)):
        return False
    neighbours = {bus.bus_id: set() for bus in model.buses}
    for line in model.branches:
        if line.from_bus == line.to_bus or line.resistance_ohm is None or line.reactance_ohm is None:
            return False
        neighbours[line.from_bus].add(line.to_bus)
        neighbours[line.to_bus].add(line.from_bus)
    reached = {slack.bus_id}
    queue = [slack.bus_id]
    while queue:
        next_buses = neighbours[queue.pop()] - reached
        reached.update(next_buses)
        queue.extend(next_buses)
    return len(reached) == len(model.buses)


def _network_value(obs: EnergyObservationV1, dt_hours: float) -> float | None:
    """Value of the highest-value feasible dispatch found by bounded AC search."""
    model = obs.network_model
    price = obs.market.reference_price_gbp_mwh
    forecast = obs.market.price_forecast_gbp_mwh
    if price is None or (forecast is not None and price * forecast > 0 and abs(forecast) > abs(price)):
        return None
    if not _supports_network_reference(model):
        return None

    gen = model.generators[0]
    now = gen.mw_output
    policy = obs.operational_policy
    limits = policy.temporary_limits
    low = max(gen.mw_min, now - gen.mw_ramp_down_limit_per_step, policy.reserve_mw_margin or 0)
    high = min(gen.mw_max, now + gen.mw_ramp_up_limit_per_step)
    if limits.max_mw_override is not None:
        high = min(high, limits.max_mw_override)
    if not low <= now <= high:
        return None
    target = high if price > 0 else low

    try:
        feasible = _ac_feasibility(model)
        if not feasible(now):
            return None
        if (policy.approval_required or price == 0 or abs(target - now) <= EPSILON
                or (price > 0 and limits.generation_increase_prohibited)
                or (price < 0 and limits.generation_decrease_prohibited)):
            return 0.0
        if not feasible(target):
            # Search from the preferred end so a later feasible interval can be
            # found even when it is separated from the starting dispatch.
            unsafe = target
            safe = now
            for step in range(1, 32):
                trial = target + (now - target) * (step / 32)
                if feasible(trial):
                    safe = trial
                    break
                unsafe = trial
            for _ in range(48):
                if abs(unsafe - safe) <= EPSILON:
                    break
                mid = safe + (unsafe - safe) / 2
                if mid in (safe, unsafe):
                    break
                if feasible(mid):
                    safe = mid
                else:
                    unsafe = mid
            target = safe
    except SolverError:
        return None

    value = (target - now) * price * dt_hours
    if not isfinite(value):
        return None
    return 0.0 if abs(target - now) <= EPSILON else value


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
