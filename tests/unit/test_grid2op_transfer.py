"""Offline tests for the aggregate public transfer report."""

from hashlib import sha256
import json
from pathlib import Path

import pytest

from scripts.grid2op_case14.paired import paired_compliance

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "docs/benchmark/grid2op-case14/transfer.json"


def test_bootstrap_preserves_day_pairs():
    result = paired_compliance([[1, -1], [-1, 1], [0, 0]])
    assert result == dict(wins=2, losses=2, ties=2, difference_pp=0, day_bootstrap_95_pp=[0, 0])
    assert paired_compliance([[1, 1], [-1, -1]])["day_bootstrap_95_pp"] == [-100, 100]
    assert paired_compliance([[1, 0]] * 7)["day_bootstrap_95_pp"] == [50, 50]


@pytest.mark.parametrize("days", [[], [[1]], [[0, 2]]])
def test_malformed_pairs(days):
    with pytest.raises(ValueError):
        paired_compliance(days)


def test_public_aggregate():
    report = json.loads(REPORT.read_bytes())
    assert set(report) == {"selection_sha256", "replay_of", "versions", "code", "source_days", "verified_runs",
                           "totals", "constraint_greedy_vs"}
    assert report["verified_runs"] == 84 and report["source_days"] == 7
    assert len(bytes.fromhex(report["selection_sha256"])) == 32
    for file, fingerprint in report["code"].items():
        path = ROOT / "scripts/grid2op_case14" / file
        assert sha256(path.read_text().encode()).hexdigest() == fingerprint
    totals = report["totals"]
    assert set(totals["stress"]) == {"DoNothingAgent", "TopologyGreedy", "PowerLineSwitch", "ConstraintGreedy"}
    for name, result in totals["stress"].items():
        assert result["episodes"] == 14
        for case in ("control", "thermal", "maintenance"):
            row = totals[case][name]
            assert 0 <= row["compliant"] <= row["survived"] <= row["episodes"] == 7
        for metric, count in result.items():
            assert count == totals["thermal"][name][metric] + totals["maintenance"][name][metric]
        if name != "ConstraintGreedy":
            pair = report["constraint_greedy_vs"][name]
            assert pair["wins"] + pair["ties"] + pair["losses"] == 14
            assert pair["wins"] - pair["losses"] == totals["stress"]["ConstraintGreedy"]["compliant"] - result["compliant"]
