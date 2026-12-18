"""Generate nested Case-14 training blocks. Never reads evaluation series."""
import argparse
import bz2
from concurrent.futures import ProcessPoolExecutor
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from . import ranker as r
from .verify import require

CACHE = Path("runs/grid2op/ranker-blocks")
BLOCKS = 50
STEPS = 240


def distribute(values, factors):
    weighted = values * factors
    totals = values.sum(axis=1, keepdims=True)
    result = weighted * totals / weighted.sum(axis=1, keepdims=True)
    require(np.allclose(result.sum(axis=1), totals[:,0]), "Changed aggregate demand")
    return result


def augment(root, dest, variant):
    for ep in r.rules.SOURCES:
        folder = dest / ep
        folder.mkdir()
        rng = np.random.default_rng([20261216, variant, int(ep)])
        factors = rng.uniform(.90, 1.10, 11)
        for src in sorted((root / "chronics" / ep).iterdir()):
            out = folder / src.name
            if not variant or not src.name.startswith("load_"):
                out.write_bytes(src.read_bytes())
                continue
            with bz2.open(src, "rt") as stream:
                header = next(stream)
                values = np.loadtxt(stream, delimiter=";")
            buf = io.StringIO()
            buf.write(header)
            np.savetxt(buf, distribute(values, factors), fmt="%.9f", delimiter=";")
            out.write_bytes(bz2.compress(buf.getvalue().encode()))


def block(variant):
    target = CACHE / f"{variant:02}.npz"
    if target.exists():
        return
    root = Path(r.grid2op.__file__).parent / "data" / r.rules.ENVIRONMENT
    require(r.rules.digest(r.fixture_hashes(root)) == json.loads(r.MODEL.read_bytes())["source"], "Source")
    rows, loads = [], []
    with TemporaryDirectory(dir=CACHE) as tmp:
        augment(root, Path(tmp), variant)
        with r.grid2op.make(r.rules.ENVIRONMENT, test=True, backend=r.LightSimBackend(),
                            chronics_path=str(Path(tmp).resolve())) as env:
            for ep in r.rules.SOURCES:
                obs = env.reset(seed=42, options={"time serie id":ep})
                require(Path(env.chronics_handler.get_id()).resolve() == Path(tmp).resolve()/ep, "Wrong source")
                noop = env.action_space({})
                for step in range(STEPS):
                    ref, _, done, _ = obs.simulate(noop)
                    require(not done and obs.line_status.all(), f"Bad reference {variant}/{ep}/{step}")
                    loads.append(obs.load_p.copy())
                    examples = []
                    for action, features in r.candidates(obs, env.action_space):
                        pred, _, fail, info = obs.simulate(action)
                        bad = fail or info["is_illegal"] or info["is_ambiguous"] or any(info["disc_lines"] >= 0)
                        cost = 1. if bad else min(1., float(max(pred.rho) - max(ref.rho)))
                        examples.append(features+[cost])
                    require(len(examples) == 24, "Incomplete candidate set")
                    rows.append(examples)
                    obs, _, done, _ = env.step(noop)
                    require(not done, "Early termination")
    temp = target.with_suffix(".part")
    with temp.open("xb") as stream:
        np.savez_compressed(stream, rows=rows, loads=loads)
    temp.rename(target)
    print("Completed", variant, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()
    CACHE.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(block, range(BLOCKS)))
