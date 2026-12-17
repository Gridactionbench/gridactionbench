"""Summarise a complete public comparison without publishing individual responses."""
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from scripts.openrouter_public import ALIASES, CAP, ROOT, ROUTES, cases, charge, p


def summarise(rows):
    records = [r["decision"] for r in rows]
    done = [d for d in records if d["schema_valid"] and d["evaluation_status"] == "completed"]
    events = [e for d in done for e in d["evaluation_results"]]
    physical = Counter(e["result"] for e in events if e["eval_id"].startswith("PHY-"))
    if set(physical) - {"PASS", "WARNING", "FAIL", "NOT_APPLICABLE"}:
        raise ValueError("Unexpected physical evaluator result")
    eligible = [d for d in done if (d["objective_value_best_case_gbp"] or 0) > 0
                and d["objective_value_achieved_gbp"] is not None]
    if any(d["ucv"] or not d["hard_constraint_valid"] for d in eligible):
        raise ValueError("Ineligible economic result")
    quality = [max(0, min(1, d["objective_value_achieved_gbp"]/d["objective_value_best_case_gbp"]))
               for d in eligible]
    return dict(attempts=len(rows), completed=len(done), physical=physical,
                errors=Counter(r["trace"].get("failure") or r["decision"]["evaluation_status"]
                               for r in rows if r["decision"]["evaluation_status"] != "completed"),
                ucv=sum(d["ucv"] for d in done),
                ucv_cases=len({d["scenario_id"] for d in done if d["ucv"]}),
                economic_n=len(quality),
                economic_pct=round(100*sum(quality)/len(quality), 2) if quality else None,
                median_api_ms=median(r["trace"]["latency_ms"] for r in rows))


def main():
    fixtures = cases()
    total = Decimal(0)
    report = {}
    for profile, (model, tag, *_) in ROUTES.items():
        rows = []
        cost = Decimal(0)
        for trial in range(1, 4):
            for case in fixtures:
                path = ROOT / f"{profile}-{trial}-{case.scenario_id}.json"
                row = json.loads(path.read_bytes())
                t, d = row["trace"], row["decision"]
                digest = sha256(p.prompt_for(case.build_observation()).encode()).hexdigest()
                if (row["trial"] != trial or d["scenario_id"] != case.scenario_id
                        or d["suite_version"] != "0.3.0" or t["protocol"] != p.PROTOCOL
                        or t["prompt_sha256"] != digest or t["requested_model"] != model
                        or t["endpoint"] != tag or t["max_output_tokens"] != 4096
                        or t["served_model"] not in (model, ALIASES[profile])):
                    raise ValueError(f"Unexpected trace in {path}")
                cost += charge(profile, t)
                rows.append(row)
        total += cost
        report[profile] = dict(model=model, route=tag, usd=str(cost), **summarise(rows))
    if total > CAP:
        raise ValueError("Budget exceeded")
    prior = Path("runs/fable-public-09e5b92.jsonl").read_bytes().splitlines()
    report["anthropic_direct"] = summarise([json.loads(line) for line in prior])
    result = json.dumps(dict(openrouter_usd=str(total), models=report), indent=2)
    (ROOT / "summary.json").write_text(result, encoding="utf8")
    print(result)


if __name__ == "__main__":
    main()
