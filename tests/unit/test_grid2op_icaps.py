"""Transfer data, pairing and provenance regression checks."""
import bz2
from pathlib import Path

import pytest

from scripts.grid2op_scale import audit, icaps


FOLDER = Path(__file__).resolve().parents[2] / "docs/benchmark/grid2op-icaps"


def test_transfer_demand_order(tmp_path):
    def sample(name, order):
        path = tmp_path / name
        with bz2.open(path, "wt") as stream:
            print(*(f"load_{i}" for i in order), sep=";", file=stream)
            print(*order, sep=";", file=stream)
        return icaps.vectors(path)

    assert sample("forward", range(37)) == sample("reverse", range(36, -1, -1))
    with pytest.raises(ValueError, match="schema"):
        sample("duplicate", [1] * 37)


def test_transfer_identity():
    job = icaps.JOBS[0]
    row = audit.read(FOLDER, job)
    with pytest.raises(ValueError, match="identity"):
        audit.score(row, job)
    with pytest.raises(ValueError, match="identity"):
        audit.score(row, job, source_name=icaps.NAMES[1])


def test_transfer_archive():
    result = icaps.verify(FOLDER)
    assert len(result["trace_sha256"]) == 336
    groups = result["totals"]["36"]
    assert len(groups["stress"]) == 14
    for policy, metrics in groups["stress"].items():
        assert metrics["episodes"] == 18
        assert groups["control"][policy]["episodes"] == 6
        assert metrics["matched_control_compliant"] == 3 * groups["control"][policy]["compliant"]
