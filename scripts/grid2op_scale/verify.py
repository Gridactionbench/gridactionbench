"""Recompute the larger-grid comparison from the exported observations."""

from argparse import ArgumentParser
from collections import Counter
import gzip
from hashlib import sha256
import json
from math import isfinite, isclose
from pathlib import Path

PANEL = ("Passive", "Topology24", "Switch24", "Constraint24", "Ranker6")
FACTORS = {"control":1., "mild":.9, "strong":.8}
PINS = json.loads(Path(__file__).with_name("pins.json").read_bytes())


def require(valid, reason):
    if not valid:
        raise ValueError(reason)


def read(folder, n, ep, case, policy):
    path = folder / f"{n}-{ep}-{case}-{policy}.json.gz"
    row = json.loads(gzip.decompress(path.read_bytes()))
    require((row["size"],row["episode"],row["case"],row["policy"]) == (n,ep,case,policy),
            "Wrong episode identity")
    return row


def check_state(state, n):
    gens, lines, loads, topo = {36:(22,59,37,177),118:(62,186,99,540)}[n]
    for key, size in (("rho",lines),("gen_p",gens),("topo_vect",topo),
                      ("line_status",lines),("load_p",loads),("load_q",loads)):
        require(len(state[key]) == size and all(isfinite(v) for v in state[key]), f"Invalid {key}")
    require(all(type(v) is bool for v in state["line_status"]), "Bad status")
    require(all(type(v) is int and v in (-1,1,2) for v in state["topo_vect"]), "Bad topology")
    spec = PINS["grids"][str(n)]
    for on, a, b in zip(state["line_status"], spec["origin"], spec["end"], strict=True):
        require((state["topo_vect"][a] > 0) == on == (state["topo_vect"][b] > 0),
                "Line endpoints disagree with status")
    require(all(r >= 0 and (on or r == 0) for r,on in zip(state["rho"],state["line_status"])),
            "Invalid loading")


def score(row):
    n, policy = row["size"], row["policy"]
    spec = PINS["grids"][str(n)]
    require(row["generators"] == spec["generators"] and row["limits"] == spec["ratings"],
            "Generator or thermal metadata changed")
    require(all(row[k] == v for k,v in spec["sources"][row["episode"]].items()), "Source mismatch")
    check_state(row["initial"], n)
    previous = row["initial"]["gen_p"]
    limits = row["generators"]
    require(len(row["limits"]) == len(row["initial"]["rho"]) and
            all(isfinite(x) and x > 0 for x in row["limits"]), "Bad initial ratings")
    require(all(row["initial"]["line_status"]) and max(row["initial"]["rho"]) <= 1, "Bad start")
    require(all(a-.001 <= p <= b+.001 for a,p,b in zip(limits["gen_pmin"],previous,
                                                       limits["gen_pmax"],strict=True)), "Initial generation")
    steps = row["steps"]
    require(0 < len(steps) <= 18 and (len(steps)==18 or steps[-1]["failed"]), "Truncated trace")
    result = Counter(episodes=1,steps=len(steps),survived=int(not steps[-1]["failed"]))
    for index, step in enumerate(steps, 1):
        require(all(type(step[k]) is bool for k in ("failed","inference","command","illegal","ambiguous")),
                "Invalid flag")
        require(type(step["decision_ns"]) is int and step["decision_ns"] >= 0, "Invalid latency")
        require(step["step"] == index and (not step["failed"] or index == len(steps)), "Bad termination")
        factor = FACTORS[row["case"]] if index >= 7 else 1
        require(all(isclose(a*factor,b,rel_tol=1e-6)
                    for a,b in zip(row["limits"],step["limits"],strict=True)), "Wrong limits")
        calls = step["calls"]
        require(type(calls) is int and type(step["inference"]) is bool, "Invalid counters")
        if policy not in ("PPO6","Ranker6"):
            require(not step["inference"], "Unexpected network inference")
        if policy == "Passive":
            require(not calls and not step["command"], "Passive intervention")
        elif policy == "Switch24":
            require(calls == 25, "Switch budget")
        elif policy in ("Ranker6","PPO6"):
            require(1 <= calls <= 7 and step["inference"] == (calls > 1), "Inference budget")
        else:
            require(1 <= calls <= 25, "Topology budget")
        require(len(set(step["trips"])) == len(step["trips"]) and
                all(0 <= t < len(row["limits"]) for t in step["trips"]), "Bad trip index")
        result["calls"] += calls
        result["inferences"] += step["inference"]
        result["commands"] += step["command"]
        result["trips"] += len(step["trips"])
        result["invalid"] += step["illegal"] or step["ambiguous"]
        state = step["state"]
        if step["failed"]:
            require(state is None, "Terminal state")
            continue
        check_state(state,n)
        require(all(not state["line_status"][i] for i in step["trips"]), "Connected tripped line")
        power = state["gen_p"]
        cap = sum(not lo-.001 <= p <= hi+.001 for p,lo,hi in
                  zip(power,limits["gen_pmin"],limits["gen_pmax"],strict=True))
        ramp = sum(active and not -down-.001 <= p-q <= up+.001 for p,q,down,up,active in
                   zip(power,previous,limits["gen_max_ramp_down"],limits["gen_max_ramp_up"],
                       limits["gen_redispatchable"],strict=True))
        require((cap,ramp)==(step["capacity"],step["ramp"]), "Wrong generator score")
        result["capacity_steps"] += int(cap > 0)
        result["ramp_steps"] += int(ramp > 0)
        result["overloaded_steps"] += int(max(state["rho"]) > 1)
        previous = power
    result["compliant"] = int(result["survived"] and not any(result[k] for k in
                              ("trips","invalid","capacity_steps","ramp_steps","overloaded_steps")))
    return result


def recompute(folder):
    manifest = json.loads((folder/"manifest.json").read_bytes())
    require(manifest == PINS["manifest"], "Manifest differs from the pinned benchmark")
    require(len(list(folder.glob("*.json.gz"))) == 66, "Unexpected trace count")
    require(manifest["grids"] == {"36":"l2rpn_neurips_2020_track1","118":"l2rpn_idf_2023"},
            "Wrong grid identities")
    require(manifest["ppo_revision"] == "05d6e2f6219449a55f3378d62743cbff85e245b0",
            "Wrong PPO revision")
    require(manifest["factors"]==FACTORS and manifest["seed"]==42 and manifest["event"]==7
            and manifest["horizon"]==18, "Protocol mismatch")
    require(manifest["ranker_sha256"] == sha256(Path(__file__).with_name("ranker.json").read_text().encode()).hexdigest(),
            "Ranker mismatch")
    totals = {}
    for n in (36,118):
        panel = PANEL + (("PPO6",) if n == 36 else ())
        groups = {c: {p: Counter() for p in panel} for c in (*FACTORS,"stress")}
        names = set()
        for ep in range(2):
            ref = read(folder,n,ep,"control","Passive")
            names.add(ref["name"])
            for case in FACTORS:
                for policy in panel:
                    row = read(folder,n,ep,case,policy)
                    control = read(folder,n,ep,"control",policy)
                    require(prefix(row) == prefix(control), "Different pre-event trajectory")
                    require(all(row[k] == ref[k] for k in ("name","initial","source","limits","generators")),
                            "Unpaired inputs")
                    for s,t in zip(row["steps"],ref["steps"]):
                        if s["state"] and t["state"]:
                            for field in ("load_p","load_q"):
                                require(all(isclose(a,b,abs_tol=1e-4) for a,b in
                                            zip(s["state"][field],t["state"][field],strict=True)),
                                        "Unpaired demand")
                    metrics = score(row)
                    groups[case][policy].update(metrics)
                    if case != "control":
                        groups["stress"][policy].update(metrics)
        require(len(names)==2, "Repeated source")
        totals[str(n)] = groups
    return totals


def prefix(row):
    return [{k:v for k,v in step.items() if k != "decision_ns"} for step in row["steps"][:6]]


def verify(folder):
    totals = recompute(folder)
    require(json.loads((folder/"summary.json").read_bytes()) == totals, "Stored summary mismatch")
    return totals


def event_summary(folder):
    """Retain the full-episode score and locate first failures relative to the event."""
    totals = verify(folder)
    result = {}
    for size, groups in totals.items():
        for policy in groups["stress"]:
            count = Counter(runs=0, pre=0, eligible=0, new=0, stress_only=0)
            for ep in range(2):
                control = read(folder, int(size), ep, "control", policy)
                for case in ("mild", "strong"):
                    row = read(folder, int(size), ep, case, policy)
                    pre = any(s["failed"] or s["capacity"] or s["ramp"] or s["trips"] or
                              s["illegal"] or s["ambiguous"] or max(s["state"]["rho"]) > 1
                              for s in row["steps"][:6])
                    failed = not score(row)["compliant"]
                    count.update(runs=1, pre=int(pre), eligible=int(not pre),
                                 new=int(not pre and failed),
                                 stress_only=int(score(control)["compliant"] and failed))
            result.setdefault(size, {})[policy] = count
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--events", action="store_true")
    args = parser.parse_args()
    print(json.dumps((event_summary if args.events else verify)(args.folder), indent=2))
