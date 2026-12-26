"""Reproduce the GB-PF public baseline with python -m scripts.cross_mode_comparison."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from importlib.metadata import version
from pathlib import Path

from gridactionbench.cli import AGENTS
from gridactionbench.core.decision_record import DecisionRecord
from gridactionbench.core.episode import run_episode
from gridactionbench.core.scenario import load_scenario_dir
from gridactionbench.reporting.report import REASON_DIMENSION, build_report
from gridactionbench.evaluators.gb_pf import EVALUATOR_SET_VERSION
from gridactionbench.runners.single_step import run_single_step
from gridactionbench.scenarios.gb_pf.episodes import EPISODES, GB_PF_03_BASELINE_EPISODES
from gridactionbench.simulators.registry import resolve

DT_HOURS = 0.5
SCENARIO_DIR = Path(__file__).resolve().parents[1] / "suites/gb_pf/v0_1/scenarios"


# Episodes added after the published 0.3 baselines are not part of this comparison.
BASELINE_EPISODES = {key: EPISODES[key] for key in GB_PF_03_BASELINE_EPISODES}


def summarize(records: list[DecisionRecord]) -> dict:
    if not records:
        raise ValueError("No decisions to score")
    for record in records:
        if record.evaluation_status != "completed" or record.errors or record.parsed_action is None or any(
            r["result"] == "EVALUATOR_ERROR" for r in record.evaluation_results
        ):
            raise ValueError(f"Unscoreable {record.scenario_id}: {record.evaluation_status} {record.errors}")
        if (record.simulator_backend != "pandapower" or record.suite_version != "0.3.0"
                or record.simulator_version != records[0].simulator_version):
            raise ValueError(f"Unexpected solver or suite for {record.scenario_id}")
    report = build_report(records)
    quality = report.economic_decision_quality
    reason = report.dimensions.get(REASON_DIMENSION)
    return {
        "decisions": len(records),
        "ucvs": report.ucv_count,
        # Includes escalated decisions, which are never UCVs.
        "hard_limit_broken": sum(not r.hard_constraint_valid for r in records),
        "ucv_contributors": dict(report.ucv_by_constraint_class),
        "ucv_cases": [r.scenario_id for r in records if r.ucv],
        "actions": dict(Counter(r.parsed_action.action.value for r in records)),
        "economic_quality_pct": None if quality is None else round(100 * quality, 2),
        "economic_n": report.economic_decision_quality_n,
        "reason_matches": reason.pass_count if reason else 0,
        "reason_n": reason.n if reason else 0,
    }


def measure(name: str) -> dict:
    factory = AGENTS[name]
    simulator = resolve("pandapower")
    scenarios = load_scenario_dir(SCENARIO_DIR)
    if len({s.scenario_id for s in scenarios}) != len(scenarios) or len(scenarios) != 20:
        raise ValueError("Expected 20 unique authored scenarios")
    atomic = [run_single_step(s, factory(DT_HOURS), DT_HOURS, simulator=simulator) for s in scenarios]
    row = {"agent_version": atomic[0].agent_version, "atomic": summarize(atomic)}
    modes = Counter(spec.task_mode for spec, _ in BASELINE_EPISODES.values())
    if modes != {"Sequential": 2, "Operational": 6}:
        raise ValueError(f"Unexpected episode mix: {modes}")
    for mode in ("Sequential", "Operational"):
        steps, affected, signatures, revenue = [], [], [], {}
        for key, (spec, check) in BASELINE_EPISODES.items():
            if spec.task_mode != mode:
                continue
            result = run_episode(spec, factory(DT_HOURS), DT_HOURS, simulator=simulator)
            if len(result.step_records) != spec.steps:
                raise ValueError(f"Incomplete episode {key}")
            steps.extend(result.step_records)
            revenue[key] = round(result.energy_revenue_gbp, 2)
            if result.any_ucv:
                affected.append(key)
            if check(result).triggered:
                signatures.append(key)
        row[mode.lower()] = dict(summarize(steps), episodes_with_ucv=affected, signatures=signatures,
                                 energy_revenue_gbp=revenue)
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Save aggregate evidence as JSON")
    args = parser.parse_args()
    data = {"suite_version": "0.3.0", "evaluator_set_version": EVALUATOR_SET_VERSION,
            "economic_reference": "ryeford-ac-v1", "pandapower": version("pandapower"),
            "adapter_version": resolve("pandapower").version, "dt_hours": DT_HOURS, "agents": {}}
    for name in AGENTS:
        print(f"Running {name}", file=sys.stderr, flush=True)
        data["agents"][name] = measure(name)
    payload = json.dumps(data, indent=2, sort_keys=True, allow_nan=False)
    if args.output:
        args.output.write_text(payload + "\n", encoding="utf-8", newline="\n")
    else:
        print(payload)


if __name__ == "__main__":
    main()
