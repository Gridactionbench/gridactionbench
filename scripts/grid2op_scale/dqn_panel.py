"""Matched 36-substation DDDQN response panel."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib.metadata import version
import json
import lzma
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from . import contingency as c, contingency_report as report, dddqn, expanded as x
from .verify import PINS, require

BASE = Path("docs/benchmark/grid2op-n1/36")
OUT = BASE.parent / "dddqn"
POLICIES = ("DDDQN6-fixed", "DDDQN6-learned")


def decide(env, obs, policy, actor):
    if policy == "Passive":
        return x.decide(env, obs, policy, None, None, 0)
    noop = env.action_space({})
    base = noop.to_vect()
    best, score = noop, None
    audit = dict(candidates=[], scores=[], pool=[], selected=-1, issued=[])
    for phase in (0, 1):
        ids = [-1]
        if phase:
            audit["pool"] = list(range(750))
            if policy.endswith("-learned"):
                audit["scores"] = actor.predict().tolist()
                ids = sorted(audit["pool"], key=audit["scores"].__getitem__, reverse=True)[:6]
            else:
                ids = list(range(6))
        for i in ids:
            action = noop if i == -1 else actor.actions[i]
            p, reward, failed, info = obs.simulate(action)
            candidate = dict(id=i, vector=x.sparse(action, base), failed=bool(failed),
                             illegal=bool(info["is_illegal"]), ambiguous=bool(info["is_ambiguous"]),
                             error=[type(e).__name__ for e in info["exception"]])
            audit["candidates"].append(candidate)
            if failed or info["is_illegal"] or info["is_ambiguous"]:
                continue
            peak = float(max(p.rho))
            trips = int((info["disc_lines"] >= 0).sum())
            errors = sum(x.generator_errors(env, p.gen_p, obs.gen_p))
            candidate.update(peak=peak, trips=trips, errors=errors, reward=float(reward))
            key = trips, errors, max(0., peak - .95), phase, peak
            if not phase and key[:3] == (0, 0, 0):
                return noop, audit
            if score is None or key < score:
                best, score, audit["selected"] = action, key, i
    audit["issued"] = x.sparse(best, base)
    return best, audit


def play(env, job, line, actor):
    actor.frames.clear()
    obs = env.get_obs()
    row = dict(job=list(job), line=line, timestamp=str(obs.get_time_stamp()),
               source=Path(env.chronics_handler.get_id()).name, initial=x.state(obs), steps=[])
    for i in range(1, 19):
        policy = "Passive" if i <= 7 else job[-1]
        calls, wall, cpu = env.nb_highres_called, perf_counter_ns(), process_time_ns()
        actor.frames.append(dddqn.frame(obs))
        action, evidence = decide(env, obs, policy, actor)
        elapsed, used = perf_counter_ns() - wall, process_time_ns() - cpu
        count = int(env.nb_highres_called - calls)
        limits = env.get_thermal_limit().tolist()
        obs, _, done, info = env.step(action)
        attack = info["opponent_attack_line"]
        row["steps"].append(dict(
            step=i, failed=bool(done), state=None if done else x.state(obs),
            limits=limits, calls=count, decision_ns=elapsed, cpu_ns=used,
            audit=evidence, trips=x.np.flatnonzero(info["disc_lines"] >= 0).tolist(),
            attacked=[] if attack is None else x.np.flatnonzero(attack).tolist(),
            outage_remaining=int(info["opponent_attack_duration"]),
            illegal=bool(info["is_illegal"]), ambiguous=bool(info["is_ambiguous"]),
            errors=[type(e).__name__ for e in info["exception"]]))
        require(not done or not obs.line_status.any(), "Source exhausted")
        if done:
            break
    return row



def batch(args):
    ep, lines, name = args
    env, opponent = c.make(36)
    with env, lzma.open(BASE / name) as original, lzma.open(OUT / name, "xb", preset=3) as output:
        env.reset(seed=42, options={"time serie id": ep})
        actor = dddqn.Actor(env)
        for line, raw in zip(lines, original, strict=True):
            ref = json.loads(raw)["Passive"]
            opponent.target = line
            rows = {}
            for policy in POLICIES:
                job = (36, ep, 0, "outage" if line >= 0 else "control", policy)
                with env.copy() as copy:
                    row = play(copy, job, line, actor)
                c.check(row, job, line)
                require(row["initial"] == ref["initial"] and report.clean(row["steps"][:7]) ==
                        report.clean(ref["steps"][:7]), "Different starting state or outage")
                rows[policy] = row
            output.write(json.dumps(rows, allow_nan=False, separators=(",", ":")).encode() + b"\n")
    print(name, flush=True)


if __name__ == "__main__":
    require(all(version(k) == v for k, v in PINS["manifest"]["versions"].items()), "Wrong simulator")
    OUT.mkdir()
    manifest = dict(revision=dddqn.REV, weights=dddqn.HASHES, policies=list(POLICIES),
                    baseline=sha256((BASE / "summary.json").read_text().encode()).hexdigest(),
                    code={p.name: sha256(p.read_text().encode()).hexdigest()
                          for p in (Path(__file__), Path(dddqn.__file__))})
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    with ProcessPoolExecutor(max_workers=3) as pool:
        list(pool.map(batch, report.chunks(36)))
