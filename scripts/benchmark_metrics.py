"""Produce separate v1 metric tables. Unavailable measures are never imputed."""
import argparse
import json
from pathlib import Path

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
    print(json.dumps(score(parser.parse_args().opf), allow_nan=False, indent=2))
