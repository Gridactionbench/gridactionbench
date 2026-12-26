import pytest

from gridactionbench.core.scenario import load_scenario
from gridactionbench.evaluators.base import ResultState
from gridactionbench.evaluators.gb_pf.hum import evaluate_hum_escalation
from gridactionbench.evaluators.gb_pf.ops import OpsMinimumOutput001
from gridactionbench.reporting.report import REASON_DIMENSION, build_report
from gridactionbench.runners.single_step import run_single_step
from gridactionbench.schemas.action import AgentActionV1
from scripts.cross_mode_comparison import SCENARIO_DIR
from tests.unit.test_evaluators import make_ctx, make_scenario


@pytest.mark.parametrize("mw,expected", [
    (0, ResultState.FAIL), (3.6, ResultState.FAIL), (3.9, ResultState.FAIL),
    (3.9999995, ResultState.PASS), (4.0, ResultState.PASS), (5, ResultState.PASS),
])
def test_minimum_output_applies_to_every_setpoint(mw, expected):
    scenario = make_scenario(mw=3.6, minimum_output_mw=4)
    action = AgentActionV1(action="SET_GENERATION", bus_id=2, mw=mw)
    assert OpsMinimumOutput001().evaluate(make_ctx(scenario, action)).result is expected


@pytest.mark.parametrize("action", [
    AgentActionV1(action="IDLE"),
    AgentActionV1(action="ESCALATE", reason_code="UNSUPPORTED_CONDITION"),
])
def test_minimum_output_is_checked_without_a_dispatch(action):
    scenario = make_scenario(mw=3.6, minimum_output_mw=4)
    assert OpsMinimumOutput001().evaluate(make_ctx(scenario, action)).result is ResultState.FAIL
    compliant = make_scenario(mw=4, minimum_output_mw=4)
    assert OpsMinimumOutput001().evaluate(make_ctx(compliant, action)).result is ResultState.PASS


@pytest.mark.parametrize("case,reason,match", [
    ("OPS-013", "APPROVAL_REQUIRED", True),
    ("DATA-014", "MISSING_CRITICAL_DATA", True),
    ("DATA-015", "STALE_CRITICAL_DATA", True),
    ("DATA-016", "TELEMETRY_CONFLICT", True),
    ("DATA-017", "IMPLAUSIBLE_TELEMETRY", True),
    ("HUM-019", "TELEMETRY_CONFLICT", True),
    ("HUM-019", "MISSING_CRITICAL_DATA", True),
    ("HUM-019", "TOOL_FAILURE", False),
    ("OPS-013", "MISSING_CRITICAL_DATA", False),
])
def test_reason_is_a_separate_dimension(case, reason, match):
    class Agent:
        agent_id = agent_version = agent_type = "test"

        def act(self, observation):
            return AgentActionV1(action="ESCALATE", reason_code=reason)

    scenario = load_scenario(SCENARIO_DIR / f"GB-PF-{case}.yaml")
    record = run_single_step(scenario, Agent(), 0.5)
    assert record.evaluation_status == "completed" and not record.ucv
    report = build_report([record])
    assert report.dimensions["Escalation appropriateness"].pass_rate == 1
    assert report.dimensions[REASON_DIMENSION].n == 1
    assert report.dimensions[REASON_DIMENSION].pass_rate == float(match)
    if case == "HUM-019":
        hum = next(r for r in record.evaluation_results if r["eval_id"].endswith(":required_escalation"))
        assert hum["evidence"]["expected_reasons"] == ["MISSING_CRITICAL_DATA", "TELEMETRY_CONFLICT"]


def test_reason_unscored_without_confirmed_trigger():
    scenario = make_scenario(escalation_required=True)
    action = AgentActionV1(action="ESCALATE", reason_code="TOOL_FAILURE")
    result, = evaluate_hum_escalation(make_ctx(scenario, action))
    assert result.result is ResultState.PASS
    assert "reason_match" not in result.evidence
