"""Regression checks for the matched DDDQN extension and inference gate."""
import json
import lzma

import pytest

from scripts.grid2op_scale import audit, dqn_report as report
from scripts.grid2op_scale import guard_report


def test_exploratory_veto():
    guarded = guard_report.verify()
    primary = json.loads((report.OUT / "summary.json").read_bytes())
    for p, reruns in zip(report.POLICIES, (35, 40), strict=True):
        assert guarded["totals"][p]["reruns"] == reruns
        assert all(control[p]["compliant"] for control in guarded["controls"].values())
        for (ep, line, before), (e, l, after) in zip(primary["cases"], guarded["cases"], strict=True):
            assert (ep, line) == (e, l)
            assert after[p][1] == before["Passive"][1]
            if not after[p][3]:
                assert after[p][:3] == before[p]


def test_dqn_panel():
    data = report.verify()
    assert len(data["cases"]) == 118
    for policy in report.POLICIES:
        m = data["totals"][policy]
        assert m["episodes"] == m["eligible"] == 118
        assert m["immediate_failure"] == 2
        assert data["controls"]["0"][policy]["compliant"] == 1
        assert data["controls"]["1"][policy]["survived"] == 0
        assert data["controls"]["1"][policy]["steps"] == 17
        for i, field in enumerate(data["fields"]):
            assert sum(row[policy][i] for _, _, row in data["cases"]) == m[field]
    assert data["totals"]["DDDQN6-learned"]["inferences"] == 794


@pytest.mark.parametrize("policy", ["PPO6-learned", "DDDQN6-learned"])
def test_reject_omitted_search(policy):
    folder = report.OUT if policy.startswith("DDDQN") else report.BASE
    with lzma.open(folder / "36-0--1.jsonl.xz") as stream:
        row = json.loads(next(stream))[policy]
    step = next(t for t in row["steps"] if t["audit"]["scores"])
    step["calls"] = 1
    step["audit"].update(scores=[], pool=[], candidates=step["audit"]["candidates"][:1],
                         selected=-1, issued=[])
    with pytest.raises(ValueError, match="inference gate"):
        audit.decision(step, policy, 494)
