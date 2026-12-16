"""Independently verify private traces and release only aggregate statistics."""

import argparse
import gzip
import json
from math import isclose
from pathlib import Path

import grid2op

from . import protocol as rules
from .check_pilot import require, verify_trace
from .paired import paired_compliance
from .transfer import CASES, DAYS, NAMES, PRIVATE, SOURCE, fixture, profiles, rows, validate


def inputs(folder, selection):
    data = Path(grid2op.__file__).parent / "data"
    dev = set().union(*(profiles(data / rules.ENVIRONMENT / "chronics" / ep) for ep in rules.SOURCES))
    seen = set()
    expected = {}
    for day in DAYS:
        source = data / SOURCE / "chronics" / day
        start = selection["assignment"][day]["offset"]
        active = profiles(source)[start:start+37]
        require(len(active) == 37 and not set(active) & (dev | seen), "Profile overlap")
        seen.update(active)
        expected[day] = {}
        for p in source.glob("*.csv.bz2"):
            header, *raw = rows(p)
            window = [header] + raw[start:start+48]
            for case in CASES:
                require(rows(fixture(folder,case) / "chronics" / day / p.name) == window,
                        "Source window mismatch")
            field = p.name.split(".")[0]
            if field in ("load_p","load_q"):
                names = header.split(";")
                order = sorted(range(len(names)), key=lambda i: int(names[i].split("_")[-1]))
                expected[day][field] = [[float(line.split(";")[i]) for i in order] for line in window[1:]]
        schedule = rows(fixture(folder,"maintenance") / "chronics" / day / "maintenance.csv.bz2")
        require(len(schedule) == 49, "Incomplete maintenance schedule")
        for i, line in enumerate(schedule[1:]):
            target = selection["assignment"][day]["line"]
            require(list(map(int, line.split(";"))) == [int(i >= rules.EVENT and j == target)
                                                        for j in range(20)], "Wrong outage schedule")
    return expected


def aggregate(records):
    fields = ("survived", "compliant", "steps", "steps_with_overload", "automatic_line_trips",
              "capacity_violation_steps", "ramp_violation_steps", "non_noop_commands",
              "illegal_actions", "ambiguous_actions", "simulator_lookahead_calls")
    return dict(episodes=len(records), **{k: sum(r[k] for r in records) for k in fields})


def report(folder, commitment):
    m = validate(folder)
    require(rules.digest(m) == commitment, "Selection commitment mismatch")
    require(m["source"] == SOURCE and m["horizon"] == 36, "Protocol mismatch")
    expected = inputs(folder, m)
    scores = {}
    for day in DAYS:
        initial = None
        for case in CASES:
            meta = rules.specification(case)
            if case == "maintenance":
                meta["outage_line"] = m["assignment"][day]["line"]
            for policy in NAMES:
                path = folder / case / f"{day}-{policy}.json.gz"
                record = json.loads(gzip.decompress(path.read_bytes()))
                trace = record["trace"]
                verify_trace(meta, trace, policy, record["summary"])
                require(initial is None or initial == trace["initial"], "Unpaired initial state")
                initial = trace["initial"]
                for i, state in enumerate([initial, *trace["steps"]]):
                    if state.get("game_over"):
                        continue
                    for field, series in expected[day].items():
                        require(all(isclose(x,y,abs_tol=1e-4) for x,y in
                                    zip(state[field], series[i], strict=True)), "Observed load mismatch")
                scores[day,case,policy] = record["summary"]
    groups = {case: [case] for case in CASES}
    groups["stress"] = CASES[1:]
    totals = {group: {policy: aggregate([scores[d,c,policy] for d in DAYS for c in conditions])
                      for policy in NAMES} for group, conditions in groups.items()}
    paired = {}
    for policy in NAMES[:-1]:
        paired[policy] = paired_compliance([
            [scores[d,c,NAMES[-1]]["compliant"] - scores[d,c,policy]["compliant"]
             for c in CASES[1:]] for d in DAYS])
    return dict(selection_sha256=commitment, replay_of=m.get("replay_of"),
                versions=m["versions"], code=m["code"],
                source_days=len(DAYS), verified_runs=len(scores), totals=totals,
                constraint_greedy_vs=paired)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edition")
    parser.add_argument("commitment")
    args = parser.parse_args()
    require(args.edition.replace("-", "").replace("_", "").isalnum(), "Invalid edition")
    print(json.dumps(report(PRIVATE / args.edition, args.commitment), indent=2))
