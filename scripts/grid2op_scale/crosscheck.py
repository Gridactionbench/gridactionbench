"""Cross-check published per-run outcomes directly from states, without the shared scorer."""
import json
import lzma
from pathlib import Path

ROOT = Path("docs/benchmark/grid2op-n1")


def check(folder, n):
    spec = json.loads(Path(__file__).with_name("pins.json").read_bytes())["grids"][str(n)]
    gen = spec["generators"]
    report = json.loads((folder / "summary.json").read_bytes())
    results = {(e, line): data for e, line, data in report["cases"]}
    checked = 0
    for file in sorted(folder.glob("*.jsonl.xz")):
        with lzma.open(file) as raw:
            for record in raw:
                for policy, trace in json.loads(record).items():
                    ep, line = trace["job"][1], trace["line"]
                    prev = trace["initial"]["gen_p"]
                    clean = True
                    voltage = True
                    for t in trace["steps"]:
                        state = t["state"]
                        if state is None or t["illegal"] or t["ambiguous"] or t["trips"]:
                            clean = False
                        if state is None:
                            break
                        for i, power in enumerate(state["gen_p"]):
                            if power > gen["gen_pmax"][i] + .001 or power < gen["gen_pmin"][i] - .001:
                                clean = False
                            if gen["gen_redispatchable"][i]:
                                diff = power - prev[i]
                                if diff > gen["gen_max_ramp_up"][i] + .001 or -diff > gen["gen_max_ramp_down"][i] + .001:
                                    clean = False
                        prev = state["gen_p"]
                        for i, on in enumerate(state["line_status"]):
                            if on:
                                if state["a_or"][i] > spec["ratings"][i]:
                                    clean = False
                                for side in ("or", "ex"):
                                    ratio = state["v_" + side][i] / spec["kv_" + side][i]
                                    if ratio < .9 or ratio > 1.1:
                                        voltage = False
                    survived = len(trace["steps"]) == 18 and trace["steps"][-1]["state"] is not None
                    actual = [int(survived), int(clean and survived), int(clean and survived and voltage)]
                    if line == -1:
                        m = report["controls"][str(ep)][policy]
                        expected = [m[k] for k in ("survived", "compliant", "extended_compliant")]
                    else:
                        expected = results[ep, line][policy][:3]
                    if actual != expected:
                        raise ValueError((file, line, policy, actual, expected))
                    checked += 1
    return checked


if __name__ == "__main__":
    for label, n in (("36", 36), ("118", 118), ("dddqn", 36)):
        print(label, check(ROOT / label, n), flush=True)
