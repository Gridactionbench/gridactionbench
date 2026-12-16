"""Prepare and evaluate a private selection of disjoint public case-14 profiles."""

import argparse
import bz2
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta
import gzip
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import random
import secrets
from shutil import copytree, ignore_patterns

import grid2op
from lightsim2grid import LightSimBackend

from . import protocol as rules
from .check_pilot import require, verify_trace
from .controllers import PANEL
from .pilot import fixture_hashes, json_file, rollout

SOURCE = "educ_case14_redisp"
CASES = ("control", "thermal", "maintenance")
LINES = (0, 3, 4, 7, 9, 11, 13)
DAYS = tuple(f"2019-01-{i}" for i in range(12, 19))
NAMES = tuple(agent.__name__ for agent in PANEL)
PRIVATE = Path("holdouts_private/grid2op_case14")


def rows(path):
    return bz2.decompress(path.read_bytes()).decode().splitlines()


def profiles(folder):
    header, *data = rows(folder / "load_p.csv.bz2")
    order = sorted(range(11), key=header.split(";").__getitem__)
    return [tuple(float(row[i]) for i in order) for row in (line.split(";") for line in data)]


def fingerprint():
    return {name: sha256(Path(__file__).with_name(name).read_text().encode()).hexdigest()
            for name in ("controllers.py", "pilot.py", "protocol.py", "transfer.py", "check_pilot.py")}


def plan(seed):
    rng = random.Random(seed)
    lines = rng.sample(LINES, len(DAYS))
    return {day: dict(offset=rng.randrange(0, 48), line=line) for day, line in zip(DAYS, lines)}


def fixture(folder, case):
    return folder / case / rules.ENVIRONMENT


def prepare(folder, seed, previous=None):
    folder.mkdir(parents=True, exist_ok=False)
    pins = json.loads(Path(__file__).with_name("pins.json").read_bytes())
    require(all(version(k) == v for k,v in pins["versions"].items()), "Wrong package versions")
    with grid2op.make(rules.ENVIRONMENT, test=True, backend=LightSimBackend()) as env:
        sandbox = Path(env.get_path_env())
        lines = env.name_line.tolist()
        require(rules.digest(fixture_hashes(sandbox)) == pins["baseline"], "Changed sandbox")
        require(rules.digest(env.parameters.to_dict()) == pins["parameters"], "Changed rules")
    source = sandbox.parent / SOURCE / "chronics"
    development = set().union(*(profiles(sandbox / "chronics" / ep) for ep in rules.SOURCES))
    assignment = plan(seed)
    control = fixture(folder, "control")
    copytree(sandbox, control, ignore=ignore_patterns("chronics", "__pycache__"))
    used = set()
    for day, spec in assignment.items():
        offset = spec["offset"]
        original = source / day
        selected = profiles(original)[offset:offset+37]
        require(len(selected) == 37 and not (set(selected) & (development | used)),
                "Overlapping active-demand profiles")
        used.update(selected)
        target = control / "chronics" / day
        target.mkdir(parents=True)
        for p in sorted(original.glob("*.csv.bz2")):
            header, *data = rows(p)
            subset = [header] + data[offset:offset+48]
            require(len(subset) == 49, "Short input series")
            (target / p.name).write_bytes(bz2.compress(("\n".join(subset)+"\n").encode()))
        start = datetime.fromisoformat((original / "start_datetime.info").read_text().strip())
        start += timedelta(minutes=5*offset)
        (target / "start_datetime.info").write_bytes(start.strftime("%Y-%m-%d %H:%M\n").encode())
        (target / "time_interval.info").write_bytes(b"00:05\n")
    for case in CASES[1:]:
        copytree(control, fixture(folder, case))
    for day, spec in assignment.items():
        maintenance = [";".join(lines)]
        for i in range(48):
            maintenance.append(";".join(str(int(i >= rules.EVENT and j == spec["line"])) for j in range(20)))
        path = fixture(folder, "maintenance") / "chronics" / day / "maintenance.csv.bz2"
        path.write_bytes(bz2.compress(("\n".join(maintenance)+"\n").encode()))
    with grid2op.make(str(control.resolve()), test=True, backend=LightSimBackend()) as env:
        for day in DAYS:
            obs = env.reset(seed=rules.SEED, options={"time serie id": day})
            require(obs.line_status.all() and max(obs.rho) <= 1 and not rules.violations(obs.gen_p)[0],
                    f"Invalid initial state for {day}")
    manifest = dict(seed=seed, assignment=assignment, code=fingerprint(), versions=pins["versions"],
                    cases=CASES, controllers=NAMES, source=SOURCE, horizon=36,
                    inputs={c: rules.digest(fixture_hashes(fixture(folder,c))) for c in CASES})
    if previous is not None:
        require(all(manifest[k] == previous[k] for k in ("inputs", "assignment", "versions", "source")),
                "Replay inputs differ from the committed edition")
        manifest["replay_of"] = rules.digest(previous)
    json_file(folder / "selection.json", manifest)
    print("Selection commitment", rules.digest(manifest), flush=True)


def run_pair(job):
    folder, case, day, line = job
    meta = rules.specification(case)
    if case == "maintenance":
        meta["outage_line"] = line
    first = None
    for agent in PANEL:
        with grid2op.make(str(fixture(folder,case).resolve()), test=True, backend=LightSimBackend()) as env:
            initial, steps, summary = rollout(env, agent, day, 36, case)
        trace = dict(initial=initial, steps=steps)
        verify_trace(meta, trace, agent.__name__, summary)
        require(first is None or initial == first, "Unpaired initial state")
        first = initial
        path = folder / case / f"{day}-{agent.__name__}.json.gz"
        payload = json.dumps(dict(trace=trace, summary=summary), allow_nan=False).encode()
        path.write_bytes(gzip.compress(payload, mtime=0))
    print("Completed one four-controller comparison", flush=True)


def validate(folder):
    m = json.loads((folder / "selection.json").read_bytes())
    require(m["assignment"] == plan(m["seed"]) and m["code"] == fingerprint(), "Changed selection or code")
    require(m["controllers"] == list(NAMES) and m["cases"] == list(CASES), "Changed panel")
    for case in CASES:
        require(rules.digest(fixture_hashes(fixture(folder,case))) == m["inputs"][case], "Changed inputs")
    return m


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edition")
    parser.add_argument("--workers", type=int, choices=range(1,8), default=3)
    parser.add_argument("--replay", help="Prior private edition whose selection to reproduce")
    parser.add_argument("--commitment", help="Required prior SHA-256 for a replay")
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    for name in (args.edition, args.replay):
        if name is not None:
            require(name.replace("-", "").replace("_", "").isalnum(), "Invalid edition")
    folder = PRIVATE / args.edition
    if bool(args.replay) != bool(args.commitment) or (args.replay and args.resume):
        parser.error("Use --replay and --commitment together on a new edition")
    if not args.resume:
        prior = None
        if args.replay:
            prior = json.loads((PRIVATE / args.replay / "selection.json").read_bytes())
            require(rules.digest(prior) == args.commitment, "Wrong prior commitment")
        prepare(folder, prior["seed"] if prior else secrets.randbits(128), prior)
    m = validate(folder)
    if args.prepare_only:
        return
    jobs = [(folder, case, day, m["assignment"][day]["line"]) for day in DAYS for case in CASES
            if not all((folder / case / f"{day}-{agent}.json.gz").exists() for agent in NAMES)]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(run_pair, jobs))


if __name__ == "__main__":
    main()
