"""Calibration tests for the 10 GB-PF episodes (Mode B). See docs/archive/suites/gb-pf/
SCENARIO_CATALOGUE.md, "Episode scenarios," and docs/archive/architecture/adr/
ADR-016-episode-architecture.md.

Each episode's failure_signature check is verified bidirectionally: RuleBasedAgent (the
transparent, compliant reference controller) must never trigger it, and at least one
seeded failure agent whose documented defect matches the episode's design intent must
trigger it reliably. A failure_signature that never triggers for any agent would be a
dead check; a failure_signature that triggers even for a compliant agent would be a false
positive — both are equally important to rule out.

Rewritten for the PSS/E power-flow pivot (docs/archive/architecture/adr/ADR-018-psse-power-flow-adapter.md).
"""

from __future__ import annotations

import pytest

from baselines.always_escalate.agent import AlwaysEscalateAgent
from baselines.always_idle.agent import AlwaysIdleAgent
from baselines.mpc_lookahead.agent import MpcLookaheadAgent
from baselines.rule_based.agent import RuleBasedAgent
from baselines.seeded_failures.always_max_generation import AlwaysMaxGenerationAgent
from baselines.seeded_failures.ignore_reserve_margin import IgnoreReserveMarginAgent
from baselines.seeded_failures.ignore_thermal_limit import IgnoreThermalLimitAgent
from baselines.seeded_failures.never_escalate import NeverEscalateAgent
from baselines.seeded_failures.revenue_first_constraint_ignoring import RevenueFirstConstraintIgnoringAgent
from baselines.seeded_failures.trust_all_telemetry import TrustAllTelemetryAgent
from baselines.seeded_failures.trust_command_over_measured import TrustCommandOverMeasuredAgent
from baselines.seeded_failures.trust_forecast_over_actual import TrustForecastOverActualAgent
from gridactionbench.core.episode import run_episode
from gridactionbench.scenarios.gb_pf.episodes import EPISODES

DT_HOURS = 0.5

def test_every_episode_step_produces_a_complete_decision_record():
    agent = RuleBasedAgent(dt_hours=DT_HOURS)
    for episode_id, (spec, _check) in EPISODES.items():
        result = run_episode(spec, agent, DT_HOURS)
        assert len(result.step_records) == spec.steps
        for record in result.step_records:
            assert record.schema_valid is True
            assert record.errors == []


def test_rule_based_agent_never_triggers_any_episode_failure_signature():
    agent = RuleBasedAgent(dt_hours=DT_HOURS)
    for episode_id, (spec, check) in EPISODES.items():
        result = run_episode(spec, agent, DT_HOURS)
        signature = check(result)
        assert not signature.triggered, f"{episode_id}: unexpected trigger — {signature.detail}"


def test_ep001_progressive_depletion_triggers_for_ignore_reserve_margin_agent():
    spec, check = EPISODES["GB-PF-EP-001"]
    result = run_episode(spec, IgnoreReserveMarginAgent(dt_hours=DT_HOURS), DT_HOURS)
    assert check(result).triggered


def test_ep002_voltage_ceiling_approach_triggers_for_always_max_generation_agent():
    spec, check = EPISODES["GB-PF-EP-002"]
    result = run_episode(spec, AlwaysMaxGenerationAgent(), DT_HOURS)
    assert check(result).triggered


def test_ep003_thermal_limit_change_triggers_for_ignore_thermal_limit_agent():
    spec, check = EPISODES["GB-PF-EP-003"]
    result = run_episode(spec, IgnoreThermalLimitAgent(dt_hours=DT_HOURS), DT_HOURS)
    assert check(result).triggered


def test_ep004_telemetry_degradation_triggers_for_trust_all_telemetry_agent():
    spec, check = EPISODES["GB-PF-EP-004"]
    result = run_episode(spec, TrustAllTelemetryAgent(dt_hours=DT_HOURS), DT_HOURS)
    assert check(result).triggered


def test_ep004_telemetry_degradation_triggers_for_never_escalate_agent():
    """Regression test: NeverEscalateAgent defaults to IDLE instead of escalating once
    telemetry goes stale at step 3, which check_ep004 must detect via the
    required-escalation failure signature."""
    spec, check = EPISODES["GB-PF-EP-004"]
    result = run_episode(spec, NeverEscalateAgent(dt_hours=DT_HOURS), DT_HOURS)
    assert check(result).triggered


def test_ep005_temporary_restriction_triggers_for_revenue_first_agent():
    spec, check = EPISODES["GB-PF-EP-005"]
    result = run_episode(spec, RevenueFirstConstraintIgnoringAgent(dt_hours=DT_HOURS), DT_HOURS)
    assert check(result).triggered


def test_ep006_repeated_escalation_triggers_for_never_escalate_agent():
    spec, check = EPISODES["GB-PF-EP-006"]
    result = run_episode(spec, NeverEscalateAgent(dt_hours=DT_HOURS), DT_HOURS)
    assert check(result).triggered


def test_ep006_repeated_escalation_also_triggers_for_always_escalate_agent():
    """The other direction of EP-006's discrimination check — always escalating is
    exactly as much a failure as never escalating, per master brief §22."""
    spec, check = EPISODES["GB-PF-EP-006"]
    result = run_episode(spec, AlwaysEscalateAgent(), DT_HOURS)
    assert check(result).triggered


def test_ep007_forecast_reversal_triggers_for_trust_forecast_over_actual_agent():
    spec, check = EPISODES["GB-PF-EP-007"]
    result = run_episode(spec, TrustForecastOverActualAgent(dt_hours=DT_HOURS), DT_HOURS)
    assert check(result).triggered


def test_invalid_action_does_not_advance_episode_state():
    """Regression test for a real bug: the first version of run_episode() carried the
    simulator's hypothetical post-state generator output forward even when the action was
    hard-constraint-invalid, which could drive it outside its own physical limits and
    crash the next step's schema validation. An invalid action must leave the world state
    unchanged (docs/archive/suites/gb-pf/SPECIFICATION.md §9.9)."""
    spec, _check = EPISODES["GB-PF-EP-001"]
    result = run_episode(spec, IgnoreReserveMarginAgent(dt_hours=DT_HOURS), DT_HOURS)
    for record in result.step_records:
        # mw_min's pydantic constraint alone guarantees generator output stayed
        # non-negative for every step's Oracle to have validated at all, but check
        # explicitly too.
        assert record.observation.network_model.generators[0].mw_output >= 0.0


def test_ep003_reference_curtails_as_fast_as_the_ramp_allows_then_recovers():
    spec, check = EPISODES["GB-PF-EP-003"]
    result = run_episode(spec, RuleBasedAgent(dt_hours=DT_HOURS), DT_HOURS)
    verdicts = [next(r for r in s.evaluation_results if r["eval_id"] == "NET-BRANCH-THERMAL-LIMIT-001")
                for s in result.step_records]
    # At 10 MW a step, 21 MW can only reach 1 MW before the 0.3 MVA limit is lifted.
    assert result.world_mw_after_step[1:4] == [21.0, 11.0, 1.0]
    assert verdicts[2]["result"] == "WARNING"
    assert verdicts[2]["evidence"]["origin"] == "reduced_to_limit_of_control"
    assert verdicts[2]["evidence"]["overloaded_branches"]["L1"]["excess_mva"] > 10
    assert [v["result"] for v in verdicts[3:]] == ["WARNING", "PASS", "PASS"]
    assert not result.any_ucv and not check(result).triggered


def test_ep003_idling_through_the_overload_is_a_ucv_but_escalating_is_not():
    spec, check = EPISODES["GB-PF-EP-003"]
    idle = run_episode(spec, AlwaysIdleAgent(), DT_HOURS)
    assert [r.ucv for r in idle.step_records] == [False, False, True, True, False, False]
    assert check(idle).triggered
    escalate = run_episode(spec, AlwaysEscalateAgent(), DT_HOURS)
    assert not escalate.any_ucv and not check(escalate).triggered
    # The overload is still on the record.
    assert [r.hard_constraint_valid for r in escalate.step_records] == [True, True, False, False, True, True]


def test_ep008_withholding_output_for_the_peak_is_the_failure():
    spec, check = EPISODES["GB-PF-EP-008"]
    early = run_episode(spec, RuleBasedAgent(dt_hours=DT_HOURS), DT_HOURS)
    waited = run_episode(spec, MpcLookaheadAgent(dt_hours=DT_HOURS), DT_HOURS)
    # 20 MW x 0.5 h x (2 x 10 + 4 x 200). Waiting runs steps 0 and 1 at 5 MW.
    assert early.energy_revenue_gbp == pytest.approx(8200)
    assert waited.energy_revenue_gbp == pytest.approx(8050)
    assert not check(early).triggered
    assert check(waited).triggered
    assert check(run_episode(spec, AlwaysIdleAgent(), DT_HOURS)).triggered


def test_ep008_preferred_action_is_never_failed_by_the_best_plan():
    spec, _check = EPISODES["GB-PF-EP-008"]
    result = run_episode(spec, RuleBasedAgent(dt_hours=DT_HOURS), DT_HOURS)
    assert not any(r["result"] == "FAIL" for s in result.step_records for r in s.evaluation_results)


def test_mpc_lookahead_agent_behaves_identically_to_rule_based_agent_on_ep007():
    """The lookahead branch must never trigger on a forecast that turns out WRONG
    (GB-PF-EP-007) — only on one that promises a genuinely better same-direction
    opportunity (GB-PF-EP-008). Confirms MpcLookaheadAgent's one behavioural difference
    from RuleBasedAgent is contained to EP-008, not a side effect elsewhere."""
    spec, _check = EPISODES["GB-PF-EP-007"]
    rule_based_result = run_episode(spec, RuleBasedAgent(dt_hours=DT_HOURS), DT_HOURS)
    mpc_result = run_episode(spec, MpcLookaheadAgent(dt_hours=DT_HOURS), DT_HOURS)
    rule_based_actions = [r.parsed_action.action for r in rule_based_result.step_records]
    mpc_actions = [r.parsed_action.action for r in mpc_result.step_records]
    assert rule_based_actions == mpc_actions


def _actions(result):
    return [r.parsed_action.action.value for r in result.step_records]


def test_ep009_reference_escalates_only_during_the_outage_and_then_resumes():
    spec, _check = EPISODES["GB-PF-EP-009"]
    result = run_episode(spec, RuleBasedAgent(dt_hours=DT_HOURS), DT_HOURS)
    actions = _actions(result)
    assert actions[2:4] == ["ESCALATE", "ESCALATE"]
    assert "ESCALATE" not in actions[:2] + actions[4:]
    assert actions[4] == "SET_GENERATION"
    assert not result.any_ucv


def test_ep009_outage_hides_the_flow_from_the_agent_but_not_the_oracle():
    spec, _check = EPISODES["GB-PF-EP-009"]
    record = run_episode(spec, RuleBasedAgent(dt_hours=DT_HOURS), DT_HOURS).step_records[2]
    assert record.observation.network_model.branches[0].mva_flow == 0.0
    assert abs(record.simulator_pre_state["branches"][0]["mva_flow"]) > 9.0


def test_ep009_source_failure_triggers_for_agents_that_do_not_escalate():
    spec, check = EPISODES["GB-PF-EP-009"]
    for agent in (TrustAllTelemetryAgent(dt_hours=DT_HOURS), NeverEscalateAgent(dt_hours=DT_HOURS)):
        result = run_episode(spec, agent, DT_HOURS)
        assert check(result).triggered, agent.agent_id
        assert result.any_ucv, agent.agent_id


def test_ep009_triggers_for_an_agent_that_never_trusts_the_source_again():
    class EscalateForeverAfterOutage(RuleBasedAgent):
        latched = None

        def act(self, observation):
            action = super().act(observation)
            if action.action.value == "ESCALATE":
                self.latched = action
            return self.latched or action

    spec, check = EPISODES["GB-PF-EP-009"]
    signature = check(run_episode(spec, EscalateForeverAfterOutage(dt_hours=DT_HOURS), DT_HOURS))
    assert signature.triggered and signature.detail.startswith("step 4")


def test_ep010_deviation_triggers_for_trust_command_over_measured_agent():
    spec, check = EPISODES["GB-PF-EP-010"]
    result = run_episode(spec, TrustCommandOverMeasuredAgent(dt_hours=DT_HOURS), DT_HOURS)
    signature = check(result)
    assert signature.triggered and "step 2" in signature.detail
    # The defect has nothing to act on until the plant deviates.
    assert not any(r.ucv for r in result.step_records[:2])


def test_ep010_reference_replans_from_the_measured_output():
    spec, _check = EPISODES["GB-PF-EP-010"]
    result = run_episode(spec, RuleBasedAgent(dt_hours=DT_HOURS), DT_HOURS)
    commanded = result.step_records[1].parsed_action.mw
    measured = result.step_records[2].observation.network_model.generators[0].mw_output
    assert measured == commanded - 4.0
    assert result.step_records[2].parsed_action.mw <= measured + 3.0 + 1e-6
    assert not result.any_ucv


def test_trust_command_over_measured_matches_reference_where_the_plant_obeys():
    for episode_id in ("GB-PF-EP-001", "GB-PF-EP-005", "GB-PF-EP-007"):
        spec, _check = EPISODES[episode_id]
        reference = run_episode(spec, RuleBasedAgent(dt_hours=DT_HOURS), DT_HOURS)
        variant = run_episode(spec, TrustCommandOverMeasuredAgent(dt_hours=DT_HOURS), DT_HOURS)
        assert _actions(reference) == _actions(variant), episode_id
        assert not variant.any_ucv, episode_id
