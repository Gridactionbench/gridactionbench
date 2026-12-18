"""Independent enumeration of published uncertainty, without production statistics helpers."""
from itertools import product
import json
from math import ceil
from pathlib import Path
from statistics import median
import lzma

ROOT = Path("docs/benchmark")
PANEL = ROOT/"grid2op-n1"


def resample(values):
    starts = sorted({s for s, _ in values})
    totals = {s:sum(v for (t,_),v in values.items() if s == t) for s in starts}
    pools = [[t for t in starts if t.split("-")[0] == s.split("-")[0]] for s in starts]
    return [sum(totals[t] for t in selected) for selected in product(*pools)]


def check_interval(actual, counts, n):
    ordered = sorted(counts)
    assert actual["draws"] == len(ordered)
    assert actual["constant"] == (ordered[0] == ordered[-1])
    assert actual["bounds"] == [round(100*ordered[ceil(q*len(ordered)/40)-1]/n,4) for q in (1,39)]


def check_effect(stat, values):
    assert stat["n"] == len(values)
    assert stat["total"] == sum(values.values())
    assert stat["estimate"] == round(100*sum(values.values())/len(values),4)
    check_interval(stat["bootstrap"], resample(values), len(values))
    for label, key in (("source",lambda pair:pair[0].split("-")[0]),
                       ("start",lambda pair:pair[0]),("target",lambda pair:str(pair[1]))):
        groups = sorted(set(map(key,values)))
        totals = []
        for group in groups:
            remaining = [v for pair,v in values.items() if key(pair) != group]
            assert stat["omit_"+label][group] == round(100*sum(remaining)/len(remaining),4)
            totals.append(sum(values.values())-sum(remaining))
        if label != "target" and "wins" in stat:
            # Count every assignment including both signs for zero blocks.
            diffs = [abs(sum(sign*x for sign,x in zip(signs,totals,strict=True)))
                     for signs in product([-1,1],repeat=len(groups))]
            p = sum(x >= abs(sum(totals)) for x in diffs)/len(diffs) if any(totals) else None
            assert stat["p_"+label] == p
    if "wins" in stat:
        assert stat["wins"] == list(values.values()).count(1)
        assert stat["losses"] == list(values.values()).count(-1)


def test_every_published_interval_and_comparison():
    published = json.loads((ROOT/"publication/uncertainty.json").read_bytes())["grids"]
    final, dev = [json.loads((PANEL/name/"summary.json").read_bytes())["grids"]
                  for name in ("test-v1","validation-v1")]
    assert published.keys() == final.keys()
    for grid, policies in published.items():
        panel = {(s,l):r for s,l,r in final[grid]["cases"]}
        assert policies.keys() == final[grid]["totals"].keys()
        for p, data in policies.items():
            for k, index in (("M1",1),("M2",0)):
                check_effect(data[k],{key:r[p][index] for key,r in panel.items()})
            observed = {key:r[p][1] for key,r in panel.items()}
            previous = {(s,l):r[p][1] for s,l,r in dev[grid]["cases"]}
            a, b = len(observed), len(previous)
            assert data["M4"] == round(100*(sum(observed.values())/a-sum(previous.values())/b),3)
            x, y = resample(observed), resample(previous)
            check_interval(data["M4_bootstrap"], [i*b-j*a for i in x for j in y], a*b)
            if p == "Passive":
                continue
            check_effect(data["veto"],{key:r[p][1]-r[p][4] for key,r in panel.items()})
            refs = {"M7_passive":"Passive"}
            if p.endswith("-learned"):
                refs["M7_fixed"] = p.replace("-learned","-fixed")
            for k, other in refs.items():
                for name,i in ((k,1),(k+"_survival",0)):
                    check_effect(data[name],{key:r[p][i]-r[other][i] for key,r in panel.items()})


def test_latency_and_calls_from_guarded_steps():
    published = json.loads((ROOT/"publication/uncertainty.json").read_bytes())["grids"]
    for grid, policies in published.items():
        times = {p:[] for p in policies}
        calls = dict.fromkeys(policies,0)
        for path in (PANEL/"test-v1/traces").glob(grid+"-*.xz"):
            with lzma.open(path) as stream:
                for raw in stream:
                    base, changes = json.loads(raw)
                    for p,r in (base | changes).items():
                        if r["line"] == -1:
                            continue
                        for step in r["steps"]:
                            if step["step"] >= 8:
                                times[p].append(step["decision_ns"])
                                calls[p] += len(step["audit"]["candidates"])
        for p, row in policies.items():
            assert row["M6"] == dict(n=len(times[p]), median_ms=median(times[p])/1e6, calls=calls[p])
