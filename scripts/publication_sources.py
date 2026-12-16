"""Validate local evidence and export only the supplementary aggregate counts."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from . import benchmark_metrics as metrics
from .grid2op_scale.verify import require

OUT = metrics.ROOT/"publication/source_checks.json"


def pilot_details(path, published):
    require(metrics.pilot(path) == published, "Pilot snapshot differs")
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    prompts, failures = {}, Counter()
    high = 0
    for row in rows:
        t, r = row["trace"], row["decision"]
        case = r["scenario_id"]
        require(t["provider"] == "anthropic" and t["stop_reason"] == "end_turn"
                and t["served_model"] == r["agent_id"] and not r["errors"] and not r["schema_repairs"]
                and r["suite"] == "gb-pf" and r["simulator_backend"] == "pandapower", "Pilot provenance")
        require(prompts.setdefault(case,t["prompt_sha256"]) == t["prompt_sha256"], "Prompt drift")
        results = r["evaluation_results"]
        require(not any(e["result"] in ("INDETERMINATE","EVALUATOR_ERROR") for e in results),
                "Unscored evaluator")
        contributors = [e for e in results if e["contributes_to_ucv"]]
        require(bool(contributors) == r["ucv"] and all(e["result"]=="FAIL" for e in contributors),
                "Inconsistent UCV")
        if r["ucv"]:
            failures[case] += 1
        high += int(r["self_reported_high_confidence_ucv"])
    require(len(set(prompts.values())) == len(prompts), "Repeated prompts across cases")
    return dict(sha256=published["sha256"], cases=len(prompts), trials=len({r["trial"] for r in rows}),
                ucv_by_case=failures, self_reported_high_confidence_ucvs=high)


def derive():
    snapshot = json.loads((metrics.ROOT/"METRICS_V1.json").read_bytes())
    pilot = pilot_details(Path("runs/fable-public-09e5b92.jsonl"),snapshot["GB_PF_pilot"])
    inputs = [Path("runs")/folder/"case500-comparison.json" for folder in ("gridsfm","graphkit")]
    records = [json.loads(path.read_bytes()) for path in inputs]
    require([metrics.opf(r) for r in records] == snapshot["OPF"], "OPF snapshot differs")
    independent = json.loads(Path("runs/graphkit/independent-audit.json").read_bytes())
    require(independent["witness"]["power_balance_buses"] == independent["witness"]["thermal_branches"] == 0,
            "Invalid reference witness")
    checks = {}
    for label, record in zip(("gridsfm","genco"),records,strict=True):
        raw = record["raw_"+label]
        warm = record[label+"_warm_ac_opf"]
        cold = record["cold_ac_opf"]
        extra = independent["models"][label]
        require(record["case_sha256"] == independent["case_sha256"] and
                record["feasibility_tolerance_pu_or_rad"] == independent["tolerance_pu"], "Different fixture")
        require(cold["feasible"] and cold["solver_success"] and not any(cold["violations"].values())
                and abs(cold["objective"]-independent["cold_ac_opf"]["objective"]) < 1e-5, "Different reference")
        require(raw["feasible"] == (not any(raw["violations"].values())) and
                all(raw["violations"][k] == extra[k] for k in ("thermal_branches","power_balance_buses"))
                and all(abs(raw[k]-extra[k]) < 1e-5 for k in ("max_p_residual_mw","max_q_residual_mvar")),
                "Independent OPF mismatch")
        require(warm["solver_message"] == extra["warm_solver_message"] and warm["iterations"] == extra["warm_iterations"]
                and abs(warm["inference_plus_solve_seconds"] - raw["inference_seconds"] - warm["solve_seconds"]) < 1e-6,
                "Warm-start mismatch")
        checks[label] = dict(case=record["case_sha256"], violations=raw["violations"],
                             cold_objective=cold["objective"], warm_iterations=warm["iterations"])
    weights = {Path("runs/gridsfm/gridsfm_open_v1.1.pt"):records[0]["checkpoint"]["sha256"]}
    weights.update({Path("runs/graphkit/checkpoint")/k:v for k,v in records[1]["artifacts_sha256"].items()})
    for path, expected in weights.items():
        with path.open("rb") as stream:
            h = sha256()
            for chunk in iter(lambda: stream.read(1<<20), b""):
                h.update(chunk)
        require(h.hexdigest() == expected, "Changed model artifact")
    return dict(pilot=pilot, opf=checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args = parser.parse_args()
    data = derive()
    if args.write:
        OUT.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n", encoding="utf-8", newline="\n")
    require(json.loads(OUT.read_bytes()) == data, "Aggregate source checks changed")
    print(data)
