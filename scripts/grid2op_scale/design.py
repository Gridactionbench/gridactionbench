"""Frozen design shared by the simulator and the standard-library audit."""
from hashlib import sha256
from pathlib import Path
import random

from .verify import PINS

WINDOWS = {36: ((0,24,48), (0,24,48)), 118: ((0,24,48), (0,24,216))}
CASES = ("control","mild","strong","outage")
ORDERS = ("learned","fixed","random11","random29","random47")
EVENT = 7
HORIZON = 18
BAND = (0.90,1.10)


def policies(n):
    families = ("Ranker6","PPO6") if n==36 else ("Ranker6",)
    return ["Passive","Topology24","Switch24","Constraint24"] + [
        f"{family}-{order}" for family in families for order in ORDERS]


def jobs():
    for n, series in WINDOWS.items():
        for ep, offsets in enumerate(series):
            for offset in offsets:
                for case in CASES:
                    for policy in policies(n):
                        yield n, ep, offset, case, policy


def key(job):
    return "-".join(map(str,job))+".json.gz"


def factor(case, step):
    return {"mild":.9,"strong":.8}.get(case,1.) if EVENT <= step <= 12 else 1.


def ordering(ids, policy, scores, step):
    if "-" not in policy:
        return ids
    family, variant = policy.split("-")
    if variant == "learned":
        return sorted(ids,key=lambda i:scores[i],reverse=family=="PPO6")[:6]
    if variant == "fixed":
        return ids[:6]
    return random.Random(100*int(variant[6:])+step).sample(ids,min(6,len(ids)))


def manifest():
    files = ("design.py","expanded.py","benchmark.py","ranker.py","ppo.py","pins.json")
    return dict(edition=2, windows={str(k):list(map(list,v)) for k,v in WINDOWS.items()},
                cases=list(CASES), orders=list(ORDERS), event=EVENT, horizon=HORIZON,
                voltage_band=list(BAND), outage_line=0, outage_steps=[7,8,9],
                derating_steps=[7,12], environment=PINS["manifest"],
                code={f:sha256(Path(__file__).with_name(f).read_text().encode()).hexdigest() for f in files})
