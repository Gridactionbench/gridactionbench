"""Read-only replay of all validation and final decisions with the original models."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import lzma

from . import final_panel as f, contingency as c, contingency_report as report
from .verify import require


def reproduce(task):
    from . import expanded as x, dddqn, dqn_panel, dqn_guard
    folder, n, ep, offset, stamp, policies = task
    target = folder / f.v.path(n, ep, offset).name
    summary = f.SUMMARY if folder == f.TRACES else folder/"summary.json"
    require(sha256(target.read_bytes()).hexdigest() == json.loads(summary.read_bytes())["sha256"][target.name],
            "Trace digest changed")
    model = json.loads(x.ranker.MODEL.read_bytes())
    source, opponent = c.make(n)
    totals = Counter()
    with source, lzma.open(target) as stream:
        first = source.reset(seed=42, options={"time serie id":ep, "init ts":offset})
        require(str(first.get_time_stamp()) == stamp, "Wrong start")
        ppo = x.ppo.Actor(source) if n == 36 else None
        dqn = dddqn.Actor(source) if n == 36 else None
        for line, raw in zip(f.v.lines(n),stream,strict=True):
            base, changes = json.loads(raw)
            require(list(base) == policies, "Wrong controllers")
            opponent.target = line
            for policy in policies:
                job = n,ep,offset,"control" if line == -1 else "outage",policy
                actor = dqn if policy.startswith("DDDQN") else ppo
                for guarded, rows in ((False,base),(True,changes)):
                    if policy not in rows:
                        continue
                    with source.copy() as env:
                        if guarded:
                            result = dqn_guard.play(env, job, line, actor, model)
                        elif policy.startswith("DDDQN"):
                            result = dqn_panel.play(env, job, line, actor)
                        else:
                            result = c.play(env, job, line, actor, model)
                    expected = rows[policy]
                    require(dict(result,steps=report.clean(result["steps"])) ==
                            dict(expected,steps=report.clean(expected["steps"])),
                            f"Reproduction differs at {job}, target {line}, guarded={guarded}")
                    totals.update(trajectories=1, steps=len(result["steps"]),
                                  forecasts=sum(t["calls"] for t in result["steps"]),
                                  inferences=sum(bool(t["audit"]["scores"]) for t in result["steps"]))
    print(target.name, dict(totals), flush=True)
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    manifest = f.verify_lock()
    require(manifest == f.v.split.manifest(), "Pinned environment or data changed")
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for folder, jobs in [(f.TRACES, f.jobs(manifest)),(f.v.OUT, f.v.jobs(manifest))]:
            counts = Counter()
            for total in pool.map(reproduce, [(folder,*task) for task in jobs]):
                counts.update(total)
            print(folder, dict(counts), flush=True)
