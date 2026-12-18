"""Audit every scaling run against the frozen validation starts and baselines."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import lzma
from pathlib import Path
from statistics import median

from . import contingency as c, contingency_report as report, ranker_scaling as s, validation as v
from .gate_review import veto
from .guard_metrics import compare
from .verify import require


def checked(row, job, line):
    proposals = []
    vetoes = 0
    for step in row["steps"]:
        action = dict(step["audit"])
        if "vetoed" in action:
            require(action["issued"] == [] and action["selected"] == -1, "Veto issued a command")
            action["selected"], action["issued"] = action.pop("vetoed")
            require(veto(action), "Invalid veto")
            vetoes += 1
        else:
            require(not veto(action), "Missed veto")
        proposals.append(dict(step, audit=action))
    metrics = c.check(dict(row, steps=proposals), job, line)
    metrics["commands"] -= vetoes
    metrics["vetoes"] = vetoes
    return metrics


def differences(row, small):
    """Compare choices only while both controllers share the same history."""
    changed = False
    for current, ref in zip(row["steps"], small["steps"]):
        require(current["step"] == ref["step"], "Misaligned response")
        a, b = current["audit"], ref["audit"]
        changed |= {x["id"] for x in a["candidates"]} != {x["id"] for x in b["candidates"]}
        if a["issued"] != b["issued"]:
            return int(changed), 1
        require(current["state"] == ref["state"], "Unexplained state change")
    require(len(row["steps"]) == len(small["steps"]), "Unexplained termination")
    return int(changed), 0


def training():
    info = json.loads((s.OUT/"training.json").read_bytes())
    for path, key in ((Path(s.__file__), "trainer"), (Path(s.__file__).with_name("ranker_data.py"), "generator"),
                      (s.OUT/"models.json","models"), (v.split.DEST,"split")):
        require(v.split.digest(path) == info[key], "Training provenance changed")
    require(len(set(info["block_sha256"])) == len(info["block_sha256"]) == 50, "Wrong training blocks")
    models = json.loads((s.OUT/"models.json").read_bytes())
    require(list(models) == s.labels(), "Wrong model roster")
    require(models["S-42"] == json.loads(Path(s.__file__).with_name("ranker.json").read_bytes()),
            "Baseline model changed")
    for size, count in s.SIZES.items():
        info_size = info["stats"][size]
        require(info_size["states"] == count and info_size["examples"] == count*24 and
                info_size["synthetic"] == max(0,count-720), "Wrong budget")
        for seed in s.SEEDS:
            model = models[f"{size}-{seed}"]
            require(model["samples"] == count*24 and len(model["head"]) == 64, "Wrong model")
            for key in ("weights","bias","source"):
                require(model[key] == models[f"S-{seed}"][key], "Changed features or source")
    return info


def summarize():
    training()
    jobs = list(v.jobs(v.verify_manifest()))
    files = {s.trace_path(*task[:3]) for task in jobs}
    require(files == set(s.OUT.glob("*.xz")) and len(files) == len(jobs) == 12, "Wrong archive set")
    original = json.loads((v.OUT/"summary.json").read_bytes())
    result = dict(training_sha256=v.split.digest(s.OUT/"training.json"),
                  sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in sorted(files)},
                  fields=["survived","compliant","extended_compliant"], grids={})
    for n in c.LINES:
        totals = {p:Counter() for p in s.labels()}
        times = {p:[] for p in totals}
        cases, controls = [], {}
        for grid, ep, offset, stamp, _ in jobs:
            if grid != n:
                continue
            key = f"{ep}-{offset}"
            orig = v.path(n, ep, offset)
            require(sha256(orig.read_bytes()).hexdigest() == original["sha256"][orig.name], "Changed reference")
            with lzma.open(orig) as old, lzma.open(s.trace_path(n, ep, offset)) as new:
                for line, before, raw in zip(v.lines(n), old, new, strict=True):
                    base, changes = json.loads(before)
                    panel = json.loads(raw)
                    require(list(panel) == s.labels(), "Incomplete model set")
                    ref = changes.get(s.POLICY, base[s.POLICY])
                    require(report.clean(panel["S-42"]["steps"]) == report.clean(ref["steps"]),
                            "Original validation did not reproduce")
                    outcomes = {}
                    for p, row in list(panel.items()) + [(k, changes.get(k,base[k])) for k in ("Passive","Ranker6-fixed")]:
                        job = n, ep, offset, "outage" if line >= 0 else "control", p if p not in panel else s.POLICY
                        require(row["timestamp"] == stamp and row["initial"] == ref["initial"] and
                                report.clean(row["steps"][:7]) == report.clean(ref["steps"][:7]), "Unpaired case")
                        m = checked(row, job, line)
                        outcomes[p] = [m[k] for k in result["fields"]]
                        if line >= 0 and p in panel:
                            totals[p].update(m)
                            shortlist, command = differences(row, panel["S-"+p.split("-")[1]])
                            totals[p].update(changed_shortlist=shortlist, changed_command=command)
                            times[p].extend(t["decision_ns"] for t in row["steps"][7:])
                    if line < 0:
                        controls[key] = outcomes
                    else:
                        cases.append([key,line,outcomes])
        require(len(cases) == 18 and len(controls) == 6, "Missing windows")
        for p, m in totals.items():
            seed = p.split("-")[1]
            m["vs_small"] = compare(cases, p, "S-"+seed)
            m["vs_passive"] = compare(cases, p, "Passive")
            m["vs_fixed"] = compare(cases, p, "Ranker6-fixed")
            m["control_passes"] = sum(r[p][1] for r in controls.values())
            m["median_response_ms"] = median(times[p])/1e6
            m["response_steps"] = len(times[p])
        result["grids"][str(n)] = dict(totals=totals,cases=cases,controls=controls)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    data = summarize()
    path = s.OUT/"summary.json"
    if args.publish:
        s.write(path, data)
    require(data == json.loads(path.read_bytes()), "Scaling results changed")
    for n, grid in data["grids"].items():
        for name,m in grid["totals"].items():
            print(n,name,*(m[k] for k in ("compliant","survived","extended_compliant","control_passes",
                                         "commands","inferences")),m["vs_small"])
