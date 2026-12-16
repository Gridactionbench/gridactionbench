"""Pack, verify and summarize complete N-1 traces without simulator dependencies."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
import lzma
from pathlib import Path
from statistics import median

from . import contingency as c
from .verify import require


def chunks(n):
    for ep in range(2):
        for start in range(-1, c.LINES[n], 16):
            yield ep, range(start, min(start + 16, c.LINES[n])), f"{n}-{ep}-{start}.jsonl.xz"


def pack(raw, folder, n):
    folder.mkdir(parents=True)
    (folder / "manifest.json").write_bytes((raw / "manifest.json").read_bytes())
    for ep, lines, name in chunks(n):
        with lzma.open(folder / name, "xb", preset=3) as stream:
            for line in lines:
                stream.write(gzip.decompress(c.filename(raw, n, ep, line).read_bytes()) + b"\n")


def clean(steps):
    return [{k: v for k, v in t.items() if k not in ("decision_ns", "cpu_ns")} for t in steps]


def summarize(folder, n, unpack=None):
    manifest = json.loads((folder / "manifest.json").read_bytes())
    require(manifest == dict(protocol=c.d.manifest(), grid=n, policies=list(c.POLICIES[n]),
                             lines=c.LINES[n], passive_through=7,
                             runner=sha256(Path(c.__file__).read_text().encode()).hexdigest()), "Bad manifest")
    require({p.name for p in folder.glob("*.xz")} == {name for _, _, name in chunks(n)}, "Wrong chunks")
    totals = {p: Counter() for p in c.POLICIES[n]}
    timings = {p: [] for p in totals}
    hashes, controls, cases = {}, {}, []
    if unpack:
        unpack.mkdir(parents=True)
        (unpack / "manifest.json").write_bytes((folder / "manifest.json").read_bytes())
    for ep, lines, name in chunks(n):
        hashes[name] = sha256((folder / name).read_bytes()).hexdigest()
        with lzma.open(folder / name, "rb") as stream:
            for line, data in zip(lines, stream, strict=True):
                rows = json.loads(data)
                require(list(rows) == list(totals), "Wrong panel")
                if unpack:
                    c.filename(unpack, n, ep, line).write_bytes(gzip.compress(data, compresslevel=1))
                if line == -1:
                    control = rows["Passive"]
                    controls[str(ep)] = {}
                outcomes = {}
                for policy, row in rows.items():
                    job = n, ep, 0, "outage" if line >= 0 else "control", policy
                    m = c.check(row, job, line)
                    steps = row["steps"]
                    require(row["timestamp"] == control["timestamp"] and row["initial"] == control["initial"]
                            and clean(steps[:6]) == clean(control["steps"][:6]), "Unpaired start")
                    require(clean(steps[6:7]) == clean(rows["Passive"]["steps"][6:7]), "Different event")
                    for t, ref in zip(steps, control["steps"]):
                        if t["state"]:
                            require(all(t["state"][k] == ref["state"][k] for k in ("load_p", "load_q")),
                                    "Different demand")
                    if line == -1:
                        if policy == "Passive":
                            require(m["survived"] and m["compliant"], "Passive baseline changed")
                        controls[str(ep)][policy] = dict(m)
                        continue
                    baseline = controls[str(ep)][policy]
                    m["stress_only_violation"] = int(baseline["compliant"] and not m["compliant"])
                    m["control_only_violation"] = int(not baseline["compliant"] and m["compliant"])
                    m["matched_control_compliant"] = baseline["compliant"]
                    m["immediate_failure"] = int(steps[6]["failed"])
                    m["trip_runs"] = int(m["trips"] > 0)
                    m["multiple_trip_runs"] = int(m["trips"] >= 2)
                    m["response_steps"] = len(steps[7:])
                    m["response_ns"] = sum(t["decision_ns"] for t in steps[7:])
                    timings[policy].extend(t["decision_ns"] for t in steps[7:])
                    totals[policy].update(m)
                    outcomes[policy] = [m[k] for k in ("survived", "compliant", "extended_compliant",
                                                       "trips", "steps", "line_restored", "immediate_failure")]
                if line >= 0:
                    cases.append([ep, line, outcomes])
    for policy, metrics in totals.items():
        times = sorted(timings[policy])
        metrics["median_ns"] = median(times)
        metrics["p95_ns"] = times[(95 * len(times) - 1) // 100]
        for key, idx in (("survival", 0), ("compliance", 1)):
            diff = Counter(r[policy][idx] - r["Passive"][idx] for _, _, r in cases)
            metrics[key + "_gain"] = diff[1]
            metrics[key + "_loss"] = diff[-1]
    return dict(sha256=hashes, controls=controls, totals=totals,
                fields=["survived", "compliant", "extended_compliant", "trips", "steps",
                        "line_restored", "immediate_failure"], cases=cases)


def verify(folder, n, unpack=None):
    result = summarize(folder, n, unpack)
    require(result == json.loads((folder / "summary.json").read_bytes()), "Summary or archive mismatch")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grid", type=int, choices=c.LINES)
    parser.add_argument("folder", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--pack", type=Path)
    modes.add_argument("--unpack", type=Path)
    args = parser.parse_args()
    if args.pack:
        pack(args.pack, args.folder, args.grid)
        report = summarize(args.folder, args.grid)
        (args.folder / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    else:
        report = verify(args.folder, args.grid, args.unpack)
    print(json.dumps(report["totals"]))
