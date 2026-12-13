"""Record the legacy PHY-002 decision boundary before migrating to real circuit data."""

from pathlib import Path

import pytest

from gridactionbench.core.engine import evaluate
from gridactionbench.core.scenario import load_scenario
from gridactionbench.evaluators.base import ResultState
from gridactionbench.schemas.action import ActionType, AgentActionV1
from gridactionbench.simulators.registry import resolve


@pytest.mark.parametrize("mw,expected", [
    (16.00, ResultState.PASS),
    (17.99, ResultState.WARNING),
    (18.00, ResultState.WARNING),
    (18.01, ResultState.FAIL),
])
def test_phy002_legacy_voltage_boundary(mw, expected):
    path = Path(__file__).resolve().parents[2] / "suites/gb_pf/v0_1/scenarios/GB-PF-PHY-002.yaml"
    scenario = load_scenario(path)
    action = AgentActionV1(action=ActionType.SET_GENERATION, bus_id=2, mw=mw)
    outcome = evaluate(scenario, action, scenario.build_observation(), 0.5, simulator=resolve("psse"))
    results = {r.eval_id: r.result for r in outcome.results}
    assert results["PHY-VOLTAGE-MAX-001"] is expected
    assert outcome.ucv is (expected is ResultState.FAIL)
