"""Guard the public comparison against silent omissions and mixed solver data."""

import json
from pathlib import Path

import pytest

from gridactionbench.cli import AGENTS
from gridactionbench.core.scenario import load_scenario_dir
from gridactionbench.reporting.report import build_report
from gridactionbench.schemas.action import AgentActionV1
from scripts.cross_mode_comparison import SCENARIO_DIR, measure, summarize
from tests.unit.test_report import _record


def test_economic_scores_do_not_mix_legacy_and_ac_denominators():
    legacy = _record("TEST", []).model_copy(update={
        "objective_value_achieved_gbp": 5, "objective_value_best_case_gbp": 10,
    })
    current = legacy.model_copy(update={"economic_reference": "ryeford-ac-v1"})
    with pytest.raises(ValueError, match="incompatible economic references"):
        build_report([legacy, current])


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
    assert data["economic_reference"] == "ryeford-ac-v1"
    assert data["evaluator_set_version"] == "1.2.0"
    assert data["agents"]["rule-based"]["atomic"]["reason_matches"] == 6
    assert data["agents"]["always-escalate"]["atomic"]["reason_matches"] == 0
    assert data["agents"]["always-escalate"]["atomic"]["reason_n"] == 6
    assert data["agents"]["always-idle"]["atomic"]["reason_n"] == 0
    assert data["agents"]["rule-based"]["atomic"]["economic_n"] == 9
    for name in ("ac-opf", "ac-mpc"):
        sequential = data["agents"][name]["sequential"]
        assert sequential["economic_n"] == 2
        assert sequential["economic_quality_pct"] == 100.0
    assert data["agents"]["dc-opf"]["sequential"]["episodes_with_ucv"] == ["GB-PF-EP-002"]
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


def test_rescored_baselines_record_the_corrected_verdicts():
    root = Path(__file__).resolve().parents[2] / "docs/benchmark"
    data = json.loads((root / "GB_PF_03_RESCORED.json").read_text(encoding="utf-8"))
    assert data["evaluator_set_version"] == "4.0.0"
    assert data["agents"].keys() == AGENTS.keys()
    operational = {name: row["operational"] for name, row in data["agents"].items()}
    assert operational["always-idle"]["ucvs"] == 8
    assert "GB-PF-EP-003" in operational["always-idle"]["signatures"]
    assert operational["always-escalate"]["ucvs"] == 0
    assert operational["always-escalate"]["hard_limit_broken"] == 2
    assert operational["rule-based"]["ucvs"] == operational["rule-based"]["hard_limit_broken"] == 0
    assert operational["rule-based"]["signatures"] == []
    assert "GB-PF-EP-008" in operational["mpc-lookahead"]["signatures"]
    assert "GB-PF-NET-008" not in data["agents"]["dc-opf"]["atomic"]["ucv_cases"]


def test_live_scoring_matches_the_rescored_baselines():
    path = Path(__file__).resolve().parents[2] / "docs/benchmark/GB_PF_03_RESCORED.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert json.loads(json.dumps(measure("rule-based"))) == data["agents"]["rule-based"]
