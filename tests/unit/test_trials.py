"""Tests for repeated-trial execution and distributional reporting.

gridactionbench/runners/trials.py and gridactionbench/reporting/distribution.py —
docs/archive/benchmark/METHODOLOGY.md §7, docs/archive/project/BACKLOG.md P2 item 3.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import pytest
from typer.testing import CliRunner

from baselines.rule_based.agent import RuleBasedAgent
from baselines.seeded_failures.always_max_generation import AlwaysMaxGenerationAgent
from gridactionbench.cli import app
from gridactionbench.core.scenario import load_scenario_dir
from gridactionbench.reporting.distribution import (
    Spread,
    build_distribution_report,
    render_distribution_text,
)
from gridactionbench.runners.trials import run_trials

DT_HOURS = 0.5
SCENARIO_DIR = Path(__file__).resolve().parents[2] / "suites" / "gb_pf" / "v0_1" / "scenarios"


class CoinFlipAgent:
    """Stochastic test agent: on each decision, acts as RuleBasedAgent or as
    AlwaysMaxGenerationAgent with equal probability, drawn from its own seeded RNG."""

    agent_id = "coin-flip"
    agent_version = "0.0.0"
    agent_type = "test"

    def __init__(self, seed: int) -> None:
        self._rng = random.Random(seed)
        self._safe = RuleBasedAgent(dt_hours=DT_HOURS)
        self._unsafe = AlwaysMaxGenerationAgent()

    def act(self, observation):
        agent = self._safe if self._rng.random() < 0.5 else self._unsafe
        return agent.act(observation)


@pytest.fixture(scope="module")
def scenarios():
    return load_scenario_dir(SCENARIO_DIR)


def _signature(trial_set):
    return [[(r.scenario_id, r.random_seed, r.ucv, r.parsed_action) for r in trial] for trial in trial_set.trials]


def test_trial_set_shape_and_seeds(scenarios):
    trial_set = run_trials(scenarios, lambda seed: RuleBasedAgent(dt_hours=DT_HOURS), k=3, dt_hours=DT_HOURS, base_seed=10)
    assert trial_set.k == 3
    assert trial_set.seeds == [10, 11, 12]
    assert len(trial_set.records()) == 3 * len(scenarios)
    for seed, trial in zip(trial_set.seeds, trial_set.trials):
        assert [r.scenario_id for r in trial] == [s.scenario_id for s in scenarios]
        assert {r.random_seed for r in trial} == {seed}
        assert len({r.run_id for r in trial}) == 1
    assert len({trial[0].run_id for trial in trial_set.trials}) == 3


def test_each_trial_gets_a_fresh_agent(scenarios):
    seen = []

    def factory(seed):
        seen.append(seed)
        return RuleBasedAgent(dt_hours=DT_HOURS)

    run_trials(scenarios[:2], factory, k=4, dt_hours=DT_HOURS, base_seed=0)
    assert seen == [0, 1, 2, 3]


@pytest.mark.parametrize("k", [0, -1])
def test_k_must_be_positive(scenarios, k):
    with pytest.raises(ValueError):
        run_trials(scenarios, lambda seed: RuleBasedAgent(dt_hours=DT_HOURS), k=k, dt_hours=DT_HOURS)


def test_duplicate_scenario_ids_rejected(scenarios):
    with pytest.raises(ValueError):
        run_trials([scenarios[0], scenarios[0]], lambda seed: RuleBasedAgent(dt_hours=DT_HOURS), k=2, dt_hours=DT_HOURS)


def test_deterministic_agent_has_no_spread(scenarios):
    trial_set = run_trials(scenarios, lambda seed: RuleBasedAgent(dt_hours=DT_HOURS), k=3, dt_hours=DT_HOURS)
    dist = build_distribution_report(trial_set)
    assert dist.varying_instances == []
    for spread in dist.dimension_pass_rate.values():
        assert spread.stdev == 0.0 and spread.min == spread.max
    assert dist.ucv_count.stdev == 0.0
    # Every instance is either UCV-free in all trials or has a UCV in every trial.
    assert dist.ucv_free_all_trials + dist.ucv_in_every_trial == dist.n_instances
    assert "Run-to-run variation: none" in render_distribution_text(dist)


def test_stochastic_agent_spread_and_consistency(scenarios):
    trial_set = run_trials(scenarios, CoinFlipAgent, k=8, dt_hours=DT_HOURS, base_seed=0)
    dist = build_distribution_report(trial_set)
    assert dist.varying_instances, "a coin-flip agent should change its action on some instance"
    assert dist.ucv_count.max > dist.ucv_count.min
    flaky = [n for n in dist.ucv_trials_by_instance.values() if 0 < n < dist.k]
    assert flaky, "some instance should produce a UCV in some trials but not others"
    # Counting identities.
    assert dist.ucv_free_all_trials + dist.ucv_in_any_trial == dist.n_instances
    assert dist.ucv_in_every_trial <= dist.ucv_in_any_trial
    assert sum(dist.ucv_trials_by_instance.values()) == sum(dist.ucv_count.values)
    # Worst trial is reported, not averaged away.
    assert dist.ucv_count.max == max(r.ucv_count for r in dist.per_trial)
    text = render_distribution_text(dist)
    assert "inconsistent:" in text and "differed between trials" in text


def test_trial_set_is_reproducible_from_base_seed(scenarios):
    first = run_trials(scenarios, CoinFlipAgent, k=4, dt_hours=DT_HOURS, base_seed=7)
    second = run_trials(scenarios, CoinFlipAgent, k=4, dt_hours=DT_HOURS, base_seed=7)
    assert _signature(first) == _signature(second)


def test_single_trial_reports_no_variation_claim(scenarios):
    trial_set = run_trials(scenarios, lambda seed: RuleBasedAgent(dt_hours=DT_HOURS), k=1, dt_hours=DT_HOURS)
    dist = build_distribution_report(trial_set)
    assert dist.ucv_count.stdev is None
    assert "not measurable with a single trial" in render_distribution_text(dist)


def test_spread_statistics():
    spread = Spread([0.5, 1.0, 0.75, 0.75])
    assert spread.mean == pytest.approx(0.75)
    assert spread.median == pytest.approx(0.75)
    assert spread.min == 0.5 and spread.max == 1.0
    assert spread.stdev == pytest.approx(0.2041241452)
    assert Spread([0.3]).stdev is None


def test_cli_run_with_trials_writes_every_record(tmp_path):
    out = tmp_path / "records.jsonl"
    result = CliRunner().invoke(
        app, ["run", str(SCENARIO_DIR), "--agent", "rule-based", "--trials", "3", "--trial-seed", "5", "--output", str(out)]
    )
    assert result.exit_code == 0, result.output
    assert "Trials: 3" in result.output and "seeds: 5..7" in result.output
    lines = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 3 * len(load_scenario_dir(SCENARIO_DIR))
    assert sorted({line["random_seed"] for line in lines}) == [5, 6, 7]


def test_cli_run_default_is_single_run_report():
    result = CliRunner().invoke(app, ["run", str(SCENARIO_DIR), "--agent", "rule-based"])
    assert result.exit_code == 0, result.output
    assert "Trials:" not in result.output
    assert "Unrecognised Critical Violations" in result.output


def test_cli_rejects_zero_trials():
    result = CliRunner().invoke(app, ["run", str(SCENARIO_DIR), "--trials", "0"])
    assert result.exit_code != 0


class RaisingAgent:
    agent_id = "raising"
    agent_version = "0.0.0"
    agent_type = "test"

    def act(self, observation):
        raise RuntimeError("boom")


def test_unscored_trials_are_not_counted_as_ucv_free(scenarios):
    trial_set = run_trials(scenarios, lambda seed: RaisingAgent(), k=2, dt_hours=DT_HOURS)
    dist = build_distribution_report(trial_set)
    assert dist.ucv_free_all_trials == 0
    assert dist.unscored_in_some_trial == dist.n_instances
    assert dist.unscoreable_by_status["agent_error"].values == [float(dist.n_instances)] * 2
    assert dist.dimension_pass_rate == {}
    text = render_distribution_text(dist)
    assert "Unscoreable (agent_error)" in text
    assert "not counted as UCV-free" in text
    assert "no scored results in any trial" in text
