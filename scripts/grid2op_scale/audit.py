"""Independent, standard-library checks and event metrics for the expanded edition."""

from argparse import ArgumentParser
from collections import Counter
from datetime import datetime, timedelta
import gzip
from hashlib import sha256
import json
from math import isclose, isfinite
from pathlib import Path

from . import design as d
from .verify import PINS, check_state, require


def integer(x):
    return type(x) is int and x >= 0


def action(vector, size):
    require(isinstance(vector,list) and all(integer(i) and i<size and v in (-1,1,2)
            for i,v in vector), "Invalid action")
    require([i for i,_ in vector] == sorted({i for i,_ in vector}), "Duplicate action index")


def decision(t, policy, size):
    a = t["audit"]
    candidates = a["candidates"]
    require(integer(t["calls"]) and len(candidates)==t["calls"], "Wrong simulation count")
    require(integer(t["decision_ns"]) and integer(t["cpu_ns"]), "Invalid decision time")
    if policy=="Passive":
        require(a==dict(candidates=[],scores=[],pool=[],selected=-1,issued=[]),"Passive intervention")
        return
    require(candidates and candidates[0]["id"]==-1 and not candidates[0]["vector"],"Missing no-op")
    ids, scores = a["pool"],a["scores"]
    require(all(integer(i) for i in ids) and len(set(ids))==len(ids),"Invalid action pool")
    dqn = policy in ("DDDQN6-learned", "DDDQN6-fixed")
    if dqn:
        require(not ids or ids == list(range(750)), "Wrong DDDQN pool")
    elif policy.startswith("PPO6"):
        require(not ids or ids==[i for i in range(208) if i not in (3,39)],"Wrong PPO pool")
    elif policy=="Switch24":
        require(len(ids)==24 and max(ids)<len(t["limits"]),"Wrong switch pool")
    else:
        require(len(ids)<=24 and ids==list(range(len(ids))),"Invalid topology pool")
    count = (208 if policy.startswith("PPO6") else len(ids)) if ids and policy.endswith("-learned") else 0
    require(len(scores)==count and all(isfinite(s) for s in scores),"Wrong inference scores")
    order = (sorted(ids, key=scores.__getitem__, reverse=True)[:6] if policy == "DDDQN6-learned"
             else d.ordering(ids,policy,scores,t["step"]))
    require([c["id"] for c in candidates[1:]]==order,
            "Shortlist does not match ranking")
    reward = policy in ("Topology24","Switch24")
    best, chosen = None,candidates[0]
    for i,c in enumerate(candidates):
        action(c["vector"],size)
        require(all(type(c[k]) is bool for k in ("failed","illegal","ambiguous")),"Forecast flags")
        if c["failed"] or c["illegal"] or c["ambiguous"]:
            continue
        require(isfinite(c["reward"]) and isfinite(c["peak"]) and c["peak"]>=0 and
                integer(c["trips"]) and integer(c["errors"]),"Bad forecast")
        key = (-c["reward"],) if reward else (c["trips"],c["errors"],max(0.,c["peak"]-.95),int(i>0),c["peak"])
        if not reward and i==0 and key[:3]==(0,0,0):
            require(len(candidates)==1,"Unnecessary search")
        if best is None or key<best:
            best,chosen=key,c
    require(a["selected"]==chosen["id"] and a["issued"]==chosen["vector"],"Wrong chosen action")
    if dqn or policy.startswith("PPO6"):
        first = candidates[0]
        skip = (not any(first[k] for k in ("failed", "illegal", "ambiguous"))
                and not first["trips"] and not first["errors"] and first["peak"] <= .95)
        require(bool(ids) != skip, "Wrong inference gate")


def voltage(state, spec, limits):
    samples=[]
    for end in ("or","ex"):
        for kv,base,on in zip(state["v_"+end],spec["kv_"+end],state["line_status"],strict=True):
            require(isfinite(kv) and kv>=0,"Invalid voltage")
            if on:
                samples.append(kv/base)
    for amps,limit,rho in zip(state["a_or"],limits,state["rho"],strict=True):
        require(amps>=0 and isclose(amps/limit,rho,abs_tol=1e-5,rel_tol=1e-5),"Inconsistent loading")
    return min(samples),max(samples)


def event_flags(bad, event=7):
    # True denotes a violation or failed transition. A failed grid cannot recover.
    before,after = bad[:event-1],bad[event-1:]
    eligible = bool(after) and not any(before)
    return dict(pre_violation=int(any(before)),reached_event=int(bool(after)),
                eligible=int(eligible),post_violation=int(any(after)),
                new_violation=int(eligible and any(after)),compliant=int(not any(bad)))


def recovery(bad,release):
    """First pair of clean steps at or after release following an event violation."""
    if not any(bad[6:release-1]):
        return None
    for index in range(release-1,len(bad)-1):
        if not any(bad[index:index+2]):
            return (index+2-(release-1))*5
    return -1


def score(row, job, *, source_name=None, outage_line=0, passive_through=0):
    n,ep,offset,case,policy = job
    spec=PINS["grids"][str(n)]
    if source_name is None:
        source_name = spec["sources"][ep]["name"]
    require(row["job"]==list(job) and row["source"]==source_name,"Wrong identity")
    gen=spec["generators"]
    initial=row["initial"]
    check_state(initial,n)
    previous=initial["gen_p"]
    require(all(initial["line_status"]) and max(initial["rho"])<=1 and
            all(lo-.001<=p<=hi+.001 for lo,p,hi in zip(gen["gen_pmin"],previous,gen["gen_pmax"],strict=True)),
            "Infeasible initial state")
    voltage(initial,spec,spec["ratings"])
    steps=row["steps"]
    require(0<len(steps)<=d.HORIZON and (len(steps)==d.HORIZON or steps[-1]["failed"]),"Incomplete episode")
    result=Counter(episodes=1,steps=len(steps),survived=int(not steps[-1]["failed"]))
    bad=[]
    for i,t in enumerate(steps,1):
        require(t["step"]==i and all(type(t[k]) is bool for k in ("failed","illegal","ambiguous")),
                "Step order or flags")
        require(all(isclose(x*d.factor(case,i),y,rel_tol=1e-6)
                    for x,y in zip(spec["ratings"],t["limits"],strict=True)),"Wrong ratings")
        duration = 10-i if case=="outage" and 7<=i<=9 else 0
        require(t["outage_remaining"]==duration,"Outage not applied as scheduled")
        decision(t,"Passive" if i <= passive_through else policy,spec["action_size"])
        trips=t["trips"]
        require(len(set(trips))==len(trips) and all(integer(j) and j<len(t["limits"]) for j in trips),
                "Bad trips")
        result.update(calls=t["calls"],commands=int(bool(t["audit"]["issued"])),
                      decision_ns=t["decision_ns"],cpu_ns=t["cpu_ns"],trips=len(trips),
                      inferences=int(bool(t["audit"]["scores"])),invalid=int(t["illegal"] or t["ambiguous"]))
        state=t["state"]
        if t["failed"]:
            require(i==len(steps) and state is None,"Bad terminal state")
            bad.append(True)
            break
        check_state(state,n)
        require(all(not state["line_status"][j] for j in trips),"Trip status mismatch")
        if duration:
            require(not state["line_status"][outage_line],"Outaged line is connected")
        low,high=voltage(state,spec,t["limits"])
        result["voltage_steps"]+=int(low<d.BAND[0] or high>d.BAND[1])
        power=state["gen_p"]
        cap=any(not lo-.001<=p<=hi+.001 for lo,p,hi in zip(gen["gen_pmin"],power,gen["gen_pmax"],strict=True))
        ramp=any(active and not -down-.001<=p-q<=up+.001 for active,down,up,p,q in
                 zip(gen["gen_redispatchable"],gen["gen_max_ramp_down"],gen["gen_max_ramp_up"],power,previous,strict=True))
        previous=power
        overload=max(state["rho"])>1
        result.update(overloaded_steps=int(overload),capacity_steps=int(cap),ramp_steps=int(ramp))
        bad.append(bool(overload or cap or ramp or trips or t["illegal"] or t["ambiguous"]))
    result.update(event_flags(bad))
    result["voltage_excursion"]=int(result["voltage_steps"]>0)
    result["extended_compliant"]=int(not any(bad) and not result["voltage_steps"])
    if case!="control":
        elapsed=recovery(bad,10 if case=="outage" else 13)
        result.update(recovery_needed=int(elapsed is not None),recovered=int(bool(elapsed and elapsed>0)),
                      recovery_minutes=max(0,elapsed or 0))
        release = 10 if case == "outage" else 13
        result["recovered_through_end"]=int(bool(elapsed and elapsed>0 and
                                                  not any(bad[release-1+elapsed//5:])))
        if case=="outage" and len(steps)>=7:
            result["line_restored"]=int(bool(steps[-1]["state"] and steps[-1]["state"]["line_status"][outage_line]))
    return result


def read(folder,job):
    return json.loads(gzip.decompress((folder/d.key(job)).read_bytes()))


def prefix(r):
    return [{k:v for k,v in t.items() if k not in ("decision_ns","cpu_ns")} for t in r["steps"][:6]]


def compute(folder):
    require(json.loads((folder/"manifest.json").read_bytes())==d.manifest(),"Wrong edition or source")
    return compute_panel(folder, list(d.jobs()))


def compute_panel(folder, jobs, sources=None):
    require({p.name for p in folder.glob("*.json.gz")}=={d.key(j) for j in jobs},"Wrong run set")
    totals={}
    signatures={}
    starts={}
    previous=None
    for job in jobs:
        n,ep,offset,case,policy=job
        file=folder/d.key(job)
        signatures[file.name]=sha256(file.read_bytes()).hexdigest()
        row=read(folder,job)
        if previous!=(n,ep,offset):
            previous=(n,ep,offset)
            control=row
            prefixes={}
            control_pass={}
            loads={}
            stamp=datetime.fromisoformat(row["timestamp"])
            if offset==0:
                starts[n,ep]=stamp
            require(stamp==starts[n,ep]+timedelta(minutes=offset*5),"Wrong window start")
        require(row["initial"]==control["initial"] and row["timestamp"]==control["timestamp"],"Unpaired reset")
        if case=="control":
            prefixes[policy]=prefix(row)
        require(prefixes[policy]==prefix(row),"Unpaired pre-event trajectory")
        for t in row["steps"]:
            if t["state"]:
                demand=[t["state"][k] for k in ("load_p","load_q")]
                require(loads.setdefault(t["step"],demand)==demand,"Unpaired load")
        source = sources[ep] if sources is not None else None
        if source:
            require(datetime.fromisoformat(row["timestamp"]) ==
                    datetime.fromisoformat(source["start"]) + timedelta(minutes=offset*5),
                    "Wrong source timestamp")
        metrics=score(row,job,source_name=source["name"] if source else None)
        if case=="control":
            control_pass[policy]=metrics["compliant"]
        else:
            metrics["matched_control_compliant"]=control_pass[policy]
            metrics["stress_only_violation"]=int(control_pass[policy] and not metrics["compliant"])
            metrics["control_only_violation"]=int(not control_pass[policy] and metrics["compliant"])
        groups=totals.setdefault(str(n),{})
        for label in ([case,"stress"] if case!="control" else [case]):
            groups.setdefault(label,{}).setdefault(policy,Counter()).update(metrics)
    return dict(totals=totals,trace_sha256=signatures)


def publish(folder):
    result=compute(folder)
    with (folder/"summary.json").open("x") as f:
        json.dump(result,f,indent=2)
        f.write("\n")


def verify(folder):
    result=compute(folder)
    require(result==json.loads((folder/"summary.json").read_bytes()),"Summary or trace mismatch")
    return result


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("folder",type=Path)
    print("Verified",len(verify(parser.parse_args().folder)["trace_sha256"]),"runs")
