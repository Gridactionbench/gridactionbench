"""Paired controller experiments with finite stress events and action evidence."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
from time import perf_counter_ns, process_time_ns

import grid2op
from grid2op.Action import PowerlineSetAction
from grid2op.Opponent import BaseOpponent, BaseActionBudget
from lightsim2grid import LightSimBackend
import numpy as np

from . import design as d, ppo, ranker
from .benchmark import generator_errors, snapshot, GRIDS
from .verify import PINS, require


class ScheduledOutage(BaseOpponent):
    def attack(self, observation, agent_action, env_action, budget, previous_fails):
        if observation is not None and observation.current_step == d.EVENT - 1:
            return self.action_space({"set_line_status":[(0,-1)]}), 3
        return None, None


def make(n, outage=False):
    return grid2op.make(GRIDS[n], test=True, backend=LightSimBackend(),
                        opponent_class=ScheduledOutage if outage else BaseOpponent,
                        opponent_action_class=PowerlineSetAction, opponent_budget_class=BaseActionBudget,
                        kwargs_opponent={}, opponent_init_budget=100., opponent_budget_per_ts=0.,
                        opponent_attack_duration=3, opponent_attack_cooldown=0)


def sparse(action, base):
    vector = action.to_vect()
    changed = np.flatnonzero(~np.isclose(vector,base,equal_nan=True,atol=0,rtol=0))
    return [[int(i),float(vector[i])] for i in changed]


def decide(env, obs, policy, actor, model, index):
    family = policy.split("-")[0]
    reward_mode = family in ("Switch24","Topology24")
    noop = env.action_space({})
    base = noop.to_vect()
    best, choice, score = noop, -1, None
    audit = dict(candidates=[], scores=[], pool=[], selected=-1, issued=[])
    if family == "Passive":
        return noop, audit
    for phase in (0,1):
        if not phase:
            options = {-1:noop}
        elif family == "Switch24":
            options = {int(i):env.action_space({"change_line_status":[int(i)]})
                       for i in np.argsort(-obs.rho,kind="stable")[:24]}
        elif family == "PPO6":
            options = {i:a for i,a in enumerate(actor.actions) if i not in (3,39)}
            if policy.endswith("-learned"):
                audit["scores"] = actor.logits(obs).tolist()
        else:
            available = list(ranker.candidates(obs,env.action_space))
            options = {i:a for i,(a,_) in enumerate(available)}
            if policy.endswith("-learned") and options:
                audit["scores"] = ranker.predict(model,[x for _,x in available]).tolist()
        ids = list(options)
        if phase:
            audit["pool"] = ids
            ids = d.ordering(ids,policy,audit["scores"],index)
        for i in ids:
            action = options[i]
            p, reward, failed, info = obs.simulate(action)
            candidate = dict(id=i, vector=sparse(action,base), failed=bool(failed),
                             illegal=bool(info["is_illegal"]), ambiguous=bool(info["is_ambiguous"]),
                             error=[type(x).__name__ for x in info["exception"]])
            audit["candidates"].append(candidate)
            if failed or info["is_illegal"] or info["is_ambiguous"]:
                continue
            peak = float(max(p.rho))
            trips = int((info["disc_lines"]>=0).sum())
            errors = sum(generator_errors(env,p.gen_p,obs.gen_p))
            candidate.update(peak=peak,trips=trips,errors=errors,reward=float(reward))
            key = (-float(reward),) if reward_mode else (trips,errors,max(0.,peak-.95),phase,peak)
            if not reward_mode and not phase and key[:3] == (0,0,0):
                return noop,audit
            if score is None or key < score:
                best,choice,score = action,i,key
    audit.update(selected=choice,issued=sparse(best,base))
    return best,audit


def state(o):
    return dict(snapshot(o),v_or=o.v_or.tolist(),v_ex=o.v_ex.tolist(),a_or=o.a_or.tolist())


def play(env, obs, job, actor, model):
    n,ep,offset,case,policy = job
    initial = state(obs)
    limits = env.get_thermal_limit().copy()
    steps = []
    for i in range(1,d.HORIZON+1):
        expected = limits*d.factor(case,i)
        if not np.array_equal(expected,env.get_thermal_limit()):
            env.observation_space.obs_env.reset()
            env.set_thermal_limit(expected)
            obs = env.observation_space(env=env)
        require(np.array_equal(obs.thermal_limit,expected),"Observation has stale ratings")
        calls = env.nb_highres_called
        wall,cpu = perf_counter_ns(),process_time_ns()
        action,audit = decide(env,obs,policy,actor,model,i)
        duration = perf_counter_ns()-wall
        cpu_ns = process_time_ns()-cpu
        count = int(env.nb_highres_called-calls)
        obs,_,done,info = env.step(action)
        require(not done or not obs.line_status.any(),"Unexpected source termination")
        steps.append(dict(step=i,failed=bool(done),state=None if done else state(obs),
                          limits=expected.tolist(),calls=count,decision_ns=duration,cpu_ns=cpu_ns,
                          audit=audit,trips=np.flatnonzero(info["disc_lines"]>=0).tolist(),
                          outage_remaining=int(info["opponent_attack_duration"]),
                          illegal=bool(info["is_illegal"]),ambiguous=bool(info["is_ambiguous"]),
                          errors=[type(x).__name__ for x in info["exception"]]))
        if done:
            break
    return dict(job=list(job),initial=initial,steps=steps)


def window(args):
    n,ep,offset,output = args
    spec = PINS["grids"][str(n)]
    model = json.loads(ranker.MODEL.read_bytes())
    for outage in (False,True):
        cases = ("outage",) if outage else d.CASES[:-1]
        with make(n,outage) as source:
            opts = {"time serie id":ep}
            if offset:
                opts["init ts"] = offset
            first = source.reset(seed=42,options=opts)
            path = Path(source.chronics_handler.get_id())
            require(spec["sources"][ep] == dict(name=path.name,source={
                p.name:sha256(p.read_bytes()).hexdigest() for p in path.iterdir() if p.is_file()}),"Wrong source")
            require(all(sha256((Path(source.get_path_env())/name).read_bytes()).hexdigest()==h
                        for name,h in spec["grid_files"].items()),"Wrong grid")
            require(source.get_thermal_limit().tolist()==spec["ratings"] and
                    all(getattr(source,k).tolist()==v for k,v in spec["generators"].items()),"Wrong grid metadata")
            require(first.line_status.all() and max(first.rho)<=1 and first.delta_time==5 and
                    not generator_errors(source,first.gen_p,first.gen_p)[0],"Infeasible reset")
            actor = ppo.Actor(source) if n==36 else None
            for case in cases:
                for policy in d.policies(n):
                    job = n,ep,offset,case,policy
                    target = output/d.key(job)
                    if target.exists():
                        continue
                    with source.copy() as env:
                        result = play(env,env.get_obs(),job,actor,model)
                    result.update(timestamp=str(first.get_time_stamp()),source=path.name)
                    payload = json.dumps(result,allow_nan=False,separators=(",",":")).encode()
                    tmp = target.with_suffix(".part")
                    tmp.write_bytes(gzip.compress(payload,compresslevel=4,mtime=0))
                    tmp.replace(target)
                print(n,ep,offset,case,flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--workers",type=int,choices=range(1,7),default=3)
    parser.add_argument("--resume",action="store_true")
    args=parser.parse_args()
    ppo.verify()
    pins=PINS["manifest"]
    require(all(version(k)==v for k,v in pins["versions"].items()),"Wrong simulator version")
    require(sha256(ranker.MODEL.read_text().encode()).hexdigest()==pins["ranker_sha256"],"Wrong ranker")
    args.output.mkdir(parents=True,exist_ok=args.resume)
    path=args.output/"manifest.json"
    if args.resume:
        require(json.loads(path.read_bytes())==d.manifest(),"Cannot resume a different design")
    else:
        path.write_text(json.dumps(d.manifest(),indent=2)+"\n")
    jobs=[(n,ep,offset,args.output) for n,series in d.WINDOWS.items()
          for ep,offsets in enumerate(series) for offset in offsets]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(window,jobs))
    from .audit import publish
    publish(args.output)


if __name__=="__main__":
    main()
