"""Derive matched comparisons from independently scored transfer traces."""
from collections import Counter
from pathlib import Path

from . import audit, icaps


def comparisons(folder):
    groups = icaps.verify(folder)["totals"]["36"]
    flags = {}
    for job in icaps.JOBS:
        _, ep, offset, case, policy = job
        if case != "control":
            row = audit.read(folder, job)
            flags[ep, offset, case, policy] = audit.score(
                row, job, source_name=icaps.NAMES[ep])["compliant"]
    for label in ("control", "stress"):
        totals = Counter()
        for metrics in groups[label].values():
            totals.update(metrics)
        print(label, totals)
    for policy, row in groups["stress"].items():
        pair = Counter()
        if "-" in policy:
            reference = policy.split("-")[0] + "-learned"
            for (ep, offset, case, name), value in flags.items():
                if name == policy:
                    pair[flags[ep, offset, case, reference] - value] += 1
        columns = [policy, groups["control"][policy]["compliant"], row["survived"],
                   row["compliant"], row["extended_compliant"], row["stress_only_violation"],
                   row["calls"], f"{pair[1]} / {pair[-1]}" if pair else "-"]
        print("|", " | ".join(map(str, columns)), "|")


if __name__ == "__main__":
    comparisons(Path("docs/benchmark/grid2op-icaps"))
