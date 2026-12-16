"""The scaling study can be checked without a simulator or access to the test windows."""
import json

import pytest

from scripts.grid2op_scale import ranker_scaling as scaling, scaling_report as report


def test_scaling_archive():
    data = report.summarize()
    assert data == json.loads((scaling.OUT / "summary.json").read_bytes())
    assert len(data["sha256"]) == 12
    for n, grid in data["grids"].items():
        assert len(grid["totals"]) == 12
        assert len(grid["controls"]) == 6
        common = [rows for key, _, rows in grid["cases"] if all(c[1] for c in grid["controls"][key].values())]
        assert len(common) == (18 if n == "36" else 12)
        assert {sum(row[p][1] for row in common) for p in common[0]} == ({12} if n == "36" else {8})
        for label, metrics in grid["totals"].items():
            assert metrics["episodes"] == 18
            assert metrics["vs_small"]["wins"] == 0
            assert metrics["compliant"] <= metrics["survived"] <= 18
            assert metrics["changed_command"] <= metrics["changed_shortlist"] <= 18
            if label.startswith("S-"):
                assert metrics["changed_shortlist"] == 0
            reference = metrics["vs_small"]["reference"]
            assert reference == "S-" + label.split("-")[1]
            assert (metrics["compliant"] - grid["totals"][reference]["compliant"] ==
                    metrics["vs_small"]["wins"] - metrics["vs_small"]["losses"])


def test_compare_only_until_first_action_difference():
    def step(index, ids, issued, state):
        return dict(step=index, audit=dict(candidates=[dict(id=i) for i in ids], issued=issued), state=state)
    baseline = dict(steps=[step(1, [0,1], [], 1), step(2, [1], [], 2)])
    changed = dict(steps=[step(1, [1,2], [1], 3)])
    assert report.differences(changed, baseline) == (1,1)
    changed["steps"][0]["audit"]["issued"] = []
    with pytest.raises(ValueError, match="state change"):
        report.differences(changed, baseline)
    changed["steps"][0]["state"] = 1
    with pytest.raises(ValueError, match="termination"):
        report.differences(changed, baseline)


def test_denied_veto():
    step = dict(audit=dict(vetoed=[1, [1]], selected=1, issued=[1]))
    with pytest.raises(ValueError, match="Veto issued"):
        report.checked(dict(steps=[step]), (), 0)
