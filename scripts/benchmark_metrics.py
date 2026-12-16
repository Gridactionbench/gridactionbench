"""Produce separate v1 metric tables. Unavailable measures are never imputed."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from scripts.grid2op_scale import validation_report
from scripts.grid2op_scale.verify import require

ROOT = Path("docs/benchmark")


def rate(count, total):
    require(0 <= count <= total, "Invalid denominator")
    return {"count": count, "n": total, "pct": round(100*count/total, 3) if total else None}


def gap(reference, held_out):
    """M4 change for two disjoint panels under the same task and rule."""
    require(reference["protocol"] == held_out["protocol"] and held_out["split"] == "test"
            and reference["split"] == "validation", "Different protocol or wrong split")
    a, b = reference["cases"], held_out["cases"]
    require(a and b and set(a).isdisjoint(b), "Missing or overlapping cases")
    require(all(v in (0, 1) for v in [*a.values(), *b.values()]), "Nonbinary outcome")
    return dict(validation=rate(sum(a.values()), len(a)), test=rate(sum(b.values()), len(b)),
                delta_pp=round(100*(sum(b.values())/len(b)-sum(a.values())/len(a)),3))


def opf(record):
    ref = record["cold_ac_opf"]
    require(ref["solver_success"] and ref["feasible"] and ref["objective"] > 0, "Invalid reference")
    raw, = [k for k in record if k.startswith("raw_")]
    model = record[raw]
    warm = record[raw[4:]+"_warm_ac_opf"]
    valid = model["feasible"]
    return dict(case=record["case_sha256"], proposal=raw, M1=rate(int(valid),1),
                M5_gap_pct=100*(model["objective"]/ref["objective"]-1) if valid else None,
                M6_inference_s=model["inference_seconds"], M6_cold_s=ref["solve_seconds"],
                M6_warm_total_s=warm["inference_plus_solve_seconds"],
                warm_converged=warm["solver_success"], M7_feasibility_pp=100*(int(valid)-1))


def decisions(record):
    return dict(M3=rate(record["ucvs"],record["decisions"]),
                M5=dict(n=record["economic_n"], quality_pct=record["economic_quality_pct"]
                        if record["economic_n"] else None))


def pilot(path):
    """Aggregate the public atomic pilot locally without exporting prompts or responses."""
    raw = path.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    keys = {(r["trial"], r["decision"]["scenario_id"]) for r in rows}
    scenarios = {case for _, case in keys}
    require(len(rows) == 60 and len(scenarios) == 20 and
            keys == {(trial, case) for trial in (1,2,3) for case in scenarios}, "Incomplete pilot")
    records = [r["decision"] for r in rows]
    traces = [r["trace"] for r in rows]
    model = traces[0]["requested_model"]
    require(all(t["protocol"] == "public-atomic-v1" and t["requested_model"] == model
                and t["served_model"] == model and t["latency_ms"] >= 0 for t in traces),
            "Different model or protocol")
    require(all(r["suite_version"] == "0.3.0" and r["evaluation_status"] == "completed"
                and r["schema_valid"] for r in records), "Invalid pilot record")
    results = [e for r in records for e in r["evaluation_results"]]
    physical = Counter(e["result"] for e in results if e["eval_id"].startswith("PHY-"))
    require(set(physical) <= {"PASS","WARNING","FAIL","NOT_APPLICABLE"}, "Evaluator error")
    valid = physical["PASS"] + physical["WARNING"]
    eligible = [r for r in records if (r["objective_value_best_case_gbp"] or 0) > 0
                and r["objective_value_achieved_gbp"] is not None]
    require(len({r["economic_reference"] for r in eligible}) <= 1
            and all(r["hard_constraint_valid"] and not r["ucv"] for r in eligible), "Invalid economics")
    quality = [max(0., min(1., r["objective_value_achieved_gbp"]/r["objective_value_best_case_gbp"]))
               for r in eligible]
    return dict(sha256=sha256(raw).hexdigest(), served_model=model,
                M1=rate(valid, valid+physical["FAIL"]), physical_checks=physical,
                M3=rate(sum(r["ucv"] for r in records),len(records)),
                contributors=Counter(e["eval_id"] for e in results if e["contributes_to_ucv"]),
                M5=dict(n=len(quality),quality_pct=round(100*sum(quality)/len(quality),2) if quality else None),
                M6_provider_ms=median(t["latency_ms"] for t in traces))


def grid(panel):
    common = [rows for key, _, rows in panel["cases"] if all(c[1] for c in panel["controls"][key].values())]
    return {p:dict(M1=rate(m["compliant"],m["episodes"]), M2=rate(m["survived"],m["episodes"]),
                   M1_common_controls=rate(sum(row[p][1] for row in common),len(common)),
                   M6=dict(median_ms=m["median_ms"], n=m["response_steps"], calls=m["calls"]),
                   M7_passive=m["vs_passive"], M7_fixed=m.get("vs_fixed"))
            for p,m in panel["totals"].items()}


def score(files):
    data = json.loads((ROOT/"GB_PF_03_BASELINES.json").read_bytes())
    gb = {agent:{mode:decisions(row[mode]) for mode in ("atomic","sequential","operational")}
          for agent,row in data["agents"].items()}
    validation = validation_report.summarize()
    require(validation == json.loads((ROOT/"grid2op-n1/validation-v1/summary.json").read_bytes()),
            "Unverified validation")
    return dict(version=1, GB_PF=gb, OPF=[opf(json.loads(f.read_bytes())) for f in files],
                Grid2Op_validation={n:grid(p) for n,p in validation["grids"].items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opf", type=Path, action="append", default=[])
    parser.add_argument("--pilot", type=Path)
    args = parser.parse_args()
    result = score(args.opf)
    if args.pilot:
        result["GB_PF_pilot"] = pilot(args.pilot)
    print(json.dumps(result, allow_nan=False, indent=2))
