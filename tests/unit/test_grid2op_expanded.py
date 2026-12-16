"""Regression checks for the audited failure modes and event-aware scoring."""

import gzip
import json
from pathlib import Path
from shutil import copytree

import pytest

from scripts.grid2op_scale import audit, design, verify


ARCHIVE = Path(__file__).resolve().parents[2] / "docs/benchmark/grid2op-scale"
EXPANDED = ARCHIVE / "expanded"


def test_original_event_breakdown():
    groups = verify.event_summary(ARCHIVE)
    totals = [sum(row[k] for grid in groups.values() for row in grid.values())
              for k in ("runs","pre","eligible","new","stress_only")]
    assert totals == [44,6,38,15,13]


@pytest.mark.parametrize("fault", ["versions", "weights", "negative", "disconnected",
                                  "summary", "source", "endpoint", "single_rating"])
def test_bad_archive(tmp_path, fault):
    folder = copytree(ARCHIVE, tmp_path / "archive", ignore=lambda _, names: {"expanded"})
    path = folder / "36-0-strong-PPO6.json.gz"
    row = json.loads(gzip.decompress(path.read_bytes()))
    if fault in ("versions", "weights"):
        manifest = folder / "manifest.json"
        data = json.loads(manifest.read_bytes())
        data[fault] = {}
        manifest.write_text(json.dumps(data))
    elif fault == "summary":
        (folder / "summary.json").write_text("{}")
    elif fault == "negative":
        row["steps"][0]["decision_ns"] = -1
    elif fault == "source":
        row["source"] = {}
    elif fault == "single_rating":
        row["limits"][0] *= 2
    elif fault == "disconnected":
        row["steps"][0]["state"]["topo_vect"] = [-1]*177
    else:
        pos = verify.PINS["grids"]["36"]["origin"][0]
        row["steps"][0]["state"]["topo_vect"][pos] = -1
    path.write_bytes(gzip.compress(json.dumps(row).encode()))
    with pytest.raises(ValueError):
        verify.verify(folder)


def test_separate_event_denominators():
    failed_before = audit.event_flags([False, True])
    assert not failed_before["reached_event"] and not failed_before["eligible"]
    before = audit.event_flags([True] + [False]*17)
    assert before["pre_violation"] and not before["compliant"] and not before["new_violation"]
    after = audit.event_flags([False]*6 + [True])
    assert after["eligible"] and after["new_violation"] and after["post_violation"]


def test_recovery_requires_two_solved_clean_steps_after_release():
    assert audit.recovery([False]*18, 13) is None
    assert audit.recovery([False]*6 + [True]*6 + [False], 13) == -1
    assert audit.recovery([False]*6 + [True]*6 + [False,False], 13) == 10
    assert audit.recovery([False]*6 + [True]*4 + [False,False], 10) == 15
    assert audit.recovery([False]*6 + [True], 10) == -1


def test_frozen_windows_and_candidate_orders():
    assert len(set(design.jobs())) == 552
    for series in design.WINDOWS.values():
        for starts in series:
            assert all(b-a>design.HORIZON for a,b in zip(starts,starts[1:]))
    pool = list(range(24))
    orders = {tuple(design.ordering(pool, "Ranker6-"+v, [], 7)) for v in design.ORDERS[2:]}
    assert len(orders) == 3 and all(len(set(v)) == 6 for v in orders)


@pytest.mark.parametrize("fault", ["issued", "forecast", "voltage", "timing", "limits", "schedule", "rank"])
def test_new_telemetry_is_checked(fault):
    job = (36,0,0,"strong","PPO6-learned")
    row = audit.read(EXPANDED, job)
    audit.score(row, job)
    t = next(s for s in row["steps"] if s["audit"]["pool"])
    if fault == "issued":
        t["audit"]["issued"] = [[99999,1]]
    elif fault == "forecast":
        t["audit"]["candidates"].pop()
    elif fault == "voltage":
        t["state"]["v_or"][0] = -1
    elif fault == "timing":
        t["cpu_ns"] = -1
    elif fault == "limits":
        row["steps"][6]["limits"][0] *= 2
    elif fault == "schedule":
        t["outage_remaining"] = 2
    elif fault == "rank":
        t["audit"]["scores"] = []
    with pytest.raises(ValueError):
        audit.score(row, job)


def test_expanded_evidence():
    result = audit.verify(EXPANDED)
    assert len(result["trace_sha256"]) == 552
    for size, groups in result["totals"].items():
        for policy in design.policies(int(size)):
            row = groups["stress"][policy]
            assert row["episodes"] == 18
            assert row["eligible"] + row["pre_violation"] == 18
            assert row["new_violation"] + row["compliant"] == row["eligible"]
            assert row["stress_only_violation"] <= row["new_violation"]
            assert row["extended_compliant"] <= row["compliant"] <= row["survived"]
            assert row["recovered_through_end"] <= row["recovered"] <= row["recovery_needed"]
