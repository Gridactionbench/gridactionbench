"""Train a grid-size-independent action ranker on case-14 development inputs."""

from argparse import ArgumentParser
from itertools import combinations
import json
from pathlib import Path

import grid2op
from lightsim2grid import LightSimBackend
import numpy as np

from scripts.grid2op_case14 import protocol as rules
from scripts.grid2op_case14.pilot import fixture_hashes

MODEL = Path(__file__).with_name("ranker.json")
BUDGET = 24


def candidates(obs, space):
    """Group two line ends on bus 2 at a substation near a loaded line."""
    by_sub = [[] for _ in range(obs.n_sub)]
    for subs, positions, powers in ((obs.line_or_to_subid, obs.line_or_pos_topo_vect, obs.p_or),
                                    (obs.line_ex_to_subid, obs.line_ex_pos_topo_vect, obs.p_ex)):
        for i, sub in enumerate(subs):
            if obs.line_status[i]:
                by_sub[sub].append((i, positions[i], float(powers[i])))
    choices = []
    for sub, ends in enumerate(by_sub):
        if obs.time_before_cooldown_sub[sub] or obs.sub_info[sub] < 4 or len(ends) < 3:
            continue
        offset = int(sum(obs.sub_info[:sub]))
        topo = obs.topo_vect[offset:offset + obs.sub_info[sub]]
        if not np.all(topo == 1):
            continue
        total = sum(abs(p) for _, _, p in ends) + 1e-6
        for (i, a, x), (j, b, y) in combinations(ends, 2):
            hot, cold = sorted((float(obs.rho[i]), float(obs.rho[j])), reverse=True)
            features = [hot, cold, abs(x+y)/total, abs(x-y)/total, (x*y < 0)*1.,
                        len(ends)/10, float(max(obs.rho)), (abs(x)+abs(y))/total]
            choices.append((-hot, -cold, sub, a-offset, b-offset, features))
    for _, _, sub, a, b, features in sorted(choices)[:BUDGET]:
        buses = np.ones(obs.sub_info[sub], dtype=int)
        buses[[a,b]] = 2
        yield space({"set_bus": {"substations_id": [(sub, buses)]}}), features


def train(output):
    samples, targets = [], []
    with grid2op.make(rules.ENVIRONMENT, test=True, backend=LightSimBackend()) as env:
        pins = json.loads((Path(__file__).parents[1]/"grid2op_case14/pins.json").read_bytes())
        source = rules.digest(fixture_hashes(Path(env.get_path_env())))
        if source != pins["baseline"]:
            raise ValueError("Unexpected training data")
        for episode in rules.SOURCES:
            obs = env.reset(seed=42, options={"time serie id": episode})
            noop = env.action_space({})
            for index in range(144):
                if index % 6 == 0:
                    ref, _, done, _ = obs.simulate(noop)
                    if done:
                        raise ValueError("Unsolved training reference")
                    for action, features in candidates(obs, env.action_space):
                        pred, _, fail, info = obs.simulate(action)
                        bad = fail or info["is_illegal"] or info["is_ambiguous"] or any(info["disc_lines"] >= 0)
                        cost = 1. if bad else min(1., float(max(pred.rho) - max(ref.rho)))
                        samples.append(features)
                        targets.append(cost)
                obs, _, done, _ = env.step(noop)
                if done:
                    raise ValueError("Training trajectory ended early")
    x = np.asarray(samples)
    mean, scale = x.mean(axis=0), x.std(axis=0).clip(1e-5)
    rng = np.random.default_rng(42)
    weights = rng.normal(size=(x.shape[1], 64)) / np.sqrt(x.shape[1])
    bias = rng.normal(size=64)
    hidden = np.tanh((x-mean)/scale @ weights + bias)
    head = np.linalg.solve(hidden.T @ hidden + 0.1*np.eye(64), hidden.T @ targets)
    model = dict(source=source, samples=len(x), mean=mean.tolist(), scale=scale.tolist(),
                 weights=weights.tolist(), bias=bias.tolist(), head=head.tolist())
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(model, stream, allow_nan=False)
        stream.write("\n")
    print("Training examples", len(x))


def predict(model, features):
    mean, scale, weights, bias, head = (np.asarray(model[k]) for k in ("mean","scale","weights","bias","head"))
    return np.tanh((np.asarray(features)-mean)/scale @ weights + bias) @ head


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    train(parser.parse_args().output)
