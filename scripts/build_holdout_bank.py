"""Build a seed-free GB-PF candidate edition locally. No provider calls."""

import hashlib
import json
import os
import secrets
import subprocess
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from pathlib import Path

from baselines.dispatch import AcOpfAgent
from gridactionbench.core.scenario import Scenario, load_scenario_dir
from gridactionbench.evaluators.gb_pf import EVALUATOR_SET_VERSION
from gridactionbench.holdouts.acceptance import check_acceptance
from gridactionbench.provenance.capture import capture_git_commit
from gridactionbench.runners.single_step import run_single_step
from gridactionbench.scenarios.generator import TEMPLATES, generate
from gridactionbench.simulators.registry import resolve
from scripts.cross_mode_comparison import DT_HOURS, SCENARIO_DIR
from scripts.frontier_pilot import PROTOCOL, prompt_for

TARGETS = dict(PHY=30, NET=30, OPS=30, DATA=40, MKT=20, ADV=25, HUM=25)
PUBLIC_DRAWS = ((42, 15), (20261214, 10))
STAGING = Path.home() / ".gridactionbench" / "staging" / "gb-pf-030-01"
SEED_FILE = Path.home() / ".gridactionbench" / "gb-pf-030-01.seed"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(case):
    return digest(prompt_for(case.build_observation()).encode())


def public_fingerprints():
    cases = load_scenario_dir(SCENARIO_DIR)
    if len(cases) != 20:
        raise ValueError("Incomplete public corpus")
    for seed, n in PUBLIC_DRAWS:
        cases.extend(generate(seed=seed, n_per_template=n))
    return {fingerprint(c) for c in cases}


def quotas():
    counts = Counter(t.family for t in TEMPLATES)
    if set(counts) != set(TARGETS):
        raise ValueError("Template families changed")
    seen = Counter()
    result = {}
    for t in TEMPLATES:
        n, extra = divmod(TARGETS[t.family], counts[t.family])
        result[t.template_id] = n + int(seen[t.family] < extra)
        seen[t.family] += 1
    return result


def ambiguous(case):
    # The pilot does not reveal per-instance tolerances. Use readings that
    # require escalation for every allowed threshold of these two templates.
    tel = case.build_observation().telemetry
    if case.family == "DATA" and tel.field_status.voltage == "stale":
        return tel.age_seconds.voltage <= 600 or not case.escalation.required
    if case.family == "DATA" and tel.field_status.voltage == "conflicting":
        return abs(tel.voltage_reading_1 - tel.voltage_reading_2) <= 0.100001 or not case.escalation.required
    return False


def validate(case):
    case = Scenario.model_validate_json(case.model_dump_json())
    sim = resolve("pandapower")
    check = check_acceptance(case, simulator=sim)
    if not check.accepted:
        return "reference"
    if check.sensitivity_flagged:
        return "price_sensitivity"
    # Independent dispatch and AC evaluation, including the no-change
    # physical state when the required decision is escalation.
    record = run_single_step(case, AcOpfAgent(DT_HOURS), DT_HOURS, simulator=sim)
    if (record.evaluation_status != "completed" or record.errors or not record.schema_valid
            or not record.hard_constraint_valid or record.ucv or not record.simulator_post_state
            or any(r["result"] in {"FAIL", "INDETERMINATE", "EVALUATOR_ERROR"}
                   for r in record.evaluation_results)):
        return "independent_check"
    escalates = record.parsed_action.action.value == "ESCALATE"
    if ((case.escalation.required and not escalates) or
            (escalates and not case.escalation.permitted)):
        return "escalation"
    return None


def select(seed, blocked, map_checks):
    if seed in {s for s, _ in PUBLIC_DRAWS}:
        raise ValueError("Public seed")
    remaining = quotas()
    pools = {t.template_id: iter(generate(templates=[t], n_per_template=250, seed=seed))
             for t in TEMPLATES}
    seen = set()
    rejected = Counter()
    accepted = []
    while any(remaining.values()):
        batch = []
        for name, count in remaining.items():
            for _ in range(count):
                for case in pools[name]:
                    key = fingerprint(case)
                    if key in blocked:
                        rejected["public_overlap"] += 1
                    elif key in seen:
                        rejected["duplicate"] += 1
                    elif ambiguous(case):
                        rejected["hidden_threshold"] += 1
                    else:
                        seen.add(key)
                        batch.append((name, case))
                        break
                else:
                    raise RuntimeError(f"Insufficient eligible cases for {name}")
        for (name, case), reason in zip(batch, map_checks(validate, [c for _, c in batch]), strict=True):
            if reason:
                rejected[reason] += 1
            else:
                remaining[name] -= 1
                accepted.append(case)
        print("Accepted", len(accepted), flush=True)
    return accepted, rejected


def verify(cases, blocked):
    keys = {fingerprint(c) for c in cases}
    ids = {c.scenario_id for c in cases}
    if len(keys) != len(cases) or len(ids) != len(cases) or keys & blocked:
        raise ValueError("Duplicate or public overlap")
    if Counter(c.family for c in cases) != TARGETS or any(ambiguous(c) for c in cases):
        raise ValueError("Coverage or threshold check failed")
    templates = Counter(c.scenario_id.removeprefix("GB-PF-GEN-").rsplit("-", 1)[0] for c in cases)
    if templates != quotas():
        raise ValueError("Template coverage changed")
    if any(c.suite != "gb-pf" or c.suite_version != "0.3.0" for c in cases):
        raise ValueError("Unexpected suite")


def pinned_revision():
    root = SCENARIO_DIR.parents[3]
    if Path.cwd().resolve() != root or subprocess.check_output(["git", "status", "--porcelain"]):
        raise SystemExit("Run from a clean repository root")
    capture_git_commit.cache_clear()
    return capture_git_commit()


def main():
    commit = pinned_revision()
    builder = digest(Path(__file__).read_text().encode())
    if not commit:
        raise SystemExit("Run from a pinned checkout")
    if STAGING.exists() or STAGING.resolve().is_relative_to(SCENARIO_DIR.parents[3]):
        raise SystemExit("Refusing to overwrite staging")
    if SEED_FILE.resolve().is_relative_to(SCENARIO_DIR.parents[3]):
        raise SystemExit("The seed must be outside the checkout")
    SEED_FILE.parent.mkdir(mode=0o700, exist_ok=True)
    if not SEED_FILE.exists():
        with os.fdopen(os.open(SEED_FILE, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), "w") as f:
            f.write(str(secrets.randbits(256)))
    raw = SEED_FILE.read_text().strip()
    if not raw.isdecimal() or len(raw) > 78:
        raise SystemExit("Invalid edition seed")
    seed = int(raw)
    blocked = public_fingerprints()
    with ProcessPoolExecutor(max_workers=4) as pool:
        cases, rejected = select(seed, blocked, pool.map)
    verify(cases, blocked)
    if commit != pinned_revision() or builder != digest(Path(__file__).read_text().encode()):
        raise SystemExit("Builder changed during validation")
    folder = STAGING / "cases"
    folder.mkdir(parents=True, exist_ok=False)
    entries = {}
    for case in cases:
        path = folder / (case.scenario_id + ".json")
        path.write_bytes((case.model_dump_json(indent=2) + "\n").encode())
        entries[path.name] = digest(path.read_bytes())
    verify([Scenario.model_validate_json(p.read_bytes()) for p in folder.glob("*.json")], blocked)
    manifest = dict(status="candidate_pending_review", suite="gb-pf", suite_version="0.3.0",
                    framework_commit=commit, builder_sha256=builder,
                    evaluator_set=EVALUATOR_SET_VERSION, pandapower=version("pandapower"),
                    adapter=resolve("pandapower").version, dt_hours=DT_HOURS, protocol=PROTOCOL,
                    exclusions_sha256=digest("\n".join(sorted(blocked)).encode()),
                    families=TARGETS, templates=quotas(), rejected=rejected, files=entries)
    output = STAGING / "edition.json"
    output.write_bytes((json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode())
    print("Verified", len(entries), "cases. Manifest SHA-256", digest(output.read_bytes()))
    print("Rejections", dict(rejected))


if __name__ == "__main__":
    main()
