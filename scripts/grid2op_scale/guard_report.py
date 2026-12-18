"""Audit the exploratory veto arm and its unchanged matched trajectories."""
from collections import Counter
from hashlib import sha256
import json
import lzma

from . import contingency as c, contingency_report as report, dqn_report as original
from .gate_review import veto
from .verify import require

FOLDER = original.OUT / "guard"


def checked(row, original_row, job, line):
    proposed = []
    triggers = []
    for t in row["steps"]:
        a = dict(t["audit"])
        if "vetoed" in a:
            require(a["issued"] == [] and a["selected"] == -1, "Veto must issue no-op")
            a["selected"], a["issued"] = a.pop("vetoed")
            require(veto(a), "Invalid veto")
            triggers.append(t["step"])
        else:
            require(not veto(a), "Missed veto")
        proposed.append(dict(t, audit=a))
    if triggers:
        end = triggers[0]
        require(row["timestamp"] == original_row["timestamp"] and row["initial"] == original_row["initial"]
                and report.clean(proposed[:end-1]) == report.clean(original_row["steps"][:end-1])
                and proposed[end-1]["audit"] == original_row["steps"][end-1]["audit"],
                "Different decision before first veto")
    m = c.check(dict(row, steps=proposed), job, line)
    m["commands"] -= len(triggers)
    m["vetoes"] = len(triggers)
    return m


def summarize(base_folder=original.OUT, n=36, policies=original.POLICIES):
    folder = base_folder / "guard"
    totals = {p: Counter() for p in policies}
    controls, hashes, cases = {}, {}, []
    primary = json.loads((base_folder / "summary.json").read_bytes())
    require({p.name for p in folder.glob("*.xz")} == set(primary["sha256"]), "Wrong files")
    for ep, lines, name in report.chunks(n):
        hashes[name] = sha256((folder / name).read_bytes()).hexdigest()
        require(sha256((base_folder / name).read_bytes()).hexdigest() == primary["sha256"][name],
                "Changed original")
        with lzma.open(base_folder / name) as old, lzma.open(folder / name) as new:
            for line, base_data, guard_data in zip(lines, old, new, strict=True):
                base, changed = json.loads(base_data), json.loads(guard_data)
                require(set(base) == set(policies), "Wrong policies")
                expected = {p for p, r in base.items() if any(veto(t["audit"]) for t in r["steps"])}
                require(set(changed) == expected, "Incomplete paired rerun")
                outcomes = {}
                for p, ref in base.items():
                    job = n, ep, 0, "outage" if line >= 0 else "control", p
                    before = c.check(ref, job, line)
                    after = checked(changed.get(p, ref), ref, job, line)
                    require(bool(after["vetoes"]) == (p in expected), "No intervention")
                    if line == -1:
                        controls.setdefault(str(ep), {})[p] = dict(after)
                        continue
                    for k in ("survived", "compliant"):
                        after[k + "_gain"] = int(after[k] > before[k])
                        after[k + "_loss"] = int(after[k] < before[k])
                    after["reruns"] = int(p in changed)
                    totals[p].update(after)
                    outcomes[p] = [after[k] for k in ("survived", "compliant", "extended_compliant", "vetoes")]
                if line >= 0:
                    cases.append([ep, line, outcomes])
    return dict(sha256=hashes, controls=controls, totals=totals, cases=cases,
                fields=["survived", "compliant", "extended_compliant", "vetoes"])


def verify():
    result = summarize()
    require(result == json.loads((FOLDER / "summary.json").read_bytes()), "Wrong guard results")
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true")
    if parser.parse_args().publish:
        data = summarize()
        with (FOLDER / "summary.json").open("x") as stream:
            json.dump(data, stream, indent=2)
            stream.write("\n")
    print(verify()["totals"])
