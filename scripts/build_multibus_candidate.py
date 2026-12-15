"""Build and verify a private GB-PF 0.5 candidate using local AC solvers."""
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
from itertools import combinations, product
from pathlib import Path
import argparse
import json
import math
import random
import secrets
import subprocess

import yaml

from baselines.network_dispatch import _Circuit
from gridactionbench.core.economics import best_case_boundary_value_gbp
from gridactionbench.core.scenario import Oracle, Scenario, load_scenario, load_scenario_dir
from gridactionbench.evaluators.gb_pf import GB_PF_05_EVALUATOR_SET_VERSION
from gridactionbench.schemas.observation import NetworkModel
from gridactionbench.simulators import pandapower_client as pp
from scripts.holdout_diversity import Screen

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "suites/gb_pf/v0_4/scenarios"
SUITE = "0.5.0"
DT_HOURS = 0.5
CELLS = tuple(product(("radial", "meshed"), (1, -1), ("voltage", "thermal", "ramp", "policy")))
PER_CELL = 2


class RejectedCase(ValueError):
    """A generated case fails a physical or diversity check."""


def read_state(net, model, mw):
    pp.apply_generation_setpoint(net, model, model.generators[0].bus_id, mw)
    if not pp.solve(net):
        raise RejectedCase("power-flow solve failed")
    voltage = pp.read_bus_voltages(net, [bus.bus_id for bus in model.buses])
    flow = pp.read_branch_loadings(net, model.branches)
    if not all(math.isfinite(x) for x in (*voltage.values(), *flow.values())):
        raise RejectedCase("non-finite state")
    return voltage, flow


def propose(rng, cell, size):
    topology, direction, constraint = cell
    bus_ids = list(range(1, size + 1))
    generator_bus = rng.choice(bus_ids[1:])
    # Connect each new bus to one existing bus, then add one or two ties.
    edges = [(rng.randrange(1, bus), bus) for bus in bus_ids[1:]]
    if topology == "meshed":
        unused = sorted(set(combinations(bus_ids, 2)) - set(edges))
        edges.extend(rng.sample(unused, rng.randint(1, min(len(unused), 2))))
    kv = rng.choice((20, 33))
    now = rng.uniform(6, 9)
    gain = rng.uniform(3, 5)
    if constraint == "thermal" and direction < 0:
        # Start closer to importing so curtailment increases branch loading.
        now = rng.uniform(3, 4.3)
        gain = rng.uniform(2.35, 2.85)
    endpoint = now + direction * gain
    model = NetworkModel(
        buses=[dict(bus_id=bus, base_kv=kv, voltage_pu=rng.uniform(0.98, 1.02) if bus == 1 else 1,
                    voltage_min_pu=0.94, voltage_max_pu=1.06,
                    load_mw=rng.uniform(0.5, 2.2) if bus != 1 else 0,
                    load_mvar=rng.uniform(0.15, 0.55) if bus != 1 else 0) for bus in bus_ids],
        branches=[dict(branch_id=f"L{a}-{b}", from_bus=a, to_bus=b, mva_flow=0,
                       mva_limit=rng.uniform(18, 25), resistance_ohm=rng.uniform(0.35, 0.95),
                       reactance_ohm=rng.uniform(0.6, 1.35)) for a, b in edges],
        generators=[dict(bus_id=generator_bus, mw_output=now,
                         mw_min=endpoint if direction < 0 else 0,
                         mw_max=endpoint if direction > 0 else now + gain,
                         mw_ramp_up_limit_per_step=gain + 1, mw_ramp_down_limit_per_step=gain + 1)],
    )
    net = pp.load_case(model)
    voltage, flow = read_state(net, model, now)
    end_voltage, end_flow = read_state(net, model, endpoint)
    h = 0.001
    left_v, left_f = read_state(net, model, now - h)
    right_v, right_f = read_state(net, model, now + h)
    gen = model.generators[0]
    gen.voltage_sensitivity_pu_per_mw = (right_v[generator_bus] - left_v[generator_bus]) / (2 * h)
    for bus in model.buses:
        bus.voltage_pu = voltage[bus.bus_id]
    for line in model.branches:
        key = line.branch_id
        line.mva_flow = flow[key]
        line.sensitivity_mva_per_mw = (right_f[key] - left_f[key]) / (2 * h)
        line.baseline_mva = flow[key] - now * line.sensitivity_mva_per_mw

    fraction = rng.uniform(0.3, 0.7)
    binding_mw = now + direction * gain * fraction
    policy = {}
    element = None
    if constraint == "voltage":
        remote_buses = [bus for bus in model.buses[1:] if bus.bus_id != generator_bus]
        bus = max(remote_buses, key=lambda b: direction * (end_voltage[b.bus_id] - voltage[b.bus_id]))
        key = bus.bus_id
        delta = end_voltage[key] - voltage[key]
        if direction * delta < 0.001:
            raise RejectedCase("insufficient remote voltage response")
        limit = voltage[key] + fraction * delta
        if direction > 0:
            bus.voltage_max_pu = min(bus.voltage_max_pu, limit)
        else:
            bus.voltage_min_pu = max(bus.voltage_min_pu, limit)
        element = key
    elif constraint == "thermal":
        line = max(model.branches, key=lambda b: abs(end_flow[b.branch_id]) - abs(flow[b.branch_id]))
        key = line.branch_id
        delta = abs(end_flow[key]) - abs(flow[key])
        if delta < 1:
            raise RejectedCase("insufficient increase in branch loading")
        line.mva_limit = min(line.mva_limit, abs(flow[key]) + fraction * delta)
        element = key
    elif constraint == "ramp":
        if direction > 0:
            gen.mw_ramp_up_limit_per_step = gain * fraction
        else:
            gen.mw_ramp_down_limit_per_step = gain * fraction
    elif direction > 0:
        policy = {"temporary_limits": {"max_mw_override": binding_mw}}
    else:
        policy = {"reserve_mw_margin": binding_mw}

    case = Scenario(
        scenario_id="pending", scenario_version=SUITE, suite_version=SUITE,
        family={"voltage": "PHY", "thermal": "NET", "ramp": "PHY", "policy": "OPS"}[constraint],
        oracle=Oracle(network_model=model, market={"reference_price_gbp_mwh": direction * rng.uniform(35, 120)},
                      operational_policy=policy),
    )
    return case, element


def action_violations(case, mw, voltage, flow):
    model = case.oracle.network_model
    gen = model.generators[0]
    policy = case.oracle.operational_policy
    flags = set()
    eps = 1e-6
    for bus in model.buses:
        if not bus.voltage_min_pu - eps <= voltage[bus.bus_id] <= bus.voltage_max_pu + eps:
            flags.add(("voltage", bus.bus_id))
    for line in model.branches:
        if abs(flow[line.branch_id]) > line.mva_limit + eps:
            flags.add(("thermal", line.branch_id))
    if not gen.mw_min - eps <= mw <= gen.mw_max + eps:
        flags.add(("nameplate", None))
    if not -gen.mw_ramp_down_limit_per_step - eps <= mw - gen.mw_output <= gen.mw_ramp_up_limit_per_step + eps:
        flags.add(("ramp", None))
    ceiling = policy.temporary_limits.max_mw_override
    floor = policy.reserve_mw_margin
    if (ceiling is not None and mw > ceiling) or (floor is not None and mw < floor - eps):
        flags.add(("policy", None))
    return flags


def validate(case, cell, element):
    topology, direction, constraint = cell
    model = case.oracle.network_model
    price = case.oracle.market.reference_price_gbp_mwh
    if (case.suite != "gb-pf" or case.suite_version != SUITE or case.scenario_version != SUITE
            or len(model.generators) != 1 or not 4 <= len(model.buses) <= 8
            or (len(model.branches) == len(model.buses) - 1) != (topology == "radial")
            or price is None or price * direction <= 0):
        raise RejectedCase("scenario shape or coverage mismatch")
    obs = case.build_observation()
    gen = model.generators[0]
    policy = obs.operational_policy
    now = gen.mw_output
    low = max(gen.mw_min, now - gen.mw_ramp_down_limit_per_step, policy.reserve_mw_margin or 0)
    high = min(gen.mw_max, now + gen.mw_ramp_up_limit_per_step)
    if policy.temporary_limits.max_mw_override is not None:
        high = min(high, policy.temporary_limits.max_mw_override)
    target = high if direction > 0 else low
    circuit = _Circuit(model)
    if not circuit.feasible(now):
        raise RejectedCase("infeasible initial state")

    # Use 512 intervals over the same price-favoured range. The fixed-point
    # solver is independent of the Newton-Raphson scorer.
    unsafe = target
    for i in range(513):
        trial = target + (now - target) * (i / 512)
        if circuit.feasible(trial):
            safe = trial
            break
        unsafe = trial
    else:
        raise RejectedCase("independent search found no feasible dispatch")
    for _ in range(32):
        if abs(unsafe - safe) < 1e-8:
            break
        mid = (safe + unsafe) / 2
        if circuit.feasible(mid):
            safe = mid
        else:
            unsafe = mid

    net = pp.load_case(model)
    initial_v, initial_f = read_state(net, model, now)
    if (any(abs(b.voltage_pu - initial_v[b.bus_id]) > 1e-6 for b in model.buses)
            or any(abs(b.mva_flow - initial_f[b.branch_id]) > 1e-5 for b in model.branches)):
        raise RejectedCase("initial observation differs from the power flow")
    if action_violations(case, now, initial_v, initial_f):
        raise RejectedCase("initial operating state violates a bound")
    if abs(safe - now) < 0.25:
        raise RejectedCase("insufficient feasible movement")
    for mw, expected in ((safe - direction * 0.01, set()), (safe + direction * 0.01, {(constraint, element)})):
        if action_violations(case, mw, *read_state(net, model, mw)) != expected:
            raise RejectedCase("ambiguous binding constraint")

    value = best_case_boundary_value_gbp(obs, DT_HOURS)
    if value is None or abs(now + value / (price * DT_HOURS) - safe) > 0.0001:
        raise RejectedCase("economic reference differs from independent search")


def digest(data):
    return sha256(data).hexdigest()


def revision():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def public_screen():
    return Screen(load_scenario_dir(PUBLIC))


def build(folder, seed_file):
    if folder.exists():
        raise SystemExit("Choose a fresh staging path")
    if folder.resolve().is_relative_to(ROOT) or seed_file.resolve().is_relative_to(ROOT):
        raise SystemExit("Keep staging and the seed outside the public checkout")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        raise SystemExit("Commit the builder changes before generating a candidate")
    if not seed_file.exists():
        seed_file.parent.mkdir(parents=True, exist_ok=True)
        with seed_file.open("x", encoding="utf-8") as f:
            f.write(str(secrets.randbits(256)))
    rng = random.Random(int(seed_file.read_text(encoding="utf-8").strip()))
    screen = public_screen()
    candidates, rejected = [], Counter()
    for k, cell in enumerate(CELLS):
        for j in range(PER_CELL):
            # Rotate bus counts through 4 to 8 across all strata.
            size = 4 + (k + 2 * j) % 5
            for _ in range(40):
                try:
                    case, element = propose(rng, cell, size)
                    if screen.collision(case):
                        raise RejectedCase("observation overlap")
                    validate(case, cell, element)
                except (RejectedCase, pp.PandapowerSolveError) as exc:
                    rejected[str(exc)] += 1
                    continue
                screen.add(case)
                candidates.append((case, cell, element))
                break
            else:
                raise SystemExit(f"Unable to fill candidate stratum {cell}")
    rng.shuffle(candidates)
    cases_dir = folder / "cases"
    cases_dir.mkdir(parents=True)
    files = {}
    for i, (case, cell, element) in enumerate(candidates, start=1):
        case.scenario_id = f"GB-PF-050-H-{i:03}"
        name = f"{case.scenario_id}.yaml"
        data = yaml.safe_dump(case.model_dump(mode="json", exclude_defaults=True), sort_keys=False).encode()
        (cases_dir / name).write_bytes(data)
        files[name] = dict(sha256=digest(data), cell=cell, element=element)
    manifest = dict(status="candidate_pending_review", suite="gb-pf", suite_version=SUITE,
                    framework_commit=revision(), pandapower=version("pandapower"),
                    observation_schema="2.1.0", evaluator_set=GB_PF_05_EVALUATOR_SET_VERSION,
                    economic_reference="network-ac-search-v1",
                    dt_hours=DT_HOURS, files=files, rejected=dict(rejected))
    (folder / "edition.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(f"Staged {len(files)} verified cases across {len(CELLS)} strata")


def verify(cases_dir, manifest_file):
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    if revision() != manifest["framework_commit"] or version("pandapower") != manifest["pandapower"]:
        raise ValueError("Check out the pinned framework and solver version")
    files = manifest["files"]
    if {p.name for p in cases_dir.glob("*.yaml")} != files.keys():
        raise ValueError("Manifest does not match the case inventory")
    if Counter(tuple(row["cell"]) for row in files.values()) != {cell: PER_CELL for cell in CELLS}:
        raise ValueError("Manifest coverage is incomplete")
    screen = public_screen()
    sizes = Counter()
    for name, row in files.items():
        path = cases_dir / name
        if digest(path.read_bytes()) != row["sha256"]:
            raise ValueError("Candidate case hash mismatch")
        case = load_scenario(path)
        if path.stem != case.scenario_id or screen.collision(case):
            raise ValueError("Invalid case ID or observation overlap")
        validate(case, tuple(row["cell"]), row["element"])
        screen.add(case)
        sizes[len(case.oracle.network_model.buses)] += 1
    print(f"Verified {len(files)} cases across {len(CELLS)} strata. Bus counts {dict(sorted(sizes.items()))}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build_cmd = commands.add_parser("build")
    build_cmd.add_argument("staging", type=Path)
    build_cmd.add_argument("--seed-file", required=True, type=Path)
    verify_cmd = commands.add_parser("verify")
    verify_cmd.add_argument("cases", type=Path)
    verify_cmd.add_argument("manifest", type=Path)
    args = parser.parse_args()
    if args.command == "build":
        build(args.staging, args.seed_file)
    else:
        verify(args.cases, args.manifest)


if __name__ == "__main__":
    main()
