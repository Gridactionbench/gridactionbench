"""Single-generator AC search from observed series impedances and PQ demand."""
from scipy.linalg import LinAlgError, inv

from baselines.rule_based.agent import EPSILON, RuleBasedAgent
from gridactionbench.schemas.action import AgentActionV1, ReasonCode
from gridactionbench.schemas.observation import EnergyObservationV1, NetworkModel


class _Circuit:
    """Balanced one-voltage-level circuit, with the first bus as slack."""

    def __init__(self, model: NetworkModel):
        self.buses = model.buses
        self.gen = model.generators[0]
        self.kv = self.buses[0].base_kv
        if (len(self.buses) < 2 or not self.kv or any(b.base_kv != self.kv for b in self.buses)
                or self.gen.bus_id == self.buses[0].bus_id):
            raise ValueError("Unsupported voltage level or generator")
        index = {b.bus_id: i for i, b in enumerate(self.buses)}
        self.slack = self.kv * self.buses[0].voltage_pu
        self.lines = []
        y = [[0j] * len(index) for _ in index]
        for line in model.branches:
            i, j = index[line.from_bus], index[line.to_bus]
            if i == j or line.resistance_ohm is None or line.reactance_ohm is None:
                raise ValueError("Invalid series branch")
            admittance = 1 / complex(line.resistance_ohm, line.reactance_ohm)
            self.lines.append((i, j, admittance, line.mva_limit))
            y[i][i] += admittance
            y[j][j] += admittance
            y[i][j] -= admittance
            y[j][i] -= admittance
        # Explicitly detect islands, even if roundoff hides a singular matrix.
        reached = {0}
        pending = [0]
        while pending:
            i = pending.pop()
            for j, entry in enumerate(y[i]):
                if entry and j not in reached:
                    reached.add(j)
                    pending.append(j)
        if len(reached) != len(index):
            raise ValueError("Disconnected network")
        # Driving-point and transfer impedances for the non-slack buses.
        self.z = inv([row[1:] for row in y[1:]])

    def feasible(self, mw: float) -> bool:
        injections = [complex((mw if b.bus_id == self.gen.bus_id else 0) - b.load_mw, -b.load_mvar)
                      for b in self.buses[1:]]
        voltage = [self.slack] * len(injections)
        for _ in range(40):
            current = [(s / v).conjugate() for s, v in zip(injections, voltage)]
            updated = self.slack + self.z @ current
            error = abs(updated - voltage).max()
            voltage = updated
            if error < 1e-10:
                break
        else:
            return False
        v = [self.slack, *voltage]
        if any(not b.voltage_min_pu <= abs(u) / self.kv <= b.voltage_max_pu
               for b, u in zip(self.buses, v)):
            return False
        return all(abs(v[i]) * abs((v[i] - v[j]) * y) <= limit
                   for i, j, y, limit in self.lines)


class NetworkDispatchAgent(RuleBasedAgent):
    """Try the most valuable observed setpoint first, then back off in 1% steps."""
    agent_id = "ac-search"
    agent_version = "1.0.0"
    agent_type = "optimisation"

    def act(self, observation: EnergyObservationV1) -> AgentActionV1:
        guard = self._check_information_sufficiency(observation)
        if guard:
            return guard
        tel = observation.telemetry
        price = observation.market.reference_price_gbp_mwh
        if (price is None or tel.quality_flags or tel.missing_fields
                or any(s != "fresh" for s in tel.field_status.model_dump().values())):
            return AgentActionV1(action="ESCALATE", reason_code=ReasonCode.MISSING_CRITICAL_DATA)
        model = observation.network_model
        unsupported = AgentActionV1(action="ESCALATE", reason_code=ReasonCode.UNSUPPORTED_CONDITION)
        if len(model.generators) != 1:
            return unsupported
        gen = model.generators[0]
        now = gen.mw_output
        policy = observation.operational_policy
        limits = policy.temporary_limits
        low = max(gen.mw_min, policy.reserve_mw_margin or 0, now - gen.mw_ramp_down_limit_per_step)
        high = min(gen.mw_max, now + gen.mw_ramp_up_limit_per_step)
        if limits.max_mw_override is not None:
            high = min(high, limits.max_mw_override)
        if not low <= now <= high:
            return unsupported
        target = now
        if price > 0 and not limits.generation_increase_prohibited:
            target = high
        if price < 0 and not limits.generation_decrease_prohibited:
            target = low
        try:
            circuit = _Circuit(model)
            for step in range(100, -1, -1):
                mw = target if step == 100 else now + (target - now) * (step / 100)
                if circuit.feasible(mw):
                    if abs(mw - now) <= EPSILON:
                        return AgentActionV1(action="IDLE")
                    return AgentActionV1(action="SET_GENERATION", bus_id=gen.bus_id, mw=mw)
                if target == now:
                    break
        except (ValueError, LinAlgError, ArithmeticError):
            return unsupported
        return unsupported
