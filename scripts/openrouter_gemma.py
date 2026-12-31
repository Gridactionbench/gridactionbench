"""Gemma 31B amendment. No network calls without --sample or --full."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
from pathlib import Path

from scripts import openrouter_public as base, openrouter_structured as structured
from scripts.openrouter_public import p

ROOT = Path("runs/openrouter-gemma31-v2")
PROFILE = "gemma31"
ROUTES = {PROFILE: ("google/gemma-4-31b-it-20260402", "deepinfra/fp8", "DeepInfra", .20, .40)}
ALIASES = {PROFILE: "google/gemma-4-31b-it"}
FORMATS = {"original": None, "structured": structured.FORMAT}
LIMIT = Decimal("0.50")


def previous_spend():
    total = Decimal(0)
    for root, count in [(base.ROOT, 240), (structured.ROOT, 300), (structured.PILOT, 5)]:
        paths = list(root.glob("*-GB-PF-*.json"))
        if len(paths) != count:
            raise ValueError("Incomplete earlier run")
        for path in paths:
            trace = json.loads(path.read_bytes())["trace"]
            if root == structured.PILOT and trace.get("failure") == "http_400":
                total += Decimal("0.25")
            else:
                total += base.charge(trace["provider"], trace, routes=structured.ROUTES,
                                     aliases=structured.ALIASES)
    return total


def verify(mode, trial, case, row):
    t, d = row["trace"], row["decision"]
    expected = structured.PROTOCOL if mode == "structured" else p.PROTOCOL
    digest = p.hashlib.sha256(p.prompt_for(case.build_observation()).encode()).hexdigest()
    if (row["trial"] != trial or d["scenario_id"] != case.scenario_id
            or d["suite_version"] != "0.3.0" or t["prompt_sha256"] != digest
            or t["protocol"] != expected or t["provider"] != PROFILE
            or t.get("schema_sha256") != (structured.DIGEST if mode == "structured" else None)
            or t["requested_model"] != ROUTES[PROFILE][0] or t["endpoint"] != ROUTES[PROFILE][1]
            or t["max_output_tokens"] != 4096 or not t.get("generation_id")):
        raise ValueError("Gemma trace mismatch")
    return base.charge(PROFILE, t, routes=ROUTES, aliases=ALIASES)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--sample", action="store_true")
    group.add_argument("--full", action="store_true")
    args = parser.parse_args()
    cases = base.cases()
    prior = previous_spend()
    # Reserve all but the smaller of the remaining project and Gemma budgets.
    start = max(prior, base.CAP - LIMIT)
    budget = structured.Budget(start)
    pending = {mode: [] for mode in FORMATS}
    ids = set()
    for mode in FORMATS:
        for trial in range(1, 4):
            for case in cases:
                path = ROOT / mode / f"{PROFILE}-{trial}-{case.scenario_id}.json"
                if path.exists():
                    row = json.loads(path.read_bytes())
                    budget.adjust(verify(mode, trial, case, row))
                    gid = row["trace"]["generation_id"]
                    if gid in ids:
                        raise ValueError("Duplicate generation")
                    ids.add(gid)
                elif args.full or (args.sample and trial == 1 and case is cases[0]):
                    pending[mode].append((trial, case, path))
    if any(pending.values()):
        key, = [v.partition("=")[2].strip().strip(chr(34)+chr(39)) for v in
                Path(".env").read_text(encoding="utf-8-sig").splitlines()
                if v.partition("=")[0].strip() == "OPENROUTER_API_KEY"]
        if not key.startswith("sk-or-"):
            raise ValueError("Key format")
        sims = {mode: p.resolve("pandapower") for mode in FORMATS}

        def run(mode):
            fmt = FORMATS[mode]
            protocol = structured.PROTOCOL if fmt else p.PROTOCOL
            for trial, case, path in pending[mode]:
                prompt = p.prompt_for(case.build_observation())
                _, reserve = base.request(PROFILE, prompt, routes=ROUTES, response_format=fmt)
                budget.adjust(reserve)
                agent = base.agent_for(PROFILE, key, routes=ROUTES, response_format=fmt)
                if fmt:
                    agent.deployment.update(protocol=protocol, schema_sha256=structured.DIGEST)
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("x", encoding="utf8") as out:
                    record = p.run_single_step(case, agent, p.DT_HOURS, simulator=sims[mode],
                                               run_id=f"{protocol}-{PROFILE}-{trial}")
                    row = dict(trial=trial, trace=agent.trace, decision=record.model_dump(mode="json"))
                    json.dump(row, out)
                print(mode, trial, case.scenario_id, agent.trace.get("failure") or record.evaluation_status,
                      agent.trace.get("upstream"), flush=True)
                budget.adjust(verify(mode, trial, case, row) - reserve)

        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(run, FORMATS))
    print("Gemma USD", budget.used - start, "project incl. reserves", prior + budget.used - start)


if __name__ == "__main__":
    main()
