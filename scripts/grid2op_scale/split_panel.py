"""Freeze temporal blocks without observing any controller response or test event."""
import argparse
import bz2
import csv
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import struct

from . import contingency as c, icaps
from .dqn_report import BASE, POLICIES
from .verify import PINS, require

DEST = BASE.parent / "splits-v1.json"
BLOCKS = {"validation": (288, 324, 360), "test": (432, 468, 504, 540)}


def digest(path):
    return sha256(path.read_text(encoding="utf-8").encode()).hexdigest()


def vectors(file):
    with bz2.open(file, "rt") as stream:
        rows = csv.reader(stream, delimiter=";")
        names = next(rows)
        order = sorted(range(len(names)), key=names.__getitem__)
        require(len(set(names)) == len(names), "Duplicate load")
        return sorted(names), [struct.pack(f"<{len(names)}f", *(float(row[i]) for i in order))
                               for row in rows]


def disjoint(groups):
    seen = set()
    for label, values in groups.items():
        require(values and not seen.intersection(values), f"Shared or missing load vectors in {label}")
        seen.update(values)


def screen(env, ep, offset):
    from .expanded import generator_errors
    from grid2op.Exceptions import EnvError
    try:
        obs = env.reset(seed=42, options={"time serie id": ep, "init ts": offset})
    except EnvError as exc:
        if "This environment is not initialized" not in str(exc):
            raise
        return dict(offset=offset, rejected_at="reset")
    stamp = str(obs.get_time_stamp())
    require(obs.current_step == 0 and obs.delta_time == 5, "Unexpected clock")
    for step in range(7):
        if (not obs.line_status.all() or max(obs.rho) > 1 or
                any(generator_errors(env, obs.gen_p, previous if step else obs.gen_p))):
            return dict(offset=offset, rejected_at=step)
        if step < 6:
            previous = obs.gen_p.copy()
            obs, _, done, info = env.step(env.action_space({}))
            if done or info["is_illegal"] or info["is_ambiguous"]:
                return dict(offset=offset, rejected_at=step+1)
    return dict(offset=offset, timestamp=stamp)


def panel(n):
    spec = PINS["grids"][str(n)]
    root = icaps.root() / PINS["manifest"]["grids"][str(n)]
    require(all(sha256((root / k).read_bytes()).hexdigest() == v
                for k, v in spec["grid_files"].items()), "Changed grid")
    groups = {"development": set()}
    names = None
    if n == 36:
        for name in icaps.NAMES:
            for kind in ("load_p", "load_p_forecasted"):
                names, data = vectors(icaps.root() / icaps.DATASET / "chronics" / name / (kind+".csv.bz2"))
                groups["development"].update(data)
    sources = []
    env, _ = c.make(n)
    with env:
        for ep, source in enumerate(spec["sources"]):
            path = root / "chronics" / source["name"]
            require(icaps.fingerprint(path) == source["source"], "Changed source")
            schema, actual = vectors(path / "load_p.csv.bz2")
            other, forecasts = vectors(path / "load_p_forecasted.csv.bz2")
            names = names or schema
            h = 12 if n == 118 else 1
            require(names == schema == other and len(actual) >= 576 and
                    len(forecasts) == h*len(actual), "Bad load schema")
            groups["development"].update(actual[:252] + forecasts[:252*h])
            source_record = dict(name=path.name, files=source["source"])
            for label, offsets in BLOCKS.items():
                entries = []
                for start in offsets:
                    stop = start + 19
                    groups[label, ep, start] = set(actual[start:stop] + forecasts[h*start:h*stop])
                    entries.append(screen(env, ep, start))
                    require(Path(env.chronics_handler.get_id()).resolve() == path.resolve(), "Wrong source")
                source_record[label] = entries
            sources.append(source_record)
    disjoint(groups)
    return dict(sources=sources, checked_vectors=sum(map(len, groups.values())),
                policies=list(c.POLICIES[n] + (POLICIES if n == 36 else ())), lines=c.LINES[n])


def manifest():
    versions = PINS["manifest"]["versions"]
    require(all(version(k) == v for k, v in versions.items()), "Simulator version")
    folder = Path(__file__).parent
    files = ("split_panel.py", "contingency.py", "dqn_panel.py", "dddqn.py", "dqn_guard.py",
             "gate_review.py", "audit.py", "guard_report.py", "ranker.json", "icaps.json")
    ranker = json.loads((folder / "ranker.json").read_bytes())
    require(digest(folder / "ranker.json") == PINS["manifest"]["ranker_sha256"], "Changed ranker")
    return dict(version=1, training=dict(grid="case14", series=["0000","0001","0002"],
                sampled_offsets=list(range(0,144,6)), examples=ranker["samples"], source=ranker["source"]),
                protocol=c.d.manifest(), passive_through=7, selection="all clean through step 6",
                code={f:digest(folder/f) for f in files}, grids={str(n):panel(n) for n in c.LINES})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    data = manifest()
    if args.freeze:
        with DEST.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, indent=2)
            stream.write("\n")
    require(json.loads(DEST.read_bytes()) == data, "Split changed")
    for n, grid in data["grids"].items():
        for label in BLOCKS:
            print(n, label, [[r["offset"] for r in s[label] if "timestamp" in r] for s in grid["sources"]])
