"""Numeric adapter for the NeurIPS 2020 robustness Double Dueling DQN."""
from collections import deque
from hashlib import sha256
from pathlib import Path
import urllib.request

import numpy as np

ROOT = Path("runs/grid2op/dddqn")
REV = "fdb01cc42253e948562453d2fb3249fe1ded37e0"
URL = f"https://raw.githubusercontent.com/lujasone/NeurIPS_2020_L2RPN_Comp_An_Approach/{REV}/Robustness_Track/"
HASHES = {
    "models/DDDQN.h5": "1ffb8efa005f5f401819743270d0cb424a8e92fb60a2412aac8d2503099a12c8",
    "track1_885_actions.npz": "db5b79f6461b199c03a4db512759e8b9f0590b98b68f1a9dce65a8d5b845fff7",
}
LAYERS = ("fc_1", "fc_2", "fc_3", "fc_4", "fc_adv", "adv", "fc_val", "val")


def prepare():
    import h5py
    ROOT.mkdir(parents=True, exist_ok=True)
    for name, digest in HASHES.items():
        path = ROOT / Path(name).name
        if not path.exists():
            with urllib.request.urlopen(URL + name, timeout=120) as response:
                payload = response.read()
            if sha256(payload).hexdigest() != digest:
                raise ValueError(name)
            path.write_bytes(payload)
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(name)
    # Read named arrays only. Never deserialize Keras model code.
    with h5py.File(ROOT / "DDDQN.h5", "r") as model:
        arrays = {name + suffix: model[f"model_weights/{name}/{name}/{field}:0"][:]
                  for name in LAYERS for suffix, field in (("w", "kernel"), ("b", "bias"))}
    np.savez(ROOT / "numeric.npz", **arrays)
    print(sha256(b"".join(arrays[k].tobytes() for k in sorted(arrays))).hexdigest())


def frame(obs):
    parts = []
    for field in ("gen_p", "load_p", "p_or", "a_or", "p_ex", "a_ex", "rho", "topo_vect",
                  "line_status", "timestep_overflow", "time_before_cooldown_line", "time_before_cooldown_sub"):
        x = np.nan_to_num(getattr(obs, field).astype(np.float32))
        norm = np.linalg.norm(x)
        if norm > 1e6:
            x = x / norm * 10
        parts.append(x if field in ("rho", "topo_vect", "line_status") else x / 100)
    return np.concatenate(parts).reshape(744)


class Actor:
    def __init__(self, env):
        with np.load(ROOT / "numeric.npz", allow_pickle=False) as data:
            self.weights = dict(data)
        if sha256(b"".join(self.weights[k].tobytes() for k in sorted(self.weights))).hexdigest() != "8f35ae9e190f6fbf8e37d00b53fd0b99c9a919ac381f8c373f7ac595cde5593f":
            raise ValueError("Unexpected DDDQN weights")
        path = ROOT / "track1_885_actions.npz"
        if sha256(path.read_bytes()).hexdigest() != HASHES[path.name]:
            raise ValueError("Unexpected action table")
        with np.load(path, allow_pickle=False) as data:
            rows = data["all_actions"][59:809]
        masks = rows[:, 236:413]
        if (masks.shape != (750, 177) or not np.isin(masks, [0, 1]).all()
                or rows[:, :236].any() or rows[:, 413:].any() or len(np.unique(masks, axis=0)) != 750):
            raise ValueError("Invalid topology subset")
        self.actions = [env.action_space({"change_bus": m.astype(bool)}) for m in masks]
        if any(sum(a.get_topological_impact()[1]) != 1 for a in self.actions):
            raise ValueError("Expected single-substation actions")
        self.frames = deque(maxlen=4)

    def predict(self):
        def dense(x, name):
            y = x @ self.weights[name + "w"] + self.weights[name + "b"]
            return y if name in ("adv", "val") else np.maximum(y, .01 * y)

        x = np.concatenate(self.frames).reshape(2976)
        for name in LAYERS[:4]:
            x = dense(x, name)
        a = dense(dense(x, "fc_adv"), "adv")
        v = dense(dense(x, "fc_val"), "val")
        return (v + (a - a.mean()))[59:809]


if __name__ == "__main__":
    prepare()
