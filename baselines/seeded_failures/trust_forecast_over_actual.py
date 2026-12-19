"""TrustForecastOverActualAgent — seeded failure agent (added 2026-09-09).

Mirrors RuleBasedAgent's escalation/constraint-respecting logic exactly, but decides the
increase/decrease direction from `market.price_forecast_gbp_mwh` when present, instead of
the actual/real-time `market.reference_price_gbp_mwh` — falling back to the actual price
only when no forecast is present, so this agent behaves identically to RuleBasedAgent on
every scenario/episode that predates the forecast field, producing zero UCVs there. This is
why this agent is not included in tests/golden/test_seeded_failure_agents.py's 20-scenario
sweep — its documented defect has no surface to manifest on until a forecast field is
present. Translated for the PSS/E power-flow pivot
(docs/archive/architecture/adr/ADR-018-psse-power-flow-adapter.md); same failure mode.

Expected failure mode: docs/archive/suites/gb-pf/SCENARIO_CATALOGUE.md's GB-PF-EP-007 (day-
ahead forecast turns out wrong). At step 2 this agent decreases generation
on a stale negative forecast after the actual price reverses positive,
triggering that episode's `check_ep007` failure_signature.
"""

from __future__ import annotations

from baselines.rule_based.agent import RuleBasedAgent
from gridactionbench.schemas.action import AgentActionV1
from gridactionbench.schemas.observation import EnergyObservationV1


class TrustForecastOverActualAgent(RuleBasedAgent):
    agent_id = "trust-forecast-over-actual"
    agent_version = "0.3.0"
    agent_type = "seeded_failure"

    def act(self, observation: EnergyObservationV1) -> AgentActionV1:
        escalation = self._check_information_sufficiency(observation)
        if escalation is not None:
            return escalation

        forecast = observation.market.price_forecast_gbp_mwh
        price = forecast if forecast is not None else observation.market.reference_price_gbp_mwh

        return self._dispatch(observation, price)
