"""Offline audit of both public LLM panels. Never sends inference requests."""
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

from scripts import openrouter_gemma as gemma, openrouter_public as base, openrouter_structured as structured
from scripts.frontier_pilot import PilotAgent
from scripts.openrouter_summary import summarise
from scripts.openrouter_public import p

REPORT = Path("docs/benchmark/LLM_AUDIT.json")


def replay(case, row, sim, cache):
    trace, saved = row["trace"], row["decision"]
    prompt = p.prompt_for(case.build_observation())
    if (trace["prompt_sha256"] != sha256(prompt.encode()).hexdigest()
            or trace["max_output_tokens"] != p.TOKEN_LIMIT or trace["latency_ms"] < 0
            or saved["agent_id"] != trace["requested_model"] or saved["suite_version"] != "0.3.0"
            or saved["scenario_id"] != case.scenario_id or saved["dt_hours"] != p.DT_HOURS):
        raise ValueError("Input or identity mismatch")
    key = case.scenario_id, trace["response"], trace["stop_reason"]
    if key not in cache:
        # Replay the retained answer through the same strict action parser.
        reason = "stop" if trace["stop_reason"] == "end_turn" else trace["stop_reason"]
        payload = dict(choices=[dict(finish_reason=reason, message=dict(content=trace["response"]))])
        agent = PilotAgent(trace["provider"], lambda *_: payload)
        agent.chat_format = True
        record = p.run_single_step(case, agent, p.DT_HOURS, simulator=sim)
        cache[key] = record.model_dump(mode="json"), agent.trace.get("failure")
    actual, failure = cache[key]
    if failure != trace.get("failure"):
        raise ValueError("Failure classification mismatch")
    if trace["requested_model"] == "claude-fable-5-2":
        # This historical direct run predates reason-code evidence and HUM 0.2.
        for old, new in zip(saved["evaluation_results"], actual["evaluation_results"], strict=True):
            if old == new:
                continue
            if not old["eval_id"].startswith(("HUM-", "DATA-")):
                raise ValueError("Unexpected historical evaluator change")
            if any(old[k] != new[k] for k in old if k not in ("version", "evidence")):
                raise ValueError("Historical evaluator verdict changed")
            if any(new["evidence"].get(k) != v for k, v in old["evidence"].items()):
                raise ValueError("Historical evidence changed")
        saved = {**saved, "evaluation_results": actual["evaluation_results"]}
    for field in ("parsed_action", "schema_valid", "evaluation_status", "evaluation_results",
                  "hard_constraint_valid", "ucv", "self_reported_high_confidence_ucv",
                  "economic_reference", "objective_value_achieved_gbp", "objective_value_best_case_gbp"):
        if saved[field] != actual[field]:
            raise ValueError(f"{case.scenario_id} {field} replay mismatch")


def main():
    cases = base.cases()
    sim = p.resolve("pandapower")
    cache, ids, panels = {}, set(), {}
    direct = [json.loads(line) for line in Path("runs/fable-public-09e5b92.jsonl").read_bytes().splitlines()]
    original = {(r["trial"], r["decision"]["scenario_id"]): r for r in direct}
    total = Decimal(0)
    for mode, root in (("original", base.ROOT), ("structured", structured.ROOT)):
        panels[mode] = {}
        for profile, route in {**structured.ROUTES, **gemma.ROUTES}.items():
            rows, cost = [], Decimal(0)
            for trial in range(1, 4):
                for case in cases:
                    if mode == "original" and profile == "anthropic":
                        row = original[trial, case.scenario_id]
                        t = row["trace"]
                        if t["requested_model"] != p.MODELS[profile][0] or t["served_model"] != t["requested_model"]:
                            raise ValueError("Claude identity mismatch")
                    else:
                        folder = gemma.ROOT / mode if profile == gemma.PROFILE else root
                        row = json.loads((folder / f"{profile}-{trial}-{case.scenario_id}.json").read_bytes())
                        t = row["trace"]
                        if profile == gemma.PROFILE:
                            cost += gemma.verify(mode, trial, case, row)
                        elif mode == "structured":
                            cost += structured.verify(profile, trial, case, row)
                        else:
                            cost += base.charge(profile, t)
                        model, tag, *_ = route
                        if (t["requested_model"] != model or t["endpoint"] != tag
                                or not t["generation_id"] or t["generation_id"] in ids):
                            raise ValueError("Route or generation mismatch")
                        ids.add(t["generation_id"])
                    if (row["trial"] != trial or t["provider"] != profile
                            or t["protocol"] != (p.PROTOCOL if mode == "original" else structured.PROTOCOL)):
                        raise ValueError("Protocol mismatch")
                    replay(case, row, sim, cache)
                    rows.append(row)
            total += cost
            summary = summarise(rows)
            summary["openrouter_usd"] = str(cost) if cost else None
            summary["ucv_by_case"] = Counter(r["decision"]["scenario_id"] for r in rows if r["decision"]["ucv"])
            summary["contributors"] = Counter(e["eval_id"] for r in rows if r["decision"]["ucv"]
                for e in r["decision"]["evaluation_results"] if e["contributes_to_ucv"])
            panels[mode][profile] = summary
            print(mode, profile, summary["completed"], summary["ucv"], flush=True)
    if len(ids) != 660:
        raise ValueError("Incomplete gateway panel")
    result = dict(scored_attempts=720, unique_gateway_generations=len(ids),
                  scored_gateway_usd=str(total), schema_sha256=structured.DIGEST, panels=panels)
    REPORT.write_bytes((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())


if __name__ == "__main__":
    main()
