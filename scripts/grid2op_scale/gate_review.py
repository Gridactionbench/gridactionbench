"""Count local forecast tradeoffs without inferring alternative trajectory outcomes."""
from collections import Counter
import json
import lzma
from pathlib import Path


def review(folder):
    counts = {}
    for path in sorted(folder.glob("*.jsonl.xz")):
        with lzma.open(path) as stream:
            for raw in stream:
                for name, row in json.loads(raw).items():
                    if name == "Passive":
                        continue
                    kind = "control" if row["line"] == -1 else "outage"
                    m = counts.setdefault(kind, {}).setdefault(name, Counter())
                    m["runs"] += 1
                    affected = False
                    for step in row["steps"][7:]:
                        a = step["audit"]
                        if not a["issued"]:
                            continue
                        m["commands"] += 1
                        if veto(a):
                            affected = True
                            m["tradeoffs"] += 1
                            if step["failed"]:
                                m["immediate_failures"] += 1
                            elif max(step["state"]["rho"]) > 1:
                                m["actual_overloads"] += 1
                    m["affected_runs"] += int(affected)
    return counts


def veto(a):
    if not a["issued"]:
        return False
    noop = a["candidates"][0]
    selected = next(c for c in a["candidates"] if c["id"] == a["selected"])
    return ("peak" in noop and noop["trips"] == selected["trips"] == 0
            and noop["peak"] <= 1 < selected["peak"] and selected["errors"] < noop["errors"])


if __name__ == "__main__":
    for panel in ("36", "118", "dddqn"):
        print(panel, review(Path("docs/benchmark/grid2op-n1") / panel), flush=True)
