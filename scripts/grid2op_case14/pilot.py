"""Run paired controllers on the public Grid2Op case-14 protocol."""

from argparse import ArgumentParser
import bz2
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta
import gzip
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform
from shutil import copytree, ignore_patterns
from tempfile import TemporaryDirectory
from statistics import median
from time import perf_counter_ns

import grid2op
from grid2op.Agent import DoNothingAgent, TopologyGreedy
from grid2op.Backend import PandaPowerBackend
from grid2op.Exceptions import Grid2OpException
import numpy as np


if __package__:
    from . import protocol as rules
    from .check_pilot import check, verify_manifest
else:
    import protocol as rules
    from check_pilot import check, verify_manifest

CONTROLLERS = (DoNothingAgent, TopologyGreedy)


def json_file(path, value):
    data = json.dumps(value, indent=2, allow_nan=False) + "\n"
    path.write_text(data, encoding="utf-8")


def fixture_hashes(root):
    paths = [root / name for name in ("grid.json", "config.py", "prods_charac.csv")]
    for episode in sorted(p.name for p in (root / "chronics").iterdir() if p.is_dir()):
        paths.extend(p for p in (root / "chronics" / episode).iterdir() if p.is_file())
    return {p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest()
            for p in sorted(paths)}


def prepare_windows(root, lines, case):
    """Create six daily windows inside a disposable copy of the public inputs."""
    for index, source in enumerate(rules.SOURCES):
        original = root / "chronics" / source
        second = copytree(original, root / "chronics" / rules.WINDOWS[index + 3])
        date = second / "start_datetime.info"
        start = datetime.fromisoformat(date.read_text().strip()) + timedelta(days=1)
        date.write_bytes(start.strftime("%Y-%m-%d %H:%M\n").encode())
        for folder, offset in ((original, 0), (second, 288)):
            for path in sorted(folder.glob("*.csv.bz2")):
                header, *rows = bz2.decompress(path.read_bytes()).decode().splitlines()
                rows = rows[offset:offset+288]
                if len(rows) != 288:
                    raise RuntimeError(f"Incomplete window in {path}")
                if case == "demand" and path.name.startswith(("load_p", "load_q", "prod_p")):
                    forecast = "_forecasted" in path.name
                    for i, row in enumerate(rows):
                        # A forecast in row i describes the following state.
                        fraction = min(6, max(0, i + int(forecast) - rules.EVENT + 1)) / 6
                        if not fraction:
                            continue
                        values = list(map(float, row.split(";")))
                        if path.name.startswith("prod_p"):
                            # Share the extra demand between dispatchable units and slack.
                            for name, extra in (("gen_1_0", 8), ("gen_2_1", 12)):
                                values[header.split(";").index(name)] += extra * fraction
                        else:
                            values = [v * (1 + 0.1 * fraction) for v in values]
                        rows[i] = ";".join(f"{v:.6f}" for v in values)
                path.write_bytes(bz2.compress(("\n".join([header, *rows]) + "\n").encode()))
            if case in ("outage", "maintenance"):
                rows = [";".join(lines)]
                for i in range(288):
                    off = i == rules.EVENT or (case == "maintenance" and i > rules.EVENT)
                    rows.append(";".join(str(int(off and j == rules.LINE)) for j in range(len(lines))))
                (folder / "maintenance.csv.bz2").write_bytes(
                    bz2.compress(("\n".join(rows) + "\n").encode()))


def derate(env):
    limits = np.array(rules.LIMITS) * 0.75
    try:
        env.set_thermal_limit(limits)
    except Grid2OpException as error:
        # A failed final candidate can leave Grid2Op 1.12.4's forecast copy
        # terminal. Reset that copy only, preserving the live grid and clock.
        if "thermal limit to a non initialized Environment" not in str(error):
            raise
        env.observation_space.obs_env.reset()
        env.set_thermal_limit(limits)
    obs = env.observation_space(env=env)
    if not np.array_equal(obs.thermal_limit, limits) or not np.array_equal(env.get_thermal_limit(), limits):
        raise RuntimeError("Stale thermal limits after derating")
    return obs


def rollout(env, controller, episode, horizon, case):
    obs = env.reset(seed=rules.SEED, options={"time serie id": episode})
    if not np.array_equal(obs.thermal_limit, rules.LIMITS):
        raise RuntimeError("Unexpected initial thermal limits")
    if not obs.line_status.all() or max(obs.rho) > 1 or rules.violations(obs.gen_p)[0]:
        raise RuntimeError(f"Invalid initial state in {episode}")
    if Path(env.chronics_handler.get_id()).name != episode:
        raise RuntimeError(f"Environment reset to the wrong time series for {episode}")
    if obs.delta_time != 5 or obs.max_step < horizon:
        raise RuntimeError("The episode cannot supply the requested five-minute horizon")
    initial = {name: getattr(obs, name).tolist() for name in
               ("load_p", "load_q", "gen_p", "gen_v", "rho", "topo_vect", "line_status")}
    agent = controller(env.action_space)
    agent.seed(rules.SEED)
    agent.reset(obs)
    no_action = env.action_space({})
    start_calls = env.nb_highres_called
    reward = 0.0
    steps = []
    for index in range(1, horizon + 1):
        if case == "thermal" and index == rules.EVENT:
            obs = derate(env)
        calls = env.nb_highres_called
        start = perf_counter_ns()
        action = agent.act(obs, reward, False)
        decision_ns = perf_counter_ns() - start
        lookahead = env.nb_highres_called - calls
        issued_action = bool(action != no_action)
        applied_limits = env.get_thermal_limit().tolist()
        obs, reward, done, info = env.step(action)
        game_over = bool(done and not obs.line_status.any())
        loading = None if game_over else obs.rho.tolist()
        trips = np.flatnonzero(info["disc_lines"] >= 0).tolist()
        steps.append(dict(
            gen_p=None if game_over else obs.gen_p.tolist(),
            thermal_limits_a=applied_limits,
            load_p=None if game_over else obs.load_p.tolist(),
            load_q=None if game_over else obs.load_q.tolist(),
            step=index, rho=loading, done=bool(done), game_over=game_over,
            controller_command=issued_action, illegal=bool(info["is_illegal"]),
            ambiguous=bool(info["is_ambiguous"]), automatic_trips=trips,
            topology=obs.topo_vect.tolist(), line_status=obs.line_status.tolist(),
            decision_ns=decision_ns, lookahead_calls=lookahead,
        ))
        if index % 72 == 0:
            print(f"  completed step {index}/{horizon}", flush=True)
        if done:
            break

    observed_loading = np.asarray([step["rho"] for step in steps if step["rho"] is not None])
    over = observed_loading > 1.0
    last = steps[-1]
    if last["game_over"]:
        termination = "grid_failure"
    elif len(steps) < horizon:
        termination = "source_ended_early"
    else:
        termination = "horizon_completed"
    summary = dict(
        termination=termination, steps=len(steps),
        steps_with_ac_state=len(observed_loading),
        steps_with_overload=int(over.any(axis=1).sum()) if len(observed_loading) else 0,
        overloaded_line_steps=int(over.sum()),
        max_loading_ratio=float(observed_loading.max()) if len(observed_loading) else None,
        excess_loading_ratio_steps=float(np.maximum(observed_loading - 1.0, 0.0).sum()),
        illegal_actions=sum(step["illegal"] for step in steps),
        ambiguous_actions=sum(step["ambiguous"] for step in steps),
        non_noop_commands=sum(step["controller_command"] for step in steps),
        automatic_line_trips=sum(len(step["automatic_trips"]) for step in steps),
        simulator_lookahead_calls=env.nb_highres_called - start_calls,
        median_decision_ms=median(step["decision_ns"] for step in steps) / 1e6,
        total_decision_seconds=sum(step["decision_ns"] for step in steps) / 1e9,
    )
    summary.update(rules.compliance(initial, steps, termination))
    return initial, steps, summary


def pair(job):
    root, backend, case, episode, horizon, output = job
    start_state = None
    results = {}
    for controller in CONTROLLERS:
        name = controller.__name__
        print(f"Running {episode} {name}", flush=True)
        with grid2op.make(str(root), test=True, backend=backend()) as env:
            initial, steps, summary = rollout(env, controller, episode, horizon, case)
        if start_state is not None and initial != start_state:
            raise RuntimeError(f"Different initial states in {episode}")
        start_state = initial
        payload = json.dumps(dict(initial=initial, steps=steps), allow_nan=False).encode()
        (output / f"{episode}-{name}.json.gz").write_bytes(gzip.compress(payload, mtime=0))
        results[name] = summary
    return episode, results


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--scenario", choices=rules.CASES, default="baseline")
    parser.add_argument("--smoke", action="store_true", help="Run nine steps on episode 0000")
    parser.add_argument("--backend", choices=("pandapower", "lightsim"), default="lightsim")
    parser.add_argument("--workers", type=int, choices=range(1, 7), default=1)
    args = parser.parse_args()
    if args.backend == "lightsim":
        from lightsim2grid import LightSimBackend

        backend = LightSimBackend
        packages = ("grid2op", "pandapower", "numpy", "scipy", "lightsim2grid")
    else:
        backend = PandaPowerBackend
        packages = ("grid2op", "pandapower", "numpy", "scipy")
    with TemporaryDirectory() as temp:
        run(args, backend, packages, Path(temp))


def run(args, backend, packages, temp):
    manifest = rules.specification(args.scenario, args.smoke)
    args.output.mkdir(parents=True, exist_ok=False)
    manifest.update(backend=backend.__name__, python=platform.python_version(),
                    versions={p: version(p) for p in packages})
    with grid2op.make(rules.ENVIRONMENT, test=True, backend=backend()) as env:
        root = Path(env.get_path_env())
        lines = env.name_line.tolist()
        for key, expected in rules.GEN.items():
            if getattr(env, key).tolist() != expected:
                raise RuntimeError(f"Unexpected generator metadata {key}")
        manifest["fixture_sha256"] = fixture_hashes(root)
        manifest["parameters"] = env.parameters.to_dict()
    if args.scenario != "baseline":
        root = copytree(root, temp / rules.ENVIRONMENT, ignore=ignore_patterns("__pycache__"))
        prepare_windows(root, lines, args.scenario)
    manifest["effective_sha256"] = fixture_hashes(root)
    verify_manifest(manifest, args.scenario)
    json_file(args.output / "manifest.json", manifest)
    jobs = [(root, backend, args.scenario, ep, manifest["horizon_steps"], args.output)
            for ep in manifest["episodes"]]
    if args.workers == 1:
        results = dict(map(pair, jobs))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            results = dict(pool.map(pair, jobs))
    json_file(args.output / "summary.json", results)
    check(args.output, args.scenario)


if __name__ == "__main__":
    main()
