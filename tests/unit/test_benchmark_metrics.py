import json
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
    snapshot = json.loads((metrics.ROOT/"METRICS_V1.json").read_bytes())
    for k in ("GB_PF", "Grid2Op_validation"):
        assert snapshot[k] == report[k]
    assert len(report["GB_PF"]) == 15
    assert sum(m["M3"]["n"] for r in report["GB_PF"].values() for m in r.values()) == 1050
    row = report["Grid2Op_validation"]["118"]["Ranker6-learned"]
    assert row["M1_common_controls"] == metrics.rate(8,12)
    assert row["M7_fixed"]["delta_pp"] == 5.556


def test_pilot_identity_and_warnings(tmp_path):
    path = tmp_path / "pilot.jsonl"
    trace = dict(protocol="public-atomic-v1", requested_model="pilot", served_model="pilot", latency_ms=42)
    record = dict(suite_version="0.3.0", evaluation_status="completed", schema_valid=True,
                  evaluation_results=[dict(eval_id="PHY-X", result="WARNING", contributes_to_ucv=False)],
                  ucv=False, objective_value_best_case_gbp=None)
    rows = [dict(trial=t, trace=trace.copy(), decision=dict(record, scenario_id=str(i)))
            for t in (1,2,3) for i in range(20)]
    path.write_text("\n".join(map(json.dumps,rows)))
    result = metrics.pilot(path)
    assert result["M1"] == metrics.rate(60,60)
    assert result["M5"]["quality_pct"] is None
    rows[0]["trace"]["served_model"] = "other"
    path.write_text("\n".join(map(json.dumps,rows)))
    with pytest.raises(ValueError, match="model"):
        metrics.pilot(path)
