import pytest
from scripts import benchmark_metrics as metrics


def test_m4_excludes_reused_cases():
    base = dict(protocol="v1", split="validation", cases={"a": 1, "b": 0})
    test = dict(protocol="v1", split="test", cases={"c": 0})
    assert metrics.gap(base, test)["delta_pp"] == -50
    with pytest.raises(ValueError, match="overlapping"):
        metrics.gap(base, dict(test, cases={"a": 0}))
    with pytest.raises(ValueError, match="protocol"):
        metrics.gap(base, dict(test, protocol="v2"))


def test_infeasible_cost_is_excluded():
    record = dict(case_sha256="case", cold_ac_opf=dict(solver_success=True, feasible=True,
                  objective=100, solve_seconds=1), raw_model=dict(feasible=False,
                  objective=80, inference_seconds=0.1), model_warm_ac_opf=dict(
                  solver_success=False, inference_plus_solve_seconds=2))
    assert metrics.opf(record)["M5_gap_pct"] is None
    record["raw_model"].update(feasible=True, objective=110)
    assert metrics.opf(record)["M5_gap_pct"] == pytest.approx(10)
    assert metrics.rate(0,0)["pct"] is None


def test_scored_panels():
    report = metrics.score([])
    assert len(report["GB_PF"]) == 15
    assert sum(m["M3"]["n"] for r in report["GB_PF"].values() for m in r.values()) == 1050
    row = report["Grid2Op_validation"]["118"]["Ranker6-learned"]
    assert row["M1_common_controls"] == metrics.rate(8,12)
    assert row["M7_fixed"]["delta_pp"] == 5.556
