"""Compare archived PPO6 shortlists to the upstream SavedModel in two environments."""
import argparse
from hashlib import sha256
from pathlib import Path
import urllib.request

import numpy as np

from . import ppo

EXTRA = {
    "ppo-ckpt/saved_model.pb": "82a468d4df13d5af989c7d1ef3090e0f54badaea810b5c16c91f9950ad817f74",
    "ppo-ckpt/variables/variables.index": "c1a648551e7ce019ab0bba72e227b4051000fb52bbd5ae60efb6b728831b862c",
    "ppo-ckpt/variables/variables.data-00000-of-00002": "b4f2c4cdc75cbaa219c4a706cd74b42d6beb4ab991a7ba91a62dd6102091b300",
}
DATA = ppo.ROOT / "decisions.npz"


def dataset(transfer, n1):
    return DATA.with_name("n1.npz" if n1 else "icaps.npz") if n1 or transfer else DATA


def collect(transfer=False, n1=False):
    from . import design, replay

    inputs, scores, ids = [], [], []
    actor = None

    def observe(env, obs, step):
        nonlocal actor
        record = step["audit"]
        if not record["scores"]:
            return
        if actor is None:
            actor = ppo.Actor(env)
        # Reproduce the upstream chosen indices independently of Actor.logits.
        features = np.concatenate(([0], obs.to_vect()))[2:1223].astype(np.float32)
        np.testing.assert_allclose(actor.logits(obs), record["scores"], atol=1e-5, rtol=1e-5)
        inputs.append(features)
        scores.append(record["scores"])
        ids.append([c["id"] for c in record["candidates"][1:]])

    jobs = [j for j in design.jobs() if j[-1] == "PPO6-learned"]
    if n1:
        import json
        import lzma
        from . import contingency as c, contingency_report as report
        folder = Path("docs/benchmark/grid2op-n1/36")
        report.verify(folder, 36)
        jobs = []
        source, opponent = c.make(36)
        with source:
            for ep, lines, name in report.chunks(36):
                source.reset(seed=42, options={"time serie id": ep})
                with lzma.open(folder / name) as stream:
                    for line, data in zip(lines, stream, strict=True):
                        opponent.target = line
                        row = json.loads(data)["PPO6-learned"]
                        with source.copy() as env:
                            replay.apply_trace(env, row, observe)
                        jobs.append(row["job"])
    elif transfer:
        from . import icaps
        folder = Path("docs/benchmark/grid2op-icaps")
        icaps.verify(folder)
        replay.replay(folder, jobs, observe, factory=lambda n, outage: icaps.make(outage),
                      sources=icaps.NAMES)
    else:
        replay.replay(Path("docs/benchmark/grid2op-scale/expanded"), jobs, observe)
    print(len(jobs), "runs,", len(inputs), "actor calls")
    np.savez(dataset(transfer, n1),
             inputs=inputs, scores=np.asarray(scores, dtype=np.float32), ids=ids)



def check(transfer=False, n1=False):
    ppo.verify()
    for name, digest in EXTRA.items():
        path = ppo.ROOT / name
        if not path.exists():
            with urllib.request.urlopen(ppo.BASE + name, timeout=90) as response:
                data = response.read()
            if sha256(data).hexdigest() != digest:
                raise ValueError(f"Unexpected download for {name}")
            path.write_bytes(data)
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected model file {name}")

    import tensorflow as tf

    with np.load(dataset(transfer, n1), allow_pickle=False) as data:
        inputs, scores, ids = (data[k] for k in ("inputs", "scores", "ids"))
    count = 793 if n1 else 249 if transfer else 242
    if (inputs.shape, scores.shape, ids.shape) != ((count, 1221), (count, 208), (count, 6)):
        raise ValueError("Incomplete decision set")
    model = tf.saved_model.load(str(ppo.ROOT / "ppo-ckpt"))
    result = model.signatures["serving_default"](input_1=tf.constant(inputs))
    logits = result["output_1"].numpy()
    probabilities = result["output_2"].numpy()
    expected = tf.nn.softmax(scores).numpy()
    for name, actual, reference, tolerance in (
        ("logits", logits, scores, 5e-4),
        ("probabilities", probabilities, expected, 5e-6),
    ):
        print(name, "maximum absolute error", np.max(np.abs(actual - reference)))
        np.testing.assert_allclose(actual, reference, atol=tolerance, rtol=0, equal_nan=False)
    # Use upstream probability ordering and exclusions before any legality filtering.
    shortlists = [[i for i in row.argsort()[::-1] if i not in (3, 39)][:6]
                  for row in probabilities]
    np.testing.assert_array_equal(shortlists, ids)
    print(len(ids), "matching ordered shortlists on", len(np.unique(inputs, axis=0)),
          "distinct inputs with TensorFlow", tf.__version__)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("collect", "check"))
    panel = parser.add_mutually_exclusive_group()
    panel.add_argument("--icaps", action="store_true")
    panel.add_argument("--n1", action="store_true")
    args = parser.parse_args()
    (collect if args.stage == "collect" else check)(args.icaps, args.n1)
