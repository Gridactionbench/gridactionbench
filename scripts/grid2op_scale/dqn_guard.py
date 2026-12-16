"""Exploratory paired DDDQN rerun, vetoing a predicted overload when no-op stays within rating."""
from concurrent.futures import ProcessPoolExecutor
import json
import lzma
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from . import contingency as c, contingency_report as report, dddqn, dqn_panel, expanded as x, replay
from .dqn_report import OUT
from .gate_review import veto
from .verify import require


def play(env, job, line, actor, model=None):
    dqn = job[-1].startswith("DDDQN6-")
    if dqn:
        actor.frames.clear()
    obs = env.get_obs()
    row = dict(job=list(job), line=line, timestamp=str(obs.get_time_stamp()),
               source=Path(env.chronics_handler.get_id()).name, initial=x.state(obs), steps=[])
    for i in range(1, 19):
        policy = "Passive" if i <= 7 else job[-1]
        calls, wall, cpu = env.nb_highres_called, perf_counter_ns(), process_time_ns()
        if dqn:
            actor.frames.append(dddqn.frame(obs))
            action, evidence = dqn_panel.decide(env, obs, policy, actor)
        else:
            action, evidence = x.decide(env, obs, policy, actor, model, i)
        if veto(evidence):
            evidence["vetoed"] = [evidence["selected"], evidence["issued"]]
            evidence.update(selected=-1, issued=[])
            action = env.action_space({})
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
    source, opponent = c.make(36)
    with source, lzma.open(OUT / name) as stream, lzma.open(OUT / "guard" / name, "xb", preset=3) as output:
        source.reset(seed=42, options={"time serie id": ep})
        actor = dddqn.Actor(source)
        for line, raw in zip(lines, stream, strict=True):
            opponent.target = line
            changes = {}
            for policy, original in json.loads(raw).items():
                trigger = next((t["step"] for t in original["steps"] if veto(t["audit"])), None)
                if trigger is None:
                    continue
                with source.copy() as env:
                    row = play(env, original["job"], line, actor)
                require(report.clean(row["steps"][:trigger-1]) == report.clean(original["steps"][:trigger-1]),
                        "Different trajectory before intervention")
                with source.copy() as env:
                    replay.apply_trace(env, row)
                changes[policy] = row
            output.write(json.dumps(changes, allow_nan=False, separators=(",", ":")).encode() + b"\n")
    print(name, flush=True)


if __name__ == "__main__":
    (OUT / "guard").mkdir()
    with ProcessPoolExecutor(max_workers=3) as pool:
        list(pool.map(batch, report.chunks(36)))
