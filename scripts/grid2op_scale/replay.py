"""Replay archived actions without model inference and compare the solved trajectories."""

import argparse
from itertools import groupby
from pathlib import Path

import numpy as np

from . import audit, design as d
from .expanded import make, state
from .verify import require


def compare(actual, expected):
    for k, values in expected.items():
        if k in ("line_status", "topo_vect"):
            require(actual[k] == values, "Different topology or line status")
        else:
            require(np.allclose(actual[k], values, atol=1e-4, rtol=1e-5), f"Different {k}")


def replay(folder, jobs, observe=None, *, factory=make, sources=None):
    # The protocol orders runs by window with all outages last.
    def group(job):
        return (*job[:3], job[3] == "outage")
    for (n, ep, offset, outage), window in groupby(jobs, key=group):
        with factory(n, outage) as source:
            opts = {"time serie id": ep}
            if offset:
                opts["init ts"] = offset
            source.reset(seed=42, options=opts)
            for job in window:
                row = audit.read(folder, job)
                audit.score(row, job, source_name=sources[ep] if sources else None)
                with source.copy() as env:
                    apply_trace(env, row, observe)
                print("Reproduced", d.key(job), flush=True)


def apply_trace(env, row, observe=None):
    obs = env.get_obs()
    require(str(obs.get_time_stamp()) == row["timestamp"], "Wrong time")
    compare(state(obs), row["initial"])
    for t in row["steps"]:
        limits = np.array(t["limits"], dtype=np.float32)
        if not np.array_equal(env.get_thermal_limit(), limits):
            env.observation_space.obs_env.reset()
            env.set_thermal_limit(limits)
            if observe is not None:
                obs = env.observation_space(env=env)
        if observe is not None:
            observe(env, obs, t)
        vector = env.action_space({}).to_vect().copy()
        for i, value in t["audit"]["issued"]:
            vector[i] = value
        obs, _, done, info = env.step(env.action_space.from_vect(vector))
        if "attacked" in t:
            attack = info["opponent_attack_line"]
            require(([] if attack is None else np.flatnonzero(attack).tolist()) == t["attacked"],
                    "Different outage target")
        require(bool(done) == t["failed"] and bool(info["is_illegal"]) == t["illegal"]
                and bool(info["is_ambiguous"]) == t["ambiguous"], "Different action outcome")
        require(np.flatnonzero(info["disc_lines"] >= 0).tolist() == t["trips"]
                and info["opponent_attack_duration"] == t["outage_remaining"], "Different trips or outage")
        if not done:
            compare(state(obs), t["state"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--all", action="store_true", help="Replay all 552 traces instead of a sample")
    args = parser.parse_args()
    jobs = d.jobs() if args.all else [
        (36,0,0,"strong","PPO6-learned"), (36,1,48,"outage","Ranker6-random29"),
        (36,1,24,"mild","Switch24"), (118,0,0,"strong","Ranker6-learned"),
        (118,1,216,"outage","Constraint24"), (118,1,24,"control","Topology24")]
    replay(args.folder, jobs)


if __name__ == "__main__":
    main()
