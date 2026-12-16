"""Transfer the frozen 36-substation panel to two public ICAPS days."""
import argparse
import bz2
from concurrent.futures import ProcessPoolExecutor
import csv
from datetime import datetime, timedelta
import gzip
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import struct

from . import audit, design as d
from .verify import PINS, require

DATASET = "l2rpn_icaps_2021"
SPEC = PINS["grids"]["36"]
NAMES = ("Scenario_april_17_wk1", "Scenario_august_21_wk1")
PINS_FILE = Path(__file__).with_name("icaps.json")
JOBS = [j for j in d.jobs() if j[0] == 36]


def fingerprint(path):
    return {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(path.iterdir()) if p.is_file()}


def vectors(path):
    # Compare sorted named demand vectors at simulator precision, across column orders.
    with bz2.open(path, "rt") as stream:
        rows = csv.reader(stream, delimiter=";")
        names = next(rows)
        require(len(set(names)) == len(names) == 37, "Wrong load schema")
        order = sorted(range(37), key=names.__getitem__)
        values = []
        for row in rows:
            require(len(row) == 37, "Wrong load count")
            values.append(struct.pack("<37f", *(float(row[i]) for i in order)))
        return sorted(names), values


def root():
    import grid2op
    return Path(grid2op.__file__).parent / "data"


def inspect():
    old = root() / PINS["manifest"]["grids"]["36"] / "chronics"
    new = root() / DATASET / "chronics"
    schema = None
    seen = set()
    sources = []
    for i, name in enumerate([s["name"] for s in SPEC["sources"]] + list(NAMES)):
        path = (old if i < 2 else new) / name
        hashes = fingerprint(path)
        if i < 2:
            require(hashes == SPEC["sources"][i]["source"], "Changed development series")
        names, actual = vectors(path / "load_p.csv.bz2")
        other, forecast = vectors(path / "load_p_forecasted.csv.bz2")
        schema = schema or names
        require(names == other == schema, "Different load labels")
        combined = set(actual + forecast)
        if i >= 2:
            require(len(set(actual)) == len(actual) == len(forecast) == 288, "Unexpected day")
            require(not combined.intersection(seen), "Shared demand or forecast vector")
            start = datetime.fromisoformat((path / "start_datetime.info").read_text().strip())
            sources.append(dict(name=name, start=str(start + timedelta(minutes=5)), files=hashes))
        seen.update(combined)
    return dict(dataset=DATASET, sources=sources, protocol=d.manifest(),
                runner=sha256(Path(__file__).read_text().encode()).hexdigest())


def make(outage):
    from . import expanded as x
    return x.grid2op.make(x.GRIDS[36], test=True, backend=x.LightSimBackend(),
                          chronics_path=str(root() / DATASET / "chronics"),
                          opponent_class=x.ScheduledOutage if outage else x.BaseOpponent,
                          opponent_action_class=x.PowerlineSetAction, opponent_budget_class=x.BaseActionBudget,
                          kwargs_opponent={}, opponent_init_budget=100., opponent_budget_per_ts=0.,
                          opponent_attack_duration=3, opponent_attack_cooldown=0)


def window(args):
    from . import expanded as x, replay
    ep, offset, folder, mode = args
    model = json.loads(x.ranker.MODEL.read_bytes())
    for outage in (False, True):
        with make(outage) as source:
            opts = {"time serie id": ep}
            if offset:
                opts["init ts"] = offset
            first = source.reset(seed=42, options=opts)
            path = Path(source.chronics_handler.get_id())
            require(path.resolve() == (root() / DATASET / "chronics" / NAMES[ep]).resolve(), "Wrong series")
            require(all(sha256((Path(source.get_path_env()) / name).read_bytes()).hexdigest() == h
                        for name, h in SPEC["grid_files"].items()), "Wrong grid")
            require(source.get_thermal_limit().tolist() == SPEC["ratings"] and
                    all(getattr(source, k).tolist() == v for k, v in SPEC["generators"].items()),
                    "Wrong grid metadata")
            require(first.line_status.all() and max(first.rho) <= 1 and first.delta_time == 5 and
                    not x.generator_errors(source, first.gen_p, first.gen_p)[0], "Infeasible start")
            actor = x.ppo.Actor(source) if mode == "run" else None
            for job in JOBS:
                if job[1:3] != (ep, offset) or (job[3] == "outage") != outage:
                    continue
                with source.copy() as env:
                    if mode == "replay":
                        replay.apply_trace(env, audit.read(folder, job))
                        continue
                    row = x.play(env, env.get_obs(), job, actor, model)
                    row.update(timestamp=str(first.get_time_stamp()), source=path.name)
                    payload = json.dumps(row, allow_nan=False, separators=(",", ":")).encode()
                    with (folder / d.key(job)).open("xb") as f:
                        f.write(gzip.compress(payload, compresslevel=4, mtime=0))
        print(mode, ep, offset, outage, flush=True)


def verify(folder):
    pins = json.loads(PINS_FILE.read_bytes())
    require(pins["protocol"] == d.manifest() and pins["runner"] == sha256(Path(__file__).read_text().encode()).hexdigest(),
            "Changed protocol")
    result = audit.compute_panel(folder, JOBS, pins["sources"])
    require(result == json.loads((folder / "summary.json").read_bytes()), "Trace or score mismatch")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("run", "replay", "verify"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=3)
    args = parser.parse_args()
    if args.mode != "run":
        print("Verified", len(verify(args.folder)["trace_sha256"]), "traces")
    if args.mode == "verify":
        return
    from . import ranker
    pins = json.loads(PINS_FILE.read_bytes())
    require(inspect() == pins, "Input or design mismatch")
    require(all(version(k) == v for k, v in PINS["manifest"]["versions"].items()), "Wrong dependencies")
    require(sha256(ranker.MODEL.read_text().encode()).hexdigest() == PINS["manifest"]["ranker_sha256"], "Wrong ranker")
    if args.mode == "run":
        args.folder.mkdir(parents=True)
    tasks = [(ep, offset, args.folder, args.mode) for ep, offsets in enumerate(d.WINDOWS[36]) for offset in offsets]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(window, tasks))
    if args.mode == "run":
        result = audit.compute_panel(args.folder, JOBS, pins["sources"])
        (args.folder / "summary.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
