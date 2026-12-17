"""Separate schema-constrained public experiment. Offline audit by default."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from threading import Lock

from scripts import openrouter_public as base
from scripts.openrouter_public import p
from scripts.openrouter_summary import summarise

PILOT = Path("runs/openrouter-structured-v1")
ROOT = Path("runs/openrouter-structured-v2")
PROTOCOL = "public-atomic-structured-v2"
ROUTES = {**base.ROUTES, "anthropic": ("anthropic/claude-fable-5.2-20261109", "anthropic",
                                     "Anthropic", 8, 40)}
ALIASES = {**base.ALIASES, "anthropic": "anthropic/claude-fable-5.2"}
FIELDS = {
    "action": dict(type="string", enum=["IDLE", "SET_GENERATION", "ESCALATE"]),
    "bus_id": dict(anyOf=[dict(type="integer"), dict(type="null")], description="Null unless SET_GENERATION"),
    "mw": dict(anyOf=[dict(type="number"), dict(type="null")], description="Null unless SET_GENERATION"),
    "reason_code": dict(anyOf=[dict(type="string", enum=[r.value for r in p.ReasonCode]), dict(type="null")],
                        description="Null unless ESCALATE"),
}
FORMAT = dict(type="json_schema", json_schema=dict(name="grid_action", strict=True,
              schema=dict(type="object", properties=FIELDS, required=list(FIELDS),
                          additionalProperties=False)))
DIGEST = sha256(json.dumps(FORMAT, sort_keys=True).encode()).hexdigest()


class Budget:
    def __init__(self, spent):
        self.lock = Lock()
        self.used = spent

    def adjust(self, amount):
        with self.lock:
            if self.used + amount > base.CAP:
                raise ValueError("Cumulative budget stop")
            self.used += amount


def verify(profile, trial, case, row):
    t, d = row["trace"], row["decision"]
    digest = sha256(p.prompt_for(case.build_observation()).encode()).hexdigest()
    if (row["trial"] != trial or d["scenario_id"] != case.scenario_id or
            t["protocol"] != PROTOCOL or t["schema_sha256"] != DIGEST or
            t["requested_model"] != ROUTES[profile][0] or t["endpoint"] != ROUTES[profile][1]
            or t["prompt_sha256"] != digest or t["max_output_tokens"] != 4096
            or not t.get("generation_id") or d["suite_version"] != "0.3.0"):
        raise ValueError("Trace mismatch")
    return base.charge(profile, t, routes=ROUTES, aliases=ALIASES)


def execute(profile, trial, case, path, key, budget, sim):
    prompt = p.prompt_for(case.build_observation())
    _, reserve = base.request(profile, prompt, routes=ROUTES, response_format=FORMAT)
    budget.adjust(reserve)
    agent = base.agent_for(profile, key, routes=ROUTES, response_format=FORMAT)
    agent.deployment.update(protocol=PROTOCOL, schema_sha256=DIGEST)
    with path.open("x", encoding="utf8") as out:
        record = p.run_single_step(case, agent, p.DT_HOURS,
                    run_id=f"{PROTOCOL}-{profile}-{trial}", simulator=sim)
        row = dict(trial=trial, trace=agent.trace, decision=record.model_dump(mode="json"))
        json.dump(row, out)
    print(profile, trial, case.scenario_id, agent.trace.get("failure") or record.evaluation_status,
          agent.trace.get("upstream"), flush=True)
    cost = verify(profile, trial, case, row)
    budget.adjust(cost - reserve)
    return row


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sample", action="store_true")
    mode.add_argument("--full", action="store_true")
    args = parser.parse_args()
    cases = base.cases()
    originals = list(base.ROOT.glob("*-GB-PF-*.json"))
    if len(originals) != 240:
        raise ValueError("Missing original records")
    previous = sum(base.charge(f.name.split("-")[0], json.loads(f.read_bytes())["trace"])
                   for f in originals)
    for path in PILOT.glob("*-GB-PF-*.json"):
        trace = json.loads(path.read_bytes())["trace"]
        previous += (Decimal("0.25") if trace.get("failure") == "http_400"
                     else verify_cost(dict(trace=trace)))
    budget = Budget(previous)
    results = {name: [] for name in ROUTES}
    pending = {name: [] for name in ROUTES}
    for name in ROUTES:
        for trial in range(1, 4):
            for case in cases:
                path = ROOT / f"{name}-{trial}-{case.scenario_id}.json"
                if path.exists():
                    row = json.loads(path.read_bytes())
                    budget.adjust(verify(name, trial, case, row))
                    results[name].append(row)
                elif args.full or (args.sample and trial == 1 and case is cases[0]):
                    pending[name].append((trial, case, path))
    if any(pending.values()):
        ROOT.mkdir(exist_ok=True)
        key, = [v.partition("=")[2].strip().strip(chr(34)+chr(39)) for v in
                Path(".env").read_text(encoding="utf-8-sig").splitlines()
                if v.partition("=")[0].strip() == "OPENROUTER_API_KEY"]
        if not key.startswith("sk-or-"):
            raise ValueError("Key format")
        sims = {name: p.resolve("pandapower") for name in ROUTES}

        def worker(name):
            for trial, case, path in pending[name]:
                results[name].append(execute(name, trial, case, path, key, budget, sims[name]))

        with ThreadPoolExecutor(max_workers=len(ROUTES)) as pool:
            list(pool.map(worker, ROUTES))
    ids = [r["trace"]["generation_id"] for rows in results.values() for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate generation")
    print("Attempts", len(ids), "Supplement USD", budget.used - previous, "Budget used incl. reserves USD", budget.used)
    if len(ids) == 300:
        report = {name: dict(**summarise(rows), usd=str(sum(verify_cost(r) for r in rows)))
                  for name, rows in results.items()}
        output = json.dumps(report, indent=2)
        (ROOT / "summary.json").write_text(output, encoding="utf8")
        print(output)


def verify_cost(row):
    return Decimal(str(row["trace"]["usage"]["cost"]))


if __name__ == "__main__":
    main()
