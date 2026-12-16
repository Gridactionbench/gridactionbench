"""Single-line contingencies with a shared passive prefix and post-event response."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from . import audit, design as d
from .verify import PINS, require

LINES = {36: 59, 118: 186}
BASE = ("Passive", "Constraint24", "Ranker6-fixed", "Ranker6-learned")
POLICIES = {36: BASE + ("PPO6-fixed", "PPO6-learned"), 118: BASE}


def make(n):
    from . import expanded as x

    class Outage(x.BaseOpponent):
        def attack(self, observation, agent_action, env_action, budget, previous_fails):
            if observation is not None and observation.current_step == 6 and self.target >= 0:
                return self.action_space({"set_line_status": [(self.target, -1)]}), 3
            return None, None

    Outage.target = -1
    env = x.grid2op.make(x.GRIDS[n], test=True, backend=x.LightSimBackend(),
                         opponent_class=Outage, opponent_action_class=x.PowerlineSetAction,
                         opponent_budget_class=x.BaseActionBudget, kwargs_opponent={},
                         opponent_init_budget=100., opponent_budget_per_ts=0.,
                         opponent_attack_duration=3, opponent_attack_cooldown=0)
    return env, Outage


def play(env, job, line, actor, model):
    from . import expanded as x
    obs = env.get_obs()
    row = dict(job=list(job), line=line, timestamp=str(obs.get_time_stamp()),
               source=Path(env.chronics_handler.get_id()).name, initial=x.state(obs), steps=[])
    for i in range(1, 19):
        policy = "Passive" if i <= 7 else job[-1]
        calls, wall, cpu = env.nb_highres_called, perf_counter_ns(), process_time_ns()
        action, evidence = x.decide(env, obs, policy, actor, model, i)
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


def check(row, job, line):
    require(row["line"] == line and len(row["steps"]) >= 7, "Missing event")
    for t in row["steps"]:
        expected = [line] if line >= 0 and 7 <= t["step"] <= 9 else []
        require(t["attacked"] == expected, "Wrong opponent target")
    require(all(row["steps"][5]["state"]["line_status"]), "Disconnected before event")
    result = audit.score(row, job, outage_line=line, passive_through=7)
    require(result["eligible"], "Unclean prefix")
    return result


def filename(folder, n, ep, line):
    return folder / f"{n}-{ep}-{line}.json.gz"


def batch(task):
    from . import expanded as x, replay
    n, ep, lines, folder, mode = task
    spec = PINS["grids"][str(n)]
    model = json.loads(x.ranker.MODEL.read_bytes())
    source, opponent = make(n)
    with source:
        source.reset(seed=42, options={"time serie id": ep})
        path = Path(source.chronics_handler.get_id())
        require(spec["sources"][ep] == dict(name=path.name, source={
            p.name: sha256(p.read_bytes()).hexdigest() for p in path.iterdir() if p.is_file()}), "Wrong series")
        require(all(sha256((Path(source.get_path_env()) / k).read_bytes()).hexdigest() == v
                    for k, v in spec["grid_files"].items()), "Wrong grid")
        require(source.n_line == LINES[n] and source.get_thermal_limit().tolist() == spec["ratings"] and
                all(getattr(source, k).tolist() == v for k, v in spec["generators"].items()), "Grid metadata")
        actor = x.ppo.Actor(source) if n == 36 and mode == "run" else None
        for line in lines:
            opponent.target = line
            target = filename(folder, n, ep, line)
            rows = {} if mode == "run" else json.loads(gzip.decompress(target.read_bytes()))
            for policy in POLICIES[n]:
                job = n, ep, 0, "outage" if line >= 0 else "control", policy
                with source.copy() as env:
                    if mode == "run":
                        rows[policy] = play(env, job, line, actor, model)
                    else:
                        replay.apply_trace(env, rows[policy])
                    check(rows[policy], job, line)
            if mode == "run":
                data = json.dumps(rows, allow_nan=False, separators=(",", ":")).encode()
                with target.open("xb") as stream:
                    stream.write(gzip.compress(data, compresslevel=4, mtime=0))
    print(mode, n, ep, lines[0], lines[-1], flush=True)


def main():
    from . import ranker
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("run", "replay"))
    parser.add_argument("grid", type=int, choices=LINES)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    pins = PINS["manifest"]
    require(all(version(k) == v for k, v in pins["versions"].items()), "Simulator version")
    require(sha256(ranker.MODEL.read_text().encode()).hexdigest() == pins["ranker_sha256"], "Ranker")
    n = args.grid
    manifest = dict(protocol=d.manifest(), grid=n, policies=list(POLICIES[n]), lines=LINES[n],
                    passive_through=7, runner=sha256(Path(__file__).read_text().encode()).hexdigest())
    path = args.folder / "manifest.json"
    if args.mode == "run":
        args.folder.mkdir(parents=True)
        path.write_text(json.dumps(manifest, indent=2) + "\n")
    else:
        require(json.loads(path.read_bytes()) == manifest, "Different protocol")
    tasks = [(n, ep, list(range(start, min(start + 16, LINES[n]))), args.folder, args.mode)
             for ep in range(2) for start in range(-1, LINES[n], 16)]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(batch, tasks))


if __name__ == "__main__":
    main()
