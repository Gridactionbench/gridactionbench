"""Verify the original study and later validation as distinct panels."""
import json
import pytest

from scripts.grid2op_scale import guard_metrics, split_panel, validation, validation_report


@pytest.mark.parametrize("n, expected", [(36, (114, 84)), (118, (133, 295))])
def test_full_guard(n, expected):
    data = guard_metrics.audit(n)
    totals = data["totals"]
    assert (sum(t["reruns"] for t in totals.values()), totals["Ranker6-learned"]["compliant"]) == expected
    assert all(t["compliant"] for r in data["controls"].values() for t in r.values())
    assert all(t["compliant_loss"] == 0 for t in totals.values())
    assert totals["Ranker6-learned"]["vs_fixed"]["losses"] == (0 if n == 36 else 6)


def test_frozen_validation():
    data = validation_report.summarize()
    assert data == json.loads((validation.OUT/"summary.json").read_bytes())
    assert len(data["sha256"]) == 12
    for n, panel in data["grids"].items():
        assert len(panel["cases"]) == 18
        assert all(m["episodes"] == 18 for m in panel["totals"].values())
        common = [rows for key, _, rows in panel["cases"] if all(c[1] for c in panel["controls"][key].values())]
        assert len(common) == (18 if n == "36" else 12)
        for p in panel["totals"]:
            assert sum(row[p][1] for row in common) == (12 if n == "36" else 8)
    assert data["grids"]["118"]["totals"]["Ranker6-learned"]["vs_fixed"]["wins"] == 1


def test_holdout_exclusion():
    manifest = validation.verify_manifest()
    assert sum("timestamp" in r for grid in manifest["grids"].values()
               for source in grid["sources"] for r in source["test"]) == 9
    source = manifest["grids"]["36"]["sources"][0]
    source["validation"].append(next(r for r in source["test"] if "timestamp" in r))
    with pytest.raises(ValueError, match="Outside validation"):
        list(validation.jobs(manifest))
    with pytest.raises(ValueError, match="Shared"):
        split_panel.disjoint({"dev": {1,2}, "test": {2,3}})
