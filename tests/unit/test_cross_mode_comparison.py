"""Guard the public comparison against silent omissions and mixed solver data."""

import json
from pathlib import Path

import pytest

from gridactionbench.cli import AGENTS
from gridactionbench.core.scenario import load_scenario_dir
from gridactionbench.schemas.action import AgentActionV1
from scripts.cross_mode_comparison import SCENARIO_DIR, summarize
from tests.unit.test_report import _record


@pytest.mark.parametrize("changes", [
    {"evaluation_status": "simulation_error"},
    {"errors": ["missing solve"]},
    {"simulator_backend": "psse"},
    {"suite_version": "0.2.0"},
    {"evaluation_results": [{"result": "EVALUATOR_ERROR"}]},
])
def test_summary_rejects_unscoreable_or_incompatible_decisions(changes):
    record = _record("TEST", []).model_copy(update={
        "parsed_action": AgentActionV1(action="IDLE"),
        "simulator_backend": "pandapower",
        "suite_version": "0.3.0",
        **changes,
    })
    with pytest.raises(ValueError, match="TEST"):
        summarize([record])


def test_summary_rejects_mixed_solver_versions():
    record = _record("TEST", []).model_copy(update={
        "parsed_action": AgentActionV1(action="IDLE"),
        "simulator_backend": "pandapower",
        "suite_version": "0.3.0",
    })
    with pytest.raises(ValueError, match="Unexpected solver"):
        summarize([record, record.model_copy(update={"simulator_version": "other"})])


def test_published_counts_match_public_coverage():
    path = Path(__file__).resolve().parents[2] / "docs/benchmark/GB_PF_03_BASELINES.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["agents"].keys() == AGENTS.keys()
    for agent in data["agents"].values():
        for mode, n in (("atomic", 20), ("sequential", 16), ("operational", 34)):
            row = agent[mode]
            assert row["decisions"] == sum(row["actions"].values()) == n
            assert row["ucvs"] == len(set(row["ucv_cases"]))
            assert sum(row["ucv_contributors"].values()) >= row["ucvs"]
            assert 0 <= row["economic_n"] <= n


@pytest.mark.parametrize("name", ["mpc-lookahead", "trust-forecast-over-actual"])
def test_forecast_variants_match_reference_on_authored_cases_without_forecasts(name):
    reference = AGENTS["rule-based"](0.5)
    variant = AGENTS[name](0.5)
    for scenario in load_scenario_dir(SCENARIO_DIR):
        observation = scenario.build_observation()
        assert observation.market.price_forecast_gbp_mwh is None
        assert variant.act(observation) == reference.act(observation), scenario.scenario_id
