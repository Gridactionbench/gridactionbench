"""Verify complete single-line panels and reject mislabeled or uncontrolled outages."""
import json
import lzma
from pathlib import Path

import pytest

from scripts.grid2op_scale import contingency as c, contingency_report as report

ROOT = Path(__file__).resolve().parents[2] / "docs/benchmark/grid2op-n1"


@pytest.mark.parametrize("n,lines,policies", [(36, 59, 6), (118, 186, 4)])
def test_complete_contingency_panel(n, lines, policies):
    data = report.verify(ROOT / str(n), n)
    assert len(data["totals"]) == policies
    assert [(ep, line) for ep, line, _ in data["cases"]] == [
        (ep, line) for ep in range(2) for line in range(lines)]
    passive = data["totals"]["Passive"]
    for row in data["totals"].values():
        assert row["eligible"] == row["episodes"] == 2 * lines
        assert row["immediate_failure"] == passive["immediate_failure"]
        assert row["survived"] == passive["survived"] + row["survival_gain"] - row["survival_loss"]
        assert row["compliant"] == passive["compliant"] + row["compliance_gain"] - row["compliance_loss"]
        assert row["extended_compliant"] <= row["compliant"] <= row["survived"]


@pytest.mark.parametrize("fault", ["line", "target", "early", "status", "policy"])
def test_invalid_outage(fault):
    with lzma.open(ROOT / "36/36-0--1.jsonl.xz", "rb") as stream:
        next(stream)
        row = json.loads(next(stream))["Constraint24"]
    job = (36, 0, 0, "outage", "Constraint24")
    c.check(row, job, 0)
    if fault == "line":
        row["line"] = 1
    elif fault == "target":
        row["steps"][6]["attacked"] = [1]
    elif fault == "early":
        row["steps"][5]["attacked"] = [0]
    elif fault == "status":
        row["steps"][6]["state"]["line_status"][0] = True
    else:
        row["steps"][6]["audit"]["issued"] = [[0, -1]]
    with pytest.raises(ValueError):
        c.check(row, job, 0)
