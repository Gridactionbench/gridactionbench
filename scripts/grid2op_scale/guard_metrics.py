"""Recompute all historical guard comparisons from the archived trajectories."""
import argparse
import json
from . import contingency as c, crosscheck, guard_report
from .dqn_report import BASE, OUT
from .verify import require


def compare(cases, policy, reference):
    wins = losses = 0
    for _, _, rows in cases:
        diff = rows[policy][1] - rows[reference][1]
        wins += int(diff > 0)
        losses += int(diff < 0)
    return dict(reference=reference, wins=wins, losses=losses,
                delta_pp=round(100*(wins-losses)/len(cases), 3))


def audit(n, publish=False):
    folder = BASE.parent / str(n)
    data = guard_report.summarize(folder, n, c.POLICIES[n])
    if n == 36:
        extra = guard_report.verify()
        for (ep, line, rows), (e, l, other) in zip(data["cases"], extra["cases"], strict=True):
            require((ep,line) == (e,l), "Unmatched DDDQN cases")
            rows.update(other)
        for ep, controls in extra["controls"].items():
            data["controls"][ep].update(controls)
        data["totals"].update(extra["totals"])
        data["dddqn_sha256"] = extra["sha256"]
    for p, m in data["totals"].items():
        require(m["episodes"] == len(data["cases"]) == 2*c.LINES[n], "Missing cases")
        m["vs_passive"] = compare(data["cases"], p, "Passive")
        if p.endswith("-learned"):
            m["vs_fixed"] = compare(data["cases"], p, p.replace("-learned","-fixed"))
    path = folder / "guard" / "summary.json"
    if publish:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, indent=2)
            stream.write("\n")
    require(data == json.loads(path.read_bytes()), "Incorrect guard comparison")
    count = crosscheck.check(folder / "guard", n)
    if n == 36:
        count += crosscheck.check(OUT / "guard", n)
    require(count == sum(m["reruns"] for m in data["totals"].values()) +
            sum(bool(m["vetoes"]) for r in data["controls"].values() for m in r.values()),
            "Missing independent check")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    for grid in c.LINES:
        result = audit(grid, args.publish)
        for policy, metrics in result["totals"].items():
            print(grid, policy, *(metrics[k] for k in ("reruns","survived","compliant","extended_compliant",
                  "compliant_gain","compliant_loss")), metrics.get("vs_fixed"),
                  [r[policy]["compliant"] for r in result["controls"].values()], flush=True)
