"""Fit random-feature rankers on nested blocks and replay validation decisions."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib.metadata import version
import json
import lzma
from pathlib import Path

from . import validation as v
from .verify import require

OUT = v.BASE.parent / "ranker-scaling"
SEEDS = (42, 11, 29)
SIZES = {"S":72, "M":720, "L":7200, "XL":36000}
POLICY = "Ranker6-learned"


def labels():
    return [f"{size}-{seed}" for size in SIZES for seed in SEEDS]


def write(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, allow_nan=False, indent=2)
        stream.write("\n")


def fit(rows, seed, source):
    import numpy as np
    flat = rows.reshape(-1, 9)
    x = np.ascontiguousarray(flat[:,:8])
    mean, scale = x.mean(axis=0), x.std(axis=0).clip(1e-5)
    rng = np.random.default_rng(seed)
    weights = rng.normal(size=(8, 64)) / np.sqrt(8)
    bias = rng.normal(size=64)
    gram, rhs = np.zeros((64,64)), np.zeros(64)
    for start in range(0, len(x), 17280):
        part = slice(start, start+17280)
        hidden = np.tanh((x[part]-mean)/scale @ weights + bias)
        gram += hidden.T @ hidden
        rhs += hidden.T @ np.ascontiguousarray(flat[part,8])
    head = np.linalg.solve(gram + .1*np.eye(64), rhs)
    return dict(source=source, samples=len(x), mean=mean.tolist(), scale=scale.tolist(),
                weights=weights.tolist(), bias=bias.tolist(), head=head.tolist())


def train():
    import numpy as np
    from . import ranker_data as data
    v.verify_manifest()
    require(all(version(k) == expected for k, expected in v.split.PINS["manifest"]["versions"].items()),
            "Simulator changed")
    baseline = json.loads(data.r.MODEL.read_bytes())
    rows, hashes, loads = [], [], []
    models, stats = {}, {}
    for i in range(data.BLOCKS):
        with np.load(data.CACHE / f"{i:02}.npz", allow_pickle=False) as block:
            x, demand = block["rows"], block["loads"]
        require(x.shape == (720,24,9) and demand.shape == (720,11)
                and np.isfinite(x).all() and np.isfinite(demand).all(), "Bad block")
        if i:
            require(np.allclose(demand.sum(1), loads[0].sum(1), atol=.0001, rtol=0), "Demand changed")
        rows.append(x)
        loads.append(demand)
        hashes.append(sha256(x.tobytes()+demand.tobytes()).hexdigest())
        for size, count in SIZES.items():
            if max(1, count//720) != len(rows):
                continue
            samples, inputs = np.concatenate(rows), np.concatenate(loads)
            if size == "S":
                ids = [ep*240 + t for ep in range(3) for t in range(0,144,6)]
                samples, inputs = samples[ids], inputs[ids]
            require(len(samples) == count and len(np.unique(inputs, axis=0)) == count, "Duplicate loads")
            stats[size] = dict(states=count, examples=count*24, synthetic=max(0,count-720),
                               improving=int((samples[:,:,8]<0).sum()), penalty=int((samples[:,:,8]==1).sum()),
                               distinct_rows=len(np.unique(samples.reshape(-1,9), axis=0)))
            for seed in SEEDS:
                models[f"{size}-{seed}"] = fit(samples, seed, baseline["source"])
            print(size, stats[size], flush=True)
    require(models["S-42"] == baseline, "Original model did not reproduce")
    require(len(set(hashes)) == data.BLOCKS, "Repeated training block")
    OUT.mkdir()
    write(OUT / "models.json", models)
    write(OUT / "training.json", dict(block_sha256=hashes, stats=stats,
          generator=v.split.digest(Path(data.__file__)), trainer=v.split.digest(Path(__file__)),
          models=v.split.digest(OUT/"models.json"), split=v.split.digest(v.split.DEST)))


def trace_path(n, ep, offset):
    return OUT / f"{n}-{ep}-{offset}.jsonl.xz"


def check_prediction(env, obs, step, model):
    from . import expanded as x
    audit = step["audit"]
    if step["step"] <= 7:
        return
    noop = audit["candidates"][0]
    skip = ("peak" in noop and not noop["errors"] and not noop["trips"] and noop["peak"] <= .95)
    choices = [] if skip else list(x.ranker.candidates(obs, env.action_space))
    require(audit["pool"] == list(range(len(choices))), "Wrong candidate pool")
    if choices:
        scores = x.ranker.predict(model, [features for _, features in choices])
        require(x.np.allclose(scores, audit["scores"], atol=1e-10, rtol=1e-10), "Wrong model scores")
        base = env.action_space({}).to_vect()
        for entry in audit["candidates"][1:]:
            require(entry["vector"] == x.sparse(choices[entry["id"]][0], base), "Wrong candidate action")


def validate(task):
    from functools import partial
    from . import contingency as c, dqn_guard, replay
    n, ep, offset, stamp, _ = task
    models = json.loads((OUT/"models.json").read_bytes())
    source, opponent = c.make(n)
    path = trace_path(n, ep, offset)
    with source, lzma.open(path, "xb", preset=3) as stream:
        obs = source.reset(seed=42, options={"time serie id": ep, "init ts": offset})
        require(str(obs.get_time_stamp()) == stamp, "Wrong window")
        for line in v.lines(n):
            opponent.target = line
            panel = {}
            job = n, ep, offset, "control" if line < 0 else "outage", POLICY
            for name, model in models.items():
                with source.copy() as env:
                    row = dqn_guard.play(env, job, line, None, model)
                with source.copy() as env:
                    replay.apply_trace(env, row, partial(check_prediction, model=model))
                panel[name] = row
            stream.write(json.dumps(panel, allow_nan=False, separators=(",", ":")).encode()+b"\n")
    print(n, ep, offset, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("fit","validate"))
    if parser.parse_args().stage == "fit":
        train()
    else:
        manifest = v.verify_manifest()
        require(all(version(k) == expected for k, expected in v.split.PINS["manifest"]["versions"].items()),
                "Simulator changed")
        require(v.split.digest(OUT/"models.json") == json.loads((OUT/"training.json").read_bytes())["models"],
                "Weights changed")
        with ProcessPoolExecutor(max_workers=4) as pool:
            list(pool.map(validate, v.jobs(manifest)))
