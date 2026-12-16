"""Offline audit of the 36-substation DDDQN extension against the original cases."""
from collections import Counter
from hashlib import sha256
import json
import lzma
from pathlib import Path
from statistics import median

from . import contingency as c, contingency_report as report
from .verify import require

BASE = Path("docs/benchmark/grid2op-n1/36")
OUT = BASE.parent / "dddqn"
POLICIES = ("DDDQN6-fixed", "DDDQN6-learned")


def records():
    ref = json.loads((BASE / "summary.json").read_bytes())
    for ep, lines, name in report.chunks(36):
        require(sha256((BASE / name).read_bytes()).hexdigest() == ref["sha256"][name], "Baseline changed")
        with lzma.open(BASE / name) as original, lzma.open(OUT / name) as extension:
            for line, raw, extra in zip(lines, original, extension, strict=True):
                yield ep, line, json.loads(raw), json.loads(extra)


def summarize():
    manifest = json.loads((OUT / "manifest.json").read_bytes())
    require(manifest["revision"] == "fdb01cc42253e948562453d2fb3249fe1ded37e0" and
            manifest["weights"] == {
                "models/DDDQN.h5": "1ffb8efa005f5f401819743270d0cb424a8e92fb60a2412aac8d2503099a12c8",
                "track1_885_actions.npz": "db5b79f6461b199c03a4db512759e8b9f0590b98b68f1a9dce65a8d5b845fff7",
            }, "Wrong model provenance")
    require(manifest["policies"] == list(POLICIES) and
            manifest["baseline"] == sha256((BASE / "summary.json").read_text().encode()).hexdigest(),
            "Wrong panel or baseline")
    require(manifest["code"] == {name: sha256(Path(__file__).with_name(name).read_text().encode()).hexdigest()
                                 for name in ("dddqn.py", "dqn_panel.py")}, "Wrong implementation")
    hashes = {p.name: sha256(p.read_bytes()).hexdigest() for p in OUT.glob("*.xz")}
    require(set(hashes) == {name for _, _, name in report.chunks(36)}, "Wrong archives")
    totals = {p: Counter() for p in POLICIES}
    timings = {p: [] for p in POLICIES}
    controls, cases = {}, []
    for ep, line, original, rows in records():
        require(list(rows) == list(POLICIES), "Missing or extra policy")
        ref = original["Passive"]
        if line < 0:
            control = ref
            controls[str(ep)] = {}
        outcomes = {}
        for policy, row in rows.items():
            job = 36, ep, 0, "outage" if line >= 0 else "control", policy
            m = c.check(row, job, line)
            steps = row["steps"]
            require(row["initial"] == ref["initial"] and row["timestamp"] == ref["timestamp"] and
                    report.clean(steps[:7]) == report.clean(ref["steps"][:7]), "Different event")
            for step, normal in zip(steps, control["steps"]):
                if step["state"]:
                    require(all(step["state"][k] == normal["state"][k] for k in ("load_p", "load_q")),
                            "Different demand")
            if line < 0:
                controls[str(ep)][policy] = dict(m)
                continue
            m["stress_only_violation"] = int(controls[str(ep)][policy]["compliant"] and not m["compliant"])
            m["immediate_failure"] = int(steps[6]["failed"])
            m["trip_runs"] = int(m["trips"] > 0)
            timings[policy].extend(t["decision_ns"] for t in steps[7:])
            totals[policy].update(m)
            outcomes[policy] = [m["survived"], m["compliant"], m["extended_compliant"]]
        if line >= 0:
            for p in ("Passive", "PPO6-learned"):
                m = c.check(original[p], (36, ep, 0, "outage", p), line)
                outcomes[p] = [m["survived"], m["compliant"], m["extended_compliant"]]
            cases.append([ep, line, outcomes])
    pairs = {}
    for policy in (*POLICIES, "Passive", "PPO6-learned"):
        if policy in totals:
            times = sorted(timings[policy])
            totals[policy].update(response_steps=len(times), median_ns=median(times),
                                  p95_ns=times[(95 * len(times) - 1) // 100])
        if policy != POLICIES[1]:
            pairs[policy] = {}
            for idx, label in enumerate(("survival", "compliance")):
                diff = Counter(r[POLICIES[1]][idx] - r[policy][idx] for _, _, r in cases)
                pairs[policy][label] = dict(gains=diff[1], losses=diff[-1], ties=diff[0])
    return dict(sha256=hashes, controls=controls, totals=totals, learned_vs=pairs,
                fields=["survived", "compliant", "extended_compliant"], cases=cases)


def verify():
    result = summarize()
    require(result == json.loads((OUT / "summary.json").read_bytes()), "Wrong scores or hashes")
    return result


if __name__ == "__main__":
    path = OUT / "summary.json"
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true")
    publish = parser.parse_args().publish
    data = summarize() if publish else verify()
    if publish:
        with path.open("x") as stream:
            json.dump(data, stream, indent=2)
            stream.write("\n")
    print(data["totals"], data["learned_vs"])
