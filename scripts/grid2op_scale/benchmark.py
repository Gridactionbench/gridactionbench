"""Matched two-grid controller comparison. Run as a module from the repo root."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns
from importlib.metadata import version

import grid2op
from lightsim2grid import LightSimBackend
import numpy as np

from . import ranker, ppo

GRIDS = {36: "l2rpn_neurips_2020_track1", 118: "l2rpn_idf_2023"}
POLICIES = ("Passive", "Topology24", "Switch24", "Constraint24", "Ranker6")
FACTORS = {"control": 1., "mild": .9, "strong": .8}
HORIZON = 18
EVENT = 7


def generator_errors(env, power, previous):
    cap = (power > env.gen_pmax + .001) | (power < env.gen_pmin - .001)
    diff = power - previous
    ramp = ((diff > env.gen_max_ramp_up + .001) | (-diff > env.gen_max_ramp_down + .001))
    return int(cap.sum()), int((ramp & env.gen_redispatchable).sum())


def choose(env, obs, policy, model):
    noop = env.action_space({})
    if policy == "Passive":
        return noop, False
    switching = policy == "Switch24"
    reward_mode = switching or policy == "Topology24"
    best, score = noop, None
    inference = False
    for phase in range(2):
        if phase == 0:
            actions = [noop]
        elif switching:
            actions = [env.action_space({"change_line_status": [int(i)]})
                       for i in np.argsort(-obs.rho, kind="stable")[:24]]
        elif policy == "PPO6":
            inference = True
            actions = model.rank(obs)[:6]
        else:
            options = list(ranker.candidates(obs, env.action_space))
            if not options:
                break
            actions, features = zip(*options)
            if policy == "Ranker6":
                inference = True
                order = np.argsort(ranker.predict(model, features), kind="stable")
                actions = [actions[i] for i in order[:6]]
        for action in actions:
            p, reward, failed, info = obs.simulate(action)
            if failed or info["is_illegal"] or info["is_ambiguous"]:
                continue
            peak = float(max(p.rho))
            trips = int((info["disc_lines"] >= 0).sum())
            errors = sum(generator_errors(env, p.gen_p, obs.gen_p))
            key = (-float(reward),) if reward_mode else (trips, errors, max(0., peak-.95), phase, peak)
            if not reward_mode and phase == 0 and key[:3] == (0,0,0):
                return noop, False
            if score is None or key < score:
                best, score = action, key
    return best, inference


def snapshot(o):
    return {k: getattr(o,k).tolist() for k in ("load_p","load_q","gen_p","rho","topo_vect","line_status")}


def run(job):
    size, episode, case, policy, output = job
    with grid2op.make(GRIDS[size], test=True, backend=LightSimBackend()) as env:
        obs = env.reset(seed=42, options={"time serie id": episode})
        if (env.n_sub != size or obs.delta_time != 5 or not obs.line_status.all() or max(obs.rho)>1
                or generator_errors(env, obs.gen_p, obs.gen_p)[0]):
            raise ValueError("Unexpected reset")
        model = ppo.Actor(env) if policy == "PPO6" else json.loads(ranker.MODEL.read_bytes())
        limits = env.get_thermal_limit().copy()
        initial = snapshot(obs)
        meta = {k:getattr(env,k).tolist() for k in ("gen_pmin","gen_pmax","gen_max_ramp_up",
                                                     "gen_max_ramp_down","gen_redispatchable")}
        path = Path(env.chronics_handler.get_id())
        source = {p.name:sha256(p.read_bytes()).hexdigest() for p in path.iterdir() if p.is_file()}
        steps = []
        for step in range(1, HORIZON+1):
            if step == EVENT and case != "control":
                env.observation_space.obs_env.reset()
                env.set_thermal_limit(limits * FACTORS[case])
                obs = env.observation_space(env=env)
            expected = limits * (FACTORS[case] if step >= EVENT else 1.)
            if not np.allclose(obs.thermal_limit, expected):
                raise ValueError("Stale limits")
            start_calls = env.nb_highres_called
            start = perf_counter_ns()
            action, inference = choose(env, obs, policy, model)
            duration = perf_counter_ns() - start
            calls = int(env.nb_highres_called-start_calls)
            previous = obs.gen_p.copy()
            obs, _, done, info = env.step(action)
            if done and obs.line_status.any():
                raise ValueError("Unexpected source termination")
            cap, ramp = (0,0) if done else generator_errors(env, obs.gen_p, previous)
            steps.append(dict(step=step, failed=bool(done), state=None if done else snapshot(obs),
                              capacity=cap, ramp=ramp, limits=expected.tolist(), calls=calls,
                              inference=inference, command=bool(action != env.action_space({})),
                              illegal=bool(info["is_illegal"]), ambiguous=bool(info["is_ambiguous"]),
                              trips=np.flatnonzero(info["disc_lines"] >= 0).tolist(), decision_ns=duration))
            if done:
                break
        result = dict(size=size, episode=episode, case=case, policy=policy, name=path.name,
                      source=source, limits=limits.tolist(), initial=initial, generators=meta, steps=steps)
        file = output / f"{size}-{episode}-{case}-{policy}.json.gz"
        file.write_bytes(gzip.compress(json.dumps(result,allow_nan=False).encode(),mtime=0))
        return file.name


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--workers",type=int,default=3,choices=range(1,7))
    args = parser.parse_args()
    ppo.verify()
    args.output.mkdir(parents=True,exist_ok=False)
    manifest = dict(grids=GRIDS, factors=FACTORS, seed=42, horizon=HORIZON, event=EVENT,
                    ppo_revision=ppo.REVISION, weights=ppo.HASHES,
                    ranker_sha256=sha256(ranker.MODEL.read_text().encode()).hexdigest(),
                    versions={k:version(k) for k in ("grid2op","numpy","lightsim2grid","pandapower")})
    (args.output/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    jobs = [(n,ep,c,p,args.output) for ep in range(2) for c in FACTORS for n in GRIDS
            for p in POLICIES + (("PPO6",) if n==36 else ())]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for name in pool.map(run,jobs):
            print(name,flush=True)
    from .verify import recompute, verify
    (args.output/"summary.json").write_text(json.dumps(recompute(args.output), indent=2)+"\n")
    verify(args.output)


if __name__ == "__main__":
    main()
