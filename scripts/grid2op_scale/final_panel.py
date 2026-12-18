"""One-time evaluation of the nine previously reserved v1 starts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from scripts import benchmark_metrics as metrics
from . import validation as v, validation_report as report
from .verify import require

OUT = v.OUT.parent / "test-v1"
LOCK = OUT / "protocol.json"
TRACES = OUT / "traces"
SUMMARY = OUT / "summary.json"


def jobs(manifest):
    tasks = []
    for grid, spec in manifest["grids"].items():
        n = int(grid)
        for ep, source in enumerate(spec["sources"]):
            for entry in source["test"]:
                if "timestamp" in entry:
                    offset = entry["offset"]
                    require(offset in v.split.BLOCKS["test"], "Outside test")
                    tasks.append((n, ep, offset, entry["timestamp"], spec["policies"]))
    ids = {t[:3] for t in tasks}
    require(len(ids) == len(tasks) == 9 and sum(n == 36 for n, _, _ in ids) == 5
            and ids.isdisjoint(t[:3] for t in v.jobs(manifest)), "Wrong split")
    return tasks


def protocol(manifest):
    files = ("final_panel.py", "validation.py", "validation_report.py", "replay.py",
             "guard_metrics.py", "verify.py", "../benchmark_metrics.py")
    return dict(version=1, split=v.split.digest(v.split.DEST),
                code={f:v.split.digest(Path(__file__).parent/f) for f in files},
                validation=v.split.digest(v.OUT/"summary.json"),
                ranker="S-42", seed=42, primary="guarded full-run compliance",
                M4="test minus validation in percentage points per policy and grid",
                M7="paired compliance versus passive and within-family fixed ordering",
                secondary=["survival","voltage screen","response cost","original rule",
                           "all guarded controls clean"],
                exclusions="none after pre-event screening", targets={str(n):list(v.lines(n)) for n in v.c.LINES},
                starts=[list(t) for t in jobs(manifest)])


def write(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def worker(task):
    # Retain the exact validation runner. Redirect only this child process's output.
    previous = v.OUT
    try:
        v.OUT = TRACES
        v.run(task)
    finally:
        v.OUT = previous


def verify_lock():
    manifest = v.verify_manifest()
    require(protocol(manifest) == json.loads(LOCK.read_bytes()), "Final protocol changed")
    return manifest


def summarize():
    manifest = verify_lock()
    validation = report.summarize()
    require(validation == json.loads((v.OUT/"summary.json").read_bytes()), "Validation changed")
    test = report.score_panel(manifest, jobs(manifest), TRACES, Path(__file__))
    test["lock"] = v.split.digest(LOCK)
    for grid, panel in test["grids"].items():
        require(len(panel["cases"]) == (15 if grid == "36" else 12), "Missing cases")
        panel["metrics"] = metrics.grid(panel)
        for p, row in panel["metrics"].items():
            def sample(data, split):
                cases = {(key,line):r[p][1] for key,line,r in data["cases"]}
                require(len(cases) == len(data["cases"]), "Repeated case")
                return dict(protocol=(test["lock"],grid,p), split=split, cases=cases)
            row["M4"] = metrics.gap(sample(validation["grids"][grid], "validation"), sample(panel, "test"))
    return test


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("lock","run","publish","verify"))
    stage = parser.parse_args().stage
    if stage == "lock":
        manifest = v.verify_manifest()
        require(report.summarize() == json.loads((v.OUT/"summary.json").read_bytes()), "Validation changed")
        OUT.mkdir()
        write(LOCK, protocol(manifest))
    elif stage == "run":
        manifest = verify_lock()
        require(v.split.manifest() == manifest, "Simulator or data changed")
        TRACES.mkdir()
        with ProcessPoolExecutor(max_workers=3) as pool:
            list(pool.map(worker, jobs(manifest)))
    else:
        data = summarize()
        if stage == "publish":
            write(SUMMARY, data)
        require(data == json.loads(SUMMARY.read_bytes()), "Incorrect final scores")
        for n, panel in data["grids"].items():
            for p, m in panel["metrics"].items():
                print(n, p, m["M1"]["count"], m["M2"]["count"], m["M4"]["delta_pp"],
                      m["M1_common_controls"], m["M7_fixed"])
