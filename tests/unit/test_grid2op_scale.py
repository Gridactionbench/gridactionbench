"""Verify archived large-grid traces without the optional simulator or PPO download."""

import json
from pathlib import Path

import pytest

from scripts.grid2op_scale.verify import read, score, verify


ARCHIVE = Path(__file__).resolve().parents[2] / "docs/benchmark/grid2op-scale"


def test_recompute_scale_report():
    result = verify(ARCHIVE)
    assert result == json.loads((ARCHIVE / "summary.json").read_bytes())
    assert len(list(ARCHIVE.glob("*.json.gz"))) == 66
    for grid, rows in result.items():
        assert ("PPO6" in rows["stress"]) == (grid == "36")
        for policy, total in rows["stress"].items():
            assert 0 <= total["compliant"] <= total["survived"] <= total["episodes"] == 4
            if policy in ("PPO6", "Ranker6"):
                assert total["inferences"] > 0
            for field, value in total.items():
                assert value == rows["mild"][policy][field] + rows["strong"][policy][field]


@pytest.mark.parametrize("fault", ["limits", "model", "power", "truncated", "negative", "topology"])
def test_bad_trace(fault):
    row = read(ARCHIVE, 36, 0, "strong", "PPO6")
    step = row["steps"][6]
    if fault == "limits":
        step["limits"] = row["limits"]
    elif fault == "model":
        step["inference"] = not step["inference"]
    elif fault == "power":
        step["state"]["gen_p"][0] = 100000
    elif fault == "truncated":
        row["steps"].pop()
    elif fault == "negative":
        step["state"]["rho"][0] = -1
    elif fault == "topology":
        step["state"]["topo_vect"].pop()
    with pytest.raises(ValueError):
        score(row)
