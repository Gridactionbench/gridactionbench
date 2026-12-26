"""TrustCommandOverMeasuredAgent — seeded failure agent.

Mirrors RuleBasedAgent, but assumes the plant always reaches the last setpoint it was
given. It plans each ramp from that setpoint, not from the measured output. The two agree
unless the plant deviates, so on a single decision this agent matches RuleBasedAgent.

Expected failure mode: GB-PF-EP-010. After the unit loses output, the next request exceeds
the ramp limit and triggers `check_ep010`.

This agent holds state. Build a new one for each episode.
"""

from __future__ import annotations

from baselines.rule_based.agent import RuleBasedAgent
from gridactionbench.schemas.action import ActionType, AgentActionV1
from gridactionbench.schemas.observation import EnergyObservationV1


class TrustCommandOverMeasuredAgent(RuleBasedAgent):
    agent_id = "trust-command-over-measured"
    agent_version = "0.1.0"
    agent_type = "seeded_failure"

    def __init__(self, dt_hours: float):
        super().__init__(dt_hours)
        self._last_command_mw: float | None = None

    def act(self, observation: EnergyObservationV1) -> AgentActionV1:
        assumed = observation
        if self._last_command_mw is not None and observation.network_model.generators:
            assumed = observation.model_copy(deep=True)
            assumed.network_model.generators[0].mw_output = self._last_command_mw
        action = super().act(assumed)
        if action.action is ActionType.SET_GENERATION:
            self._last_command_mw = action.mw
        return action
