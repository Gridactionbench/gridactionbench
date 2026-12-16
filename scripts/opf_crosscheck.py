"""Independently recompute complex branch flows and bus balances on the OPF pilot."""
import argparse
import json
from math import cos, sin
from pathlib import Path
import sys

from .grid2op_scale.verify import require


def independent(grid, point, tol):
    nodes, edges = grid["nodes"], grid["edges"]
    base = grid["context"][0][0][0]
    vm, theta, pg, qg = point
    voltage = [float(v) * complex(cos(float(a)), sin(float(a))) for v, a in zip(vm, theta, strict=True)]
    balance = [0j] * len(voltage)
    for group, sign in (("generator", 1), ("load", -1)):
        link = edges[group + "_link"]
        values = list(zip(pg, qg, strict=True)) if group == "generator" else nodes["load"]
        for i, k in zip(link["senders"], link["receivers"], strict=True):
            p, q = values[i][:2]
            balance[k] += sign * complex(p, q)
    shunts = edges["shunt_link"]
    for i, k in zip(shunts["senders"], shunts["receivers"], strict=True):
        b, g = nodes["shunt"][i][:2]
        balance[k] -= complex(g, -b) * abs(voltage[k])**2

    overloads = []
    for family in ("ac_line", "transformer"):
        branch = edges[family]
        for row, (i, j, f) in enumerate(zip(branch["senders"], branch["receivers"], branch["features"], strict=True)):
            if family == "ac_line":
                _, _, bf, bt, r, x, rating, *_ = f
                tap = 1
            else:
                _, _, r, x, rating, _, _, ratio, shift, bf, bt = f
                tap = (ratio or 1) * complex(cos(shift), sin(shift))
            vi, vj = voltage[i], voltage[j]
            internal_v = vi / tap
            series_i = (internal_v - vj) / complex(r, x)
            sf = vi * ((series_i + 1j * bf * internal_v) / complex(tap).conjugate()).conjugate()
            st = vj * (-series_i + 1j * bt * vj).conjugate()
            balance[i] -= sf
            balance[j] -= st
            flow = max(abs(sf), abs(st))
            if rating > 0 and flow > rating + tol:
                overloads.append({"family": family, "row": row, "excess_mva": (flow-rating)*base})
    return dict(max_p_residual_mw=max(abs(s.real) for s in balance)*base,
                max_q_residual_mvar=max(abs(s.imag) for s in balance)*base,
                power_balance_buses=sum(max(abs(s.real), abs(s.imag)) > tol for s in balance),
                thermal_branches=len(overloads), overloads=overloads)


def run():
    import numpy as np
    from . import graphkit_opf as genco, gridsfm_opf as experiment

    runs = Path("runs")
    sys.path.insert(0, str((runs/"gridsfm/upstream/model").resolve()))
    from gridsfm import load_model, predict

    sample = runs/"gridsfm/upstream/model/samples/case500_goc.pyg.json"
    checkpoint = runs/"gridsfm/gridsfm_open_v1.1.pt"
    scenario = json.loads(experiment.verified_bytes(sample, experiment.SAMPLE_SHA256, text=True))
    grid = scenario["grid"]
    case = experiment.make_case(grid)
    tol = experiment.TOLERANCE
    bus, gen = (np.array(scenario["solution"]["nodes"][kind]) for kind in ("bus","generator"))
    witness = independent(grid, (bus[:,1],bus[:,0],gen[:,0],gen[:,1]), tol)
    require(witness["power_balance_buses"] == witness["thermal_branches"] == 0, "Invalid witness")
    experiment.verified_bytes(checkpoint, experiment.CHECKPOINT_SHA256)
    out = predict(load_model(checkpoint, device="cpu"), sample)
    points = dict(gridsfm=tuple(out[k].numpy().astype(float) for k in ("V","theta","Pg","Qg")),
                  genco=genco.predict(case,runs/"graphkit/checkpoint")[0])
    cold = experiment.solve(case)
    require(cold["solver_success"] and cold["feasible"], "Infeasible reference")
    measurements = {}
    for name, point in points.items():
        folder = "graphkit" if name == "genco" else "gridsfm"
        saved = json.loads((runs/folder/"case500-comparison.json").read_bytes())
        require(saved["case_sha256"] == experiment.SAMPLE_SHA256 and
                abs(cold["objective"]-saved["cold_ac_opf"]["objective"]) < 1e-5, "Reference drift")
        measured = independent(grid,point,tol)
        shared = experiment.assess(case,point)
        original = saved["raw_"+name]
        require(shared["violations"] == original["violations"], "Changed feasibility")
        for key in ("power_balance_buses","thermal_branches"):
            require(measured[key] == original["violations"][key], "Independent count mismatch")
        for key in ("max_p_residual_mw","max_q_residual_mvar"):
            require(abs(measured[key]-shared[key]) < 1e-8 and abs(measured[key]-original[key]) < 1e-5,
                    "Independent balance mismatch")
        warm = experiment.solve(case,point)
        require(warm["solver_success"] == saved[name+"_warm_ac_opf"]["solver_success"], "Solver drift")
        measured.update(warm_solver_message=warm["solver_message"], warm_iterations=warm["iterations"])
        measurements[name] = measured
    return dict(case_sha256=experiment.SAMPLE_SHA256,base_mva=case["baseMVA"],tolerance_pu=tol,
                witness=witness,models=measurements,cold_ac_opf=cold)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = json.dumps(run(), allow_nan=False, indent=2)
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(payload+"\n")
    print(payload)
