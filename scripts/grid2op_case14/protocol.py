"""Frozen public case-14 protocol and post-decision compliance rules."""

from hashlib import sha256
import json

ENVIRONMENT = "l2rpn_case14_sandbox"
SOURCES = ("0000", "0001", "0002")
WINDOWS = SOURCES + ("0003", "0004", "0005")
AGENTS = ("DoNothingAgent", "TopologyGreedy")
CASES = ("baseline", "control", "demand", "thermal", "outage", "maintenance")
SEED = 42
EVENT = 7
LINE = 9
LIMITS = [541, 450, 375, 636, 175, 285, 335, 657, 496, 827,
          442, 641, 840, 156, 664, 235, 119, 179, 1986, 1572]
GEN = dict(gen_pmin=[0]*6, gen_pmax=[140,120,70,70,40,100],
           gen_max_ramp_up=[5,10,0,0,0,15], gen_max_ramp_down=[5,10,0,0,0,15],
           gen_redispatchable=[True,True,False,False,False,True])
EPS = 0.001  # MW, float32 solver tolerance


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def specification(case, smoke=False):
    if case not in CASES or type(smoke) is not bool:
        raise ValueError("Invalid case or smoke mode")
    baseline = case == "baseline"
    return dict(protocol=2, environment=ENVIRONMENT, scenario=case, smoke=smoke,
                episodes=list(SOURCES[:1] if smoke else SOURCES if baseline else WINDOWS),
                horizon_steps=9 if smoke else 288 if baseline else 36,
                seed=SEED, minutes_per_step=5, controllers=list(AGENTS),
                planning_reward="RedispReward", generator_limits=GEN,
                thermal_limits_a=LIMITS, event_step=None if case in ("baseline","control") else EVENT,
                rating_factor=0.75 if case == "thermal" else 1.0,
                demand_factor=1.1 if case == "demand" else 1.0,
                outage_line=LINE if case in ("outage","maintenance") else None)


def violations(power, previous=None):
    capacity, ramp = [], []
    for i, mw in enumerate(power):
        if not GEN["gen_pmin"][i]-EPS <= mw <= GEN["gen_pmax"][i]+EPS:
            capacity.append(i)
        if previous is not None and GEN["gen_redispatchable"][i]:
            delta = mw - previous[i]
            if not -GEN["gen_max_ramp_down"][i]-EPS <= delta <= GEN["gen_max_ramp_up"][i]+EPS:
                ramp.append(i)
    return capacity, ramp


def compliance(initial, steps, termination):
    previous = initial["gen_p"]
    capacity = ramp = 0
    for step in steps:
        if step["gen_p"] is None:
            continue
        cap, slew = violations(step["gen_p"], previous)
        capacity += bool(cap)
        ramp += bool(slew)
        previous = step["gen_p"]
    clean = not violations(initial["gen_p"])[0] and max(initial["rho"]) <= 1
    survived = termination == "horizon_completed"
    compliant = clean and survived and not capacity and not ramp and not any(
        s["illegal"] or s["ambiguous"] or s["automatic_trips"] or max(s["rho"]) > 1
        for s in steps)
    return dict(initial_compliant=clean, survived=survived, compliant=compliant,
                capacity_violation_steps=capacity, ramp_violation_steps=ramp)
