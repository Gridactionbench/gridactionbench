"""Replay every changed N-1 policy from reset, preserving the original archives."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib.metadata import version
import json
import lzma

from . import contingency as c, contingency_report as report, guard_report
from .dqn_report import BASE
from .gate_review import veto
from .verify import PINS, require


def batch(args):
    from . import expanded as x, dqn_guard, replay
    n, ep, lines, name = args
    folder = BASE.parent / str(n)
    ref = folder / name
    target = folder / "guard" / name
    require(sha256(ref.read_bytes()).hexdigest() ==
            json.loads((folder / "summary.json").read_bytes())["sha256"][name], "Original changed")
    model = json.loads(x.ranker.MODEL.read_bytes())
    source, opponent = c.make(n)
    with source, lzma.open(ref) as stream, lzma.open(target, "xb", preset=3) as output:
        source.reset(seed=42, options={"time serie id": ep})
        actor = x.ppo.Actor(source) if n == 36 else None
        for line, raw in zip(lines, stream, strict=True):
            opponent.target = line
            changes = {}
            for policy, original in json.loads(raw).items():
                if not any(veto(t["audit"]) for t in original["steps"]):
                    continue
                job = n, ep, 0, "outage" if line >= 0 else "control", policy
                with source.copy() as env:
                    row = dqn_guard.play(env, job, line, actor, model)
                guard_report.checked(row, original, job, line)
                with source.copy() as env:
                    replay.apply_trace(env, row)
                changes[policy] = row
            output.write(json.dumps(changes, allow_nan=False, separators=(",", ":")).encode() + b"\n")
    print(name, flush=True)


def main():
    from . import ranker
    pins = PINS["manifest"]
    require(all(version(k) == v for k, v in pins["versions"].items()), "Changed simulator")
    require(sha256(ranker.MODEL.read_text().encode()).hexdigest() == pins["ranker_sha256"], "Ranker")
    for n in c.LINES:
        (BASE.parent / str(n) / "guard").mkdir()
    with ProcessPoolExecutor(max_workers=3) as pool:
        list(pool.map(batch, [(n, *chunk) for n in c.LINES for chunk in report.chunks(n)]))


if __name__ == "__main__":
    main()
