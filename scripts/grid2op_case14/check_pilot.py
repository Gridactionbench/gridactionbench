"""Verify a protocol-v2 case directory using only the Python standard library."""

import argparse
import gzip
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import median

if __package__:
    from . import protocol as rules
else:
    import protocol as rules


ORIGIN = [0,1,4,5,6,10,15,24,25,26,36,37,42,48,52,16,17,22,32,39]
END = [3,19,9,13,20,14,21,44,47,50,41,54,45,51,55,31,38,27,34,33]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def verify_manifest(m, expected_case=None):
    spec = rules.specification(m["scenario"], m["smoke"])
    require(set(m) == set(spec) | {"backend", "python", "versions", "parameters",
                                   "fixture_sha256", "effective_sha256"}, "Unexpected manifest fields")
    if expected_case is not None:
        require(m["scenario"] == expected_case, "Wrong scenario")
    for key, value in spec.items():
        require(m[key] == value, f"Unexpected {key}")
    pins = json.loads(Path(__file__).with_name("pins.json").read_bytes())
    require(rules.digest(m["fixture_sha256"]) == pins["baseline"], "Source fixtures changed")
    require(rules.digest(m["effective_sha256"]) == pins[m["scenario"]], "Wrong scenario inputs")
    require(rules.digest(m["parameters"]) == pins["parameters"], "Changed simulator rules")
    versions = pins["versions"]
    require(m["backend"] in ("LightSimBackend", "PandaPowerBackend"), "Unknown backend")
    if m["backend"] == "PandaPowerBackend":
        versions.pop("lightsim2grid")
    require(m["versions"] == versions, "Changed simulator dependencies")


def vector(values, size, name):
    require(isinstance(values, list) and len(values) == size and
            all(type(x) in (int, float) and isfinite(x) for x in values), f"Invalid {name}")


def state(record, initial=False):
    status = record["line_status"]
    topology = record["topo_vect" if initial else "topology"]
    require(len(status) == 20 and all(type(x) is bool for x in status), "Invalid line status")
    require(len(topology) == 57 and all(type(x) is int and x in (-1,1,2) for x in topology),
            "Invalid topology")
    for on, a, b in zip(status, ORIGIN, END):
        require((topology[a] > 0) == on == (topology[b] > 0), "Line/topology mismatch")
    if not initial and record["game_over"]:
        require(all(record[k] is None for k in ("rho","gen_p","load_p","load_q")),
                "Failed state contains solved data")
        return
    for key, size in (("rho",20), ("gen_p",6), ("load_p",11), ("load_q",11)):
        vector(record[key], size, key)
    require(all(x >= 0 and (on or x == 0) for x,on in zip(record["rho"],status)),
            "Invalid loading")
    if initial:
        vector(record["gen_v"], 6, "gen_v")
        require(all(status) and max(record["rho"]) <= 1 and not rules.violations(record["gen_p"])[0],
                "Infeasible initial observation")


def verify_trace(m, trace, policy, summary):
    initial, steps = trace["initial"], trace["steps"]
    state(initial, True)
    require(0 < len(steps) <= m["horizon_steps"], "Invalid trace length")
    for i, s in enumerate(steps, 1):
        require(s["step"] == i, "Nonconsecutive steps")
        for k in ("done","game_over","controller_command","illegal","ambiguous"):
            require(type(s[k]) is bool, f"Invalid {k}")
        for k in ("decision_ns","lookahead_calls"):
            require(type(s[k]) is int and s[k] >= 0, f"Invalid {k}")
        require(s["done"] == s["game_over"] == (not any(s["line_status"])), "Bad terminal state")
        require(not s["done"] or i == len(steps), "Step after failure")
        state(s)
        trips = s["automatic_trips"]
        require(isinstance(trips, list) and len(set(trips)) == len(trips) and
                all(type(j) is int and 0 <= j < 20 and not s["line_status"][j] for j in trips),
                "Invalid automatic trip")
        factor = m["rating_factor"] if i >= rules.EVENT else 1
        require(s["thermal_limits_a"] == [x*factor for x in rules.LIMITS], "Wrong thermal limits")
        if m["outage_line"] is not None and (i == rules.EVENT or
                (i > rules.EVENT and m["scenario"] == "maintenance")):
            require(not s["line_status"][m["outage_line"]], "Missing scheduled outage")
        if policy == rules.AGENTS[0]:
            require(not s["controller_command"] and not s["lookahead_calls"], "Unexpected passive action")
        elif policy == "PowerLineSwitch":
            require(s["lookahead_calls"] == 21, "Incorrect switching lookahead count")
        elif policy == "ConstraintGreedy":
            require(s["lookahead_calls"] in (1, 179), "Incorrect constrained lookahead count")
        else:
            require(policy == "TopologyGreedy", "Unknown controller")
            require(s["lookahead_calls"] == 179, "Incorrect lookahead count")
    failed = steps[-1]["game_over"]
    require(failed or len(steps) == m["horizon_steps"], "Incomplete episode")
    solved = steps[:-1] if failed else steps
    excess = [x-1 for s in solved for x in s["rho"] if x > 1]
    times = [s["decision_ns"] for s in steps]
    # Independently count generator violations, including the transition from reset.
    previous = initial["gen_p"]
    cap = ramp = 0
    limits = m["generator_limits"]
    for s in solved:
        power = s["gen_p"]
        cap += any(p > hi + rules.EPS or p < lo - rules.EPS
                   for p,lo,hi in zip(power, limits["gen_pmin"], limits["gen_pmax"]))
        ramp += any(p-q > up + rules.EPS or q-p > down + rules.EPS
                    for p,q,up,down,active in zip(power, previous, limits["gen_max_ramp_up"],
                                                 limits["gen_max_ramp_down"], limits["gen_redispatchable"])
                    if active)
        previous = power
    expected = dict(termination="grid_failure" if failed else "horizon_completed",
                    steps=len(steps), steps_with_ac_state=len(solved),
                    steps_with_overload=sum(max(s["rho"]) > 1 for s in solved),
                    overloaded_line_steps=len(excess),
                    max_loading_ratio=max((max(s["rho"]) for s in solved), default=None),
                    illegal_actions=sum(s["illegal"] for s in steps),
                    ambiguous_actions=sum(s["ambiguous"] for s in steps),
                    automatic_line_trips=sum(len(s["automatic_trips"]) for s in steps),
                    non_noop_commands=sum(s["controller_command"] for s in steps),
                    simulator_lookahead_calls=sum(s["lookahead_calls"] for s in steps),
                    median_decision_ms=median(times)/1e6, total_decision_seconds=sum(times)/1e9,
                    capacity_violation_steps=cap, ramp_violation_steps=ramp,
                    initial_compliant=True, survived=not failed)
    expected["compliant"] = not (failed or excess or cap or ramp or expected["illegal_actions"]
                                 or expected["ambiguous_actions"] or expected["automatic_line_trips"])
    require(isclose(sum(excess), summary["excess_loading_ratio_steps"]), "Incorrect excess loading")
    for key, value in expected.items():
        require(type(summary[key]) is type(value) and summary[key] == value, f"Incorrect {key}")


def read_trace(folder, episode, policy):
    return json.loads(gzip.decompress((folder / f"{episode}-{policy}.json.gz").read_bytes()))


def check(folder, expected_case=None):
    m = json.loads((folder / "manifest.json").read_bytes())
    verify_manifest(m, expected_case)
    report = json.loads((folder / "summary.json").read_bytes())
    require(set(report) == set(m["episodes"]), "Incomplete episode set")
    for episode, outcomes in report.items():
        require(set(outcomes) == set(rules.AGENTS), "Missing controller")
        first = None
        for policy, summary in outcomes.items():
            trace = read_trace(folder, episode, policy)
            try:
                verify_trace(m, trace, policy, summary)
                if first is not None:
                    require(trace["initial"] == first["initial"], "Unpaired reset")
                    for a,b in zip(trace["steps"],first["steps"]):
                        if not (a["done"] or b["done"]):
                            require(all(a[k] == b[k] for k in ("load_p","load_q")), "Unpaired demand")
                first = trace
            except (ValueError, KeyError, TypeError, IndexError) as error:
                raise ValueError(f"{episode} {policy}: {error}") from error
    return report


def check_suite(folder):
    """Validate all paired runs against the same unmodified demand windows."""
    for case in rules.CASES:
        directory = folder / case
        report = check(directory, case)
        meta = json.loads((directory / "manifest.json").read_bytes())
        require(not meta["smoke"], "Smoke runs cannot be scored as a suite")
        require(meta["backend"] == "LightSimBackend", "Use the reference backend for the suite")
        for episode in report:
            reference = read_trace(folder / "control", episode, rules.AGENTS[0])
            for policy in rules.AGENTS:
                trace = read_trace(directory, episode, policy)
                require(trace["initial"] == reference["initial"], "Different starting states")
                for step, ref in zip(trace["steps"], reference["steps"]):
                    if step["done"]:
                        continue
                    factor = 1
                    if case == "demand":
                        factor += min(6, max(0, step["step"] - rules.EVENT + 1)) / 60
                    for key in ("load_p", "load_q"):
                        require(all(isclose(x, y * factor, abs_tol=1e-4)
                                    for x, y in zip(step[key], ref[key])), "Wrong demand profile")
        scores = []
        for policy in rules.AGENTS:
            rows = [r[policy] for r in report.values()]
            scores.append(f"{policy} {sum(r['survived'] for r in rows)} survived, "
                          f"{sum(r['compliant'] for r in rows)} compliant")
        print(f"{case} ({len(report)} pairs)  " + "  ".join(scores))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--scenario", choices=rules.CASES)
    mode.add_argument("--suite", action="store_true")
    args = parser.parse_args()
    if args.suite:
        check_suite(args.folder)
    else:
        print(f"Verified {len(check(args.folder, args.scenario))} paired episodes")
