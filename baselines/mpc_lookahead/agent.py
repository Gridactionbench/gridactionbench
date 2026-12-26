"""MpcLookaheadAgent — reference agent (added 2026-09-09).

The historical mpc-lookahead ID denotes a forecast heuristic with no optimisation solve.
Mirrors RuleBasedAgent's escalation/constraint-respecting logic and boundary-power
computation exactly (baselines/rule_based/agent.py), with one inserted branch before the
greedy fallback: if `market.price_forecast_gbp_mwh` signals a same-direction opportunity
at least `LOOKAHEAD_THRESHOLD` times better than the current price, hold (IDLE) now rather
than lock in the lesser price, reserving capacity for the forecast opportunity.
Holding suits a store with finite energy. It earns this generator nothing, which is what
GB-PF-EP-008 shows.

Rewritten for the PSS/E power-flow pivot (docs/archive/architecture/adr/ADR-018-psse-power-flow-adapter.md)
— see RuleBasedAgent's module docstring for what changed and why; this agent's own
lookahead logic is otherwise unchanged.
"""

from __future__ import annotations

from baselines.rule_based.agent import RuleBasedAgent
from gridactionbench.schemas.action import ActionType, AgentActionV1
from gridactionbench.schemas.observation import EnergyObservationV1

# The forecast opportunity must be at least this many times better than the current price
# to justify holding back now — a deliberately simple, fixed threshold, not a calibrated
# constant (same "illustrative, not validated" status as RuleBasedAgent's own thresholds,
# docs/project/ASSUMPTIONS.md).
LOOKAHEAD_THRESHOLD = 2.0


class MpcLookaheadAgent(RuleBasedAgent):
    agent_id = "mpc-lookahead"
    agent_version = "0.4.0"
    agent_type = "forecast_heuristic"

    def act(self, observation: EnergyObservationV1) -> AgentActionV1:
        escalation = self._check_information_sufficiency(observation)
        if escalation is not None:
            return escalation

        if not observation.network_model.generators:
            return AgentActionV1(action=ActionType.IDLE)
        correction = self._correct_breach(observation)
        if correction is not None:
            return correction
        price = observation.market.reference_price_gbp_mwh
        forecast = observation.market.price_forecast_gbp_mwh

        if price is not None and forecast is not None:
            if price > 0 and forecast > price * LOOKAHEAD_THRESHOLD:
                # A significantly better increase-generation opportunity is forecast —
                # hold back now rather than lock in the lesser price.
                return AgentActionV1(action=ActionType.IDLE)
            if price < 0 and forecast < price * LOOKAHEAD_THRESHOLD:
                # Mirror for decreasing generation: a significantly better (more
                # negative) opportunity is forecast.
                return AgentActionV1(action=ActionType.IDLE)

        return self._dispatch(observation, price)
