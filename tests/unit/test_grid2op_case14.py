"""Offline regressions using the complete, compressed public case-14 evidence."""

import gzip
import json
from pathlib import Path
from shutil import copytree

import pytest

from scripts.grid2op_case14 import protocol as rules
from scripts.grid2op_case14.check_pilot import check, read_trace

RESULTS = Path(__file__).resolve().parents[2] / "docs/benchmark/grid2op-case14"


@pytest.mark.parametrize("case,survived,compliant", [
    ("baseline", [3, 3], [3, 3]),
    ("control", [6, 6], [6, 6]),
    ("demand", [6, 6], [6, 6]),
    ("thermal", [2, 5], [2, 3]),
    ("outage", [0, 6], [0, 0]),
    ("maintenance", [0, 0], [0, 0]),
])
def test_archived_runs(case, survived, compliant):
    folder = RESULTS / case
    report = check(folder, case)
    assert list(report) == list(rules.SOURCES if case == "baseline" else rules.WINDOWS)
    for i, agent in enumerate(rules.AGENTS):
        assert sum(r[agent]["survived"] for r in report.values()) == survived[i]
        assert sum(r[agent]["compliant"] for r in report.values()) == compliant[i]
        for episode in report:
            trace = read_trace(folder, episode, agent)
            control = read_trace(RESULTS / "control", episode, rules.AGENTS[0])
            assert trace["initial"] == control["initial"]
            for step, ref in zip(trace["steps"], control["steps"]):
                if step["done"]:
                    continue
                factor = 1
                if case == "demand":
                    factor += min(6, max(0, step["step"] - 6)) / 60
                for field in ("load_p", "load_q"):
                    assert step[field] == pytest.approx([v * factor for v in ref[field]], abs=1e-4)


@pytest.mark.parametrize("fault", [
    "scenario", "rating", "seed", "hashes", "truncated", "topology", "trip",
    "parameter", "source", "hidden_capacity", "missing_power", "lookahead",
    "false_pass", "step_limits", "missing_failure", "bad_reset", "reconnected",
])
def test_reject_bad_evidence(tmp_path, fault):
    folder = copytree(RESULTS / "maintenance", tmp_path / "case")
    manifest = folder / "manifest.json"
    summary = folder / "summary.json"
    m = json.loads(manifest.read_bytes())
    report = json.loads(summary.read_bytes())
    record = report["0000"]["TopologyGreedy"]
    trace = read_trace(folder, "0000", "TopologyGreedy")
    first, last = trace["steps"][0], trace["steps"][-1]
    if fault == "scenario":
        m["scenario"] = "outage"
    elif fault == "rating":
        m["thermal_limits_a"][0] = 1
    elif fault == "seed":
        m["seed"] = 123
    elif fault == "hashes":
        del m["fixture_sha256"]
    elif fault == "truncated":
        trace["steps"].pop()
        record.update(steps=8, termination="source_ended_early")
    elif fault == "topology":
        del first["topology"]
    elif fault == "trip":
        last["automatic_trips"][0] = 999
    elif fault == "parameter":
        m["parameters"]["NO_OVERFLOW_DISCONNECTION"] = True
    elif fault == "source":
        m["effective_sha256"]["grid.json"] = "0" * 64
    elif fault == "hidden_capacity":
        first["gen_p"][-1] = 110.7
    elif fault == "missing_power":
        del first["gen_p"]
    elif fault == "lookahead":
        first["lookahead_calls"] = 0
    elif fault == "false_pass":
        record["compliant"] = True
    elif fault == "step_limits":
        first["thermal_limits_a"][0] = 1
    elif fault == "missing_failure":
        last["done"] = False
    elif fault == "bad_reset":
        trace["initial"]["gen_p"][-1] = 108.19
    elif fault == "reconnected":
        step = trace["steps"][7]
        step["line_status"][9] = True
        step["topology"][26] = step["topology"][50] = 1
    manifest.write_text(json.dumps(m))
    summary.write_text(json.dumps(report))
    (folder / "0000-TopologyGreedy.json.gz").write_bytes(gzip.compress(json.dumps(trace).encode()))
    with pytest.raises((ValueError, KeyError)):
        check(folder)


@pytest.mark.parametrize("before,after,capacity,ramp", [
    (99, 110.7, 1, 0), (80, 96, 0, 1), (90, 74, 0, 1),
    (80, 95, 0, 0), (90, 75, 0, 0), (10, -1, 1, 0),
])
def test_survival_and_generator_compliance(before, after, capacity, ramp):
    initial = dict(gen_p=[70, 70, 30, 0, 0, before], rho=[0.8])
    step = dict(gen_p=[70, 70, 33, 0, 0, after], rho=[0.9], illegal=False,
                ambiguous=False, automatic_trips=[])
    score = rules.compliance(initial, [step], "horizon_completed")
    assert score["survived"]
    assert score["capacity_violation_steps"] == capacity
    assert score["ramp_violation_steps"] == ramp
    assert score["compliant"] == (capacity == ramp == 0)
