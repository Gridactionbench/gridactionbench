"""Replay both DDDQN orders and independently reconstruct the Q network in TensorFlow."""
import argparse
from collections import deque
from hashlib import sha256
import numpy as np

from . import dddqn as d

DATA = d.ROOT / "verification.npz"


def collect():
    from . import dqn_report as report, contingency as c, replay, expanded as x
    report.verify()
    features, scores, ids = [], [], []
    frames = deque(maxlen=4)
    source, opponent = c.make(36)
    with source:
        actor = d.Actor(source)
        with np.load(d.ROOT / "track1_885_actions.npz", allow_pickle=False) as file:
            vectors = file["all_actions"][59:809]
        base = source.action_space({}).to_vect()
        for a, vector in zip(actor.actions, vectors, strict=True):
            np.testing.assert_array_equal(a.to_vect(), vector)

        def observe(env, obs, step):
            frames.append(d.frame(obs))
            record = step["audit"]
            for candidate in record["candidates"][1:]:
                action = actor.actions[candidate["id"]]
                if candidate["vector"] != x.sparse(action, base):
                    raise ValueError("Wrong action mapping")
            if record["scores"]:
                features.append(np.concatenate(frames))
                scores.append(record["scores"])
                ids.append([candidate["id"] for candidate in record["candidates"][1:]])

        count = 0
        for ep, line, _, rows in report.records():
            if line < 0:
                source.reset(seed=42, options={"time serie id": ep})
            opponent.target = line
            for row in rows.values():
                frames.clear()
                with source.copy() as env:
                    replay.apply_trace(env, row, observe)
                count += 1
    print(count, "replays,", len(features), "inferences")
    np.savez(DATA, x=features, q=np.asarray(scores, dtype=np.float32), ids=ids)


def compare(strict=False):
    import h5py
    import tensorflow as tf
    path = d.ROOT / "DDDQN.h5"
    if sha256(path.read_bytes()).hexdigest() != d.HASHES["models/DDDQN.h5"]:
        raise ValueError("Wrong checkpoint")
    with np.load(DATA, allow_pickle=False) as data:
        x, expected, ids = data["x"], data["q"], data["ids"]
    if x.shape != (809, 2976) or expected.shape != (809, 750) or ids.shape != (809, 6):
        raise ValueError("Incomplete DDDQN evidence")
    with h5py.File(path, "r") as f:
        def layer(name, z, activate=True):
            group = f[f"model_weights/{name}/{name}"]
            y = tf.nn.bias_add(tf.matmul(z, group["kernel:0"][:]), group["bias:0"][:])
            return tf.nn.leaky_relu(y, alpha=.01) if activate else y

        hidden = layer("fc_4", layer("fc_3", layer("fc_2", layer("fc_1", tf.constant(x)))))
        a = layer("adv", layer("fc_adv", hidden), False)
        v = layer("val", layer("fc_val", hidden), False)
        q = (v + (a - tf.reduce_mean(a, axis=1, keepdims=True))).numpy()[:, 59:809]
    top = np.argsort(-q, axis=1, kind="stable")[:, :6]
    print("Maximum absolute Q difference", np.max(abs(q - expected)))
    print("Exact ordered matches", np.all(top == ids, axis=1).sum(), "of", len(ids))
    print("Same sets", np.all(np.sort(top) == np.sort(ids), axis=1).sum())
    print("Scores beyond 1e-4", np.count_nonzero(abs(q - expected) > 1e-4))
    # Resolve differences using float64 arithmetic on the original float32 tensors.
    with h5py.File(path, "r") as f:
        def dense(name, z):
            group = f[f"model_weights/{name}/{name}"]
            y = z @ group["kernel:0"][:] + group["bias:0"][:]
            return y if name in ("adv", "val") else np.where(y > 0, y, y * .01)

        z = x.astype(np.float64)
        for name in ("fc_1", "fc_2", "fc_3", "fc_4"):
            z = dense(name, z)
        advantage = dense("adv", dense("fc_adv", z))
        reference = (dense("val", dense("fc_val", z)) + advantage
                     - advantage.mean(axis=1, keepdims=True))[:, 59:809]
    for name, numbers in (("TensorFlow", q), ("archive", expected)):
        print(name, "max error vs float64", np.max(abs(numbers - reference)))
    ranked = np.argsort(-reference, axis=1, kind="stable")[:, :6]
    print("Float64 ordered matches", np.all(ranked == ids, axis=1).sum())
    np.testing.assert_array_equal(ranked, ids)
    np.testing.assert_array_equal(top, ids)
    if strict:
        np.testing.assert_allclose(q, expected, atol=1e-4, rtol=0, equal_nan=False)
    elif np.any(abs(q - expected) > 1e-4):
        print("Rankings agree. Strict score parity at 1e-4 FAILED.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("collect", "compare"))
    parser.add_argument("--strict", action="store_true", help="Also require score parity at 1e-4")
    args = parser.parse_args()
    if args.mode == "collect":
        collect()
    else:
        compare(args.strict)
