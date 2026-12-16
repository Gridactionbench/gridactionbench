"""Score validation traces, retaining matched no-outage controls and both decision rules."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import lzma
from statistics import median

from . import contingency as c, contingency_report as report, guard_report, validation as v
from .gate_review import veto
from .guard_metrics import compare
from .verify import require


def records(task, folder=v.OUT):
    n, ep, offset, stamp, policies = task
    with lzma.open(folder / v.path(n, ep, offset).name) as stream:
        for line, raw in zip(v.lines(n), stream, strict=True):
            base, changes = json.loads(raw)
            require(list(base) == policies, "Wrong policy panel")
            expected = {p for p, row in base.items() if any(veto(t["audit"]) for t in row["steps"])}
            require(set(changes) == expected, "Missing or unexpected rerun")
            if line == -1:
                control = base["Passive"]
            for p, ref in base.items():
                job = n, ep, offset, "control" if line < 0 else "outage", p
                guarded = changes.get(p, ref)
                for row in (ref, guarded):
                    require(row["timestamp"] == stamp and row["initial"] == control["initial"] and
                            report.clean(row["steps"][:6]) == report.clean(control["steps"][:6]) and
                            report.clean(row["steps"][6:7]) == report.clean(base["Passive"]["steps"][6:7]),
                            "Different starts or event")
                before = c.check(ref, job, line)
                after = guard_report.checked(guarded, ref, job, line)
                require(bool(after["vetoes"]) == (p in changes), "Missing veto")
                yield line, p, before, after, [t["decision_ns"] for t in guarded["steps"][7:]]


def summarize():
    manifest = v.verify_manifest()
    return score_panel(manifest, list(v.jobs(manifest)), v.OUT, v.Path(v.__file__))


def score_panel(manifest, jobs, folder, runner):
    paths = [folder / v.path(*task[:3]).name for task in jobs]
    require(len(set(paths)) == len(jobs) and set(paths) == set(folder.glob("*.xz")), "Wrong runs")
    result = dict(split=v.split.digest(v.split.DEST), runner=v.split.digest(runner),
                  sha256={f.name:sha256(f.read_bytes()).hexdigest() for f in paths}, grids={})
    for grid, spec in manifest["grids"].items():
        totals = {p:Counter() for p in spec["policies"]}
        timings = {p:[] for p in totals}
        cases, controls = [], {}
        for task in jobs:
            n, ep, offset = task[:3]
            if str(n) != grid:
                continue
            key = f"{ep}-{offset}"
            controls[key] = {}
            for line, p, before, after, times in records(task, folder):
                if line == -1:
                    controls[key][p] = [before["compliant"], after["compliant"], after["vetoes"]]
                    continue
                if p == "Passive":
                    cases.append([key, line, {}])
                cases[-1][2][p] = [after["survived"], after["compliant"], after["extended_compliant"],
                                   before["survived"], before["compliant"], after["vetoes"]]
                m = totals[p]
                m.update(after)
                m.update(original_compliant=before["compliant"], original_survived=before["survived"],
                         gains=int(after["compliant"] > before["compliant"]),
                         losses=int(after["compliant"] < before["compliant"]),
                         reruns=int(bool(after["vetoes"])), clean_control=controls[key][p][1],
                         stress_only=int(controls[key][p][1] and not after["compliant"]))
                timings[p].extend(times)
        for p, m in totals.items():
            require(m["episodes"] == len(cases) > 0, "Wrong denominator")
            m["vs_passive"] = compare(cases, p, "Passive")
            if p.endswith("-learned"):
                m["vs_fixed"] = compare(cases, p, p.replace("-learned","-fixed"))
            m["response_steps"] = len(timings[p])
            m["median_ms"] = median(timings[p])/1e6 if timings[p] else None
        result["grids"][grid] = dict(totals=totals, cases=cases, controls=controls)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true")
    data = summarize()
    path = v.OUT / "summary.json"
    if parser.parse_args().publish:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, indent=2)
            stream.write("\n")
    require(data == json.loads(path.read_bytes()), "Validation changed")
    for n, panel in data["grids"].items():
        for p, m in panel["totals"].items():
            print(n, p, *(m.get(k,0) for k in ("original_compliant","compliant","original_survived",
                  "survived","reruns","gains","losses","clean_control","extended_compliant","median_ms")))
