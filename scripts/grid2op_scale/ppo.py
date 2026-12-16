"""Inference-only adapter for one pinned NeurIPS 2020 PPO actor."""

from hashlib import sha256
from pathlib import Path
import urllib.request

import numpy as np

REVISION = "05d6e2f6219449a55f3378d62743cbff85e245b0"
BASE = f"https://raw.githubusercontent.com/Aspirin96/L2RPN_NIPS_2020_a_PPO_Solution/{REVISION}/submission/"
WEIGHTS = "ppo-ckpt/variables/variables.data-00001-of-00002"
HASHES = {
    WEIGHTS: "515193b9e24ee7c8b7c241e603fe9851344761bb6af56371891b409afab32353",
    "actions62.npy": "729fdbc22c47018e1672227b9610abbf829adaa3fdf1b0dba061c2dd6cab2dd7",
    "actions146.npy": "c4e22afe334a94cf70d1fd19700733e017634bd8441912d27bcb19053a48593b",
}
ROOT = Path("runs/grid2op/ppo")


def verify(download=False):
    for name, expected in HASHES.items():
        path = ROOT / name
        if download and not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with urllib.request.urlopen(BASE + name, timeout=90) as response:
                payload = response.read()
            if sha256(payload).hexdigest() != expected:
                raise ValueError("Unexpected model download")
            path.write_bytes(payload)
        if sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Wrong PPO artifact: {name}")


class Actor:
    def __init__(self, env):
        verify()
        if (env.n_sub, env.n_gen, env.n_load, env.n_line, env.dim_topo) != (36,22,37,59,177):
            raise ValueError("PPO checkpoint requires the NeurIPS 2020 track 1 grid")
        # The pinned checkpoint index stores four dense kernels and biases
        # followed by the actor head, then the unused value network.
        params = np.fromfile(ROOT / WEIGHTS, dtype="<f4")
        self.layers = []
        start = 0
        for inputs, outputs in [(1221, 1000)] + [(1000, 1000)] * 3 + [(1000, 208)]:
            end = start + inputs * outputs
            self.layers.append((params[start:end].reshape(inputs, outputs), params[end:end+outputs]))
            start = end + outputs
        if start * 4 != 17732832 or not np.isfinite(params[:start]).all():
            raise ValueError("Unexpected actor layout")
        vectors = np.concatenate([np.load(ROOT / f"actions{n}.npy", allow_pickle=False) for n in (62,146)])
        masks = vectors[:,236:413]
        if masks.shape != (208,177) or not np.isin(masks, [0,1]).all():
            raise ValueError("Wrong action table")
        self.actions = [env.action_space({"change_bus": mask.astype(bool)}) for mask in masks]
        if any(sum(a.get_topological_impact()[1]) != 1 for a in self.actions):
            raise ValueError("Action table does not map to single substations")

    def logits(self, obs):
        # Original actor excludes year and stops after duration_next_maintenance.
        fields = obs.attr_list_vect
        stop = fields.index("duration_next_maintenance") + 1
        x = np.concatenate([np.atleast_1d(getattr(obs,k)) for k in fields[1:stop]]).astype(np.float32)
        if x.shape != (1221,) or not np.isfinite(x).all():
            raise ValueError("Incompatible observation")
        for w,b in self.layers[:-1]:
            x = np.maximum(x @ w + b, 0)
        w,b = self.layers[-1]
        logits = x @ w + b
        if not np.isfinite(logits).all():
            raise ValueError("Non-finite logits")
        return logits

    def rank(self, obs):
        logits = self.logits(obs)
        return [self.actions[i] for i in np.argsort(-logits, kind="stable") if i not in (3,39)]


if __name__ == "__main__":
    verify(download=True)
