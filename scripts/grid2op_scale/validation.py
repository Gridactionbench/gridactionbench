"""Paired validation only. The test block has no execution path here."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import lzma
from pathlib import Path

from . import contingency as c, split_panel as split
from .dqn_report import BASE
from .gate_review import veto
from .verify import require

OUT = BASE.parent / "validation-v1"


def jobs(data):
    for grid, spec in data["grids"].items():
        n = int(grid)
        require(spec["lines"] == c.LINES[n], "Bad line count")
        for ep, source in enumerate(spec["sources"]):
            for entry in source["validation"]:
                if "timestamp" in entry:
                    offset = entry["offset"]
                    require(offset in split.BLOCKS["validation"], "Outside validation")
                    yield n, ep, offset, entry["timestamp"], spec["policies"]


def lines(n):
    return (-1, 0, c.LINES[n]//2, c.LINES[n]-1)


def path(n, ep, offset):
    return OUT / f"{n}-{ep}-{offset}.jsonl.xz"


def run(task):
    from . import expanded as x, dddqn, dqn_guard, dqn_panel, replay
    n, ep, offset, stamp, policies = task
    source, opponent = c.make(n)
    model = json.loads(x.ranker.MODEL.read_bytes())
    with source, lzma.open(path(n, ep, offset), "xb", preset=3) as stream:
        obs = source.reset(seed=42, options={"time serie id": ep, "init ts": offset})
        require(str(obs.get_time_stamp()) == stamp, "Changed start")
        ppo = x.ppo.Actor(source) if n == 36 else None
        dqn = dddqn.Actor(source) if n == 36 else None
        for line in lines(n):
            opponent.target = line
            base, changes = {}, {}
            for p in policies:
                job = n, ep, offset, "control" if line < 0 else "outage", p
                with source.copy() as env:
                    if p.startswith("DDDQN"):
                        row = dqn_panel.play(env, job, line, dqn)
                    else:
                        row = c.play(env, job, line, ppo, model)
                base[p] = row
                with source.copy() as env:
                    replay.apply_trace(env, row)
                if any(veto(t["audit"]) for t in row["steps"]):
                    with source.copy() as env:
                        actor = dqn if p.startswith("DDDQN") else ppo
                        changes[p] = dqn_guard.play(env, job, line, actor, model)
                    with source.copy() as env:
                        replay.apply_trace(env, changes[p])
            stream.write(json.dumps([base, changes], allow_nan=False, separators=(",", ":")).encode()+b"\n")
    print(n, ep, offset, flush=True)


def verify_manifest():
    data = json.loads(split.DEST.read_bytes())
    require(data["protocol"] == c.d.manifest(), "Protocol changed")
    for f, h in data["code"].items():
        require(split.digest(Path(__file__).with_name(f)) == h, "Changed file "+f)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    frozen = verify_manifest()
    if args.run:
        require(frozen == split.manifest(), "Changed splits")
        OUT.mkdir()
        with ProcessPoolExecutor(max_workers=3) as pool:
            list(pool.map(run, jobs(frozen)))
