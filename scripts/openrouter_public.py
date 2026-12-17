"""Run the frozen public atomic comparison. Offline unless --sample or --full."""
import argparse
import hashlib
import json
from decimal import Decimal
from pathlib import Path

from scripts import frontier_pilot as p

# Dated model, endpoint, returned provider, dollars per million input/output.
ROUTES = {
    "qwen4": ("qwen/qwen4-35b-a3b-20261203", "deepinfra/fp4", "DeepInfra", .06, .36),
    "deepseek": ("deepseek/deepseek-v4.1-flash-20261017", "deepinfra/fp8", "DeepInfra", .098, .294),
    "google": ("google/gemini-4-carbon-20261110", "google-ai-studio", "Google AI Studio", 4, 20),
    "openai": ("openai/gpt-6.3-astra-20261211", "openai", "OpenAI", 8, 40),
}
ALIASES = dict(qwen4="qwen/qwen4-35b-a3b", deepseek="deepseek/deepseek-v4.1-flash-1017",
               google="google/gemini-4-carbon", openai="openai/gpt-6.3-astra")
ROOT = Path("runs/openrouter-public-v1")
CAP = Decimal("10")


def request(profile, prompt, *, routes=ROUTES, response_format=None):
    model, tag, _, pin, pout = routes[profile]
    body = dict(model=model, messages=[dict(role="user", content=prompt)], stream=False,
                max_tokens=p.TOKEN_LIMIT, provider=dict(only=[tag], allow_fallbacks=False,
                require_parameters=True, max_price=dict(prompt=pin, completion=pout)))
    extra = 0
    if response_format is not None:
        body["response_format"] = response_format
        extra = len(json.dumps(response_format).encode())
    reserve = (Decimal(str(pin)) * (len(prompt.encode()) + 4096 + extra)
               + Decimal(str(pout)) * p.TOKEN_LIMIT) / 1_000_000
    return body, reserve


def agent_for(profile, key, *, routes=ROUTES, response_format=None):
    model, tag, *_ = routes[profile]
    agent = p.PilotAgent(profile, None, deployment=dict(gateway="openrouter", endpoint=tag,
                         requested_model=model, checkpoint=p.MODELS[profile][0]))
    agent.agent_id = model
    # All routes return chat completions, including Google and OpenAI.
    agent.chat_format = True

    def send(_, prompt):
        return p.post(p.HTTPSConnection("openrouter.ai", timeout=150), "/api/v1/chat/completions",
                      request(profile, prompt, routes=routes, response_format=response_format)[0],
                      {"Content-Type": "application/json",
                      "Authorization": "Bearer " + key})
    agent.transport = send
    return agent


def charge(profile, trace, *, routes=ROUTES, aliases=ALIASES):
    if trace.get("served_model") not in (routes[profile][0], aliases[profile]):
        raise ValueError("Unverified model")
    if trace.get("upstream") != routes[profile][2]:
        raise ValueError("Unverified provider")
    usage = trace.get("usage") or {}
    if not isinstance(usage.get("cost"), (float, int)) or isinstance(usage["cost"], bool):
        raise ValueError("Missing or invalid cost")
    cost = Decimal(str(usage["cost"]))
    if (not cost.is_finite() or cost < 0 or type(usage.get("prompt_tokens")) is not int
            or usage["prompt_tokens"] <= 0 or type(usage.get("completion_tokens")) is not int
            or usage["completion_tokens"] < 0):
        raise ValueError("Unverified usage")
    return cost


def cases():
    prior = [json.loads(line) for line in Path("runs/fable-public-09e5b92.jsonl").read_bytes().splitlines()]
    rows = sorted(p.load_scenario_dir(p.SCENARIO_DIR), key=lambda c: c.scenario_id[-3:])
    if len(rows) != 20 or len(prior) != 60 or p.TOKEN_LIMIT != 4096:
        raise ValueError("Unexpected protocol")
    for case in rows:
        digest = hashlib.sha256(p.prompt_for(case.build_observation()).encode()).hexdigest()
        matches = [r for r in prior if r["decision"]["scenario_id"] == case.scenario_id]
        if case.suite_version != "0.3.0" or len(matches) != 3 or any(
                r["trace"]["prompt_sha256"] != digest or r["trace"]["protocol"] != p.PROTOCOL
                for r in matches):
            raise ValueError("Claude prompt or protocol mismatch")
    return rows


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sample", action="store_true")
    mode.add_argument("--full", action="store_true")
    args = parser.parse_args()
    rows = cases()
    print("Verified 20 prompts against 60 Claude traces", flush=True)
    if not (args.sample or args.full):
        return
    key, = [v.split("=", 1)[1].strip().strip(chr(34)+chr(39)) for v in
            Path(".env").read_text(encoding="utf-8-sig").splitlines()
            if v.partition("=")[0].strip() == "OPENROUTER_API_KEY"]
    if not key.startswith("sk-or-"):
        raise SystemExit("Invalid key format")
    ROOT.mkdir(exist_ok=True)
    sim = p.resolve("pandapower")
    # Account for every existing call before filling any gaps in the run.
    used = sum((charge(path.name.split("-")[0], json.loads(path.read_bytes())["trace"])
                for path in ROOT.glob("*-GB-PF-*.json")), Decimal(0))
    if used > CAP:
        raise SystemExit("Budget stop")
    for trial in range(1, 4):
        for case in rows:
            for profile in ROUTES:
                path = ROOT / f"{profile}-{trial}-{case.scenario_id}.json"
                prompt = p.prompt_for(case.build_observation())
                _, reserve = request(profile, prompt)
                if path.exists():
                    row = json.loads(path.read_bytes())
                    if row["trace"]["prompt_sha256"] != hashlib.sha256(prompt.encode()).hexdigest():
                        raise SystemExit("Changed prompt")
                    continue
                if used + reserve > CAP:
                    raise SystemExit("Budget stop")
                agent = agent_for(profile, key)
                # Exclusive creation prevents replay after an interrupted billable call.
                with path.open("x", encoding="utf8") as out:
                    record = p.run_single_step(case, agent, p.DT_HOURS,
                        run_id=f"openrouter-public-v1-{profile}-{trial}", simulator=sim)
                    trace = agent.trace
                    json.dump(dict(trial=trial, trace=trace, decision=record.model_dump(mode="json")), out)
                print(trial, case.scenario_id, profile, record.evaluation_status, trace.get("failure"),
                      trace.get("served_model"), trace.get("upstream"), flush=True)
                used += charge(profile, trace)
                print("USD", used, flush=True)
            if args.sample:
                return


if __name__ == "__main__":
    main()
