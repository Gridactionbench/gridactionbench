"""Compare GridSFM and conventional AC optimal power flow on case500_goc."""
from argparse import ArgumentParser
from copy import deepcopy
from hashlib import sha256
from importlib.metadata import version
import json
import os
import platform
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import numpy as np
from scipy.sparse import csr_matrix
from pandapower.pypower import idx_brch as br
from pandapower.pypower import idx_bus as bu
from pandapower.pypower import idx_gen as ge
from pandapower.pypower.makeYbus import makeYbus
from pandapower.pypower.opf import opf
from pandapower.pypower.ppoption import ppoption

SAMPLE = "case500_goc.pyg.json"
SAMPLE_SHA256 = "ec66e6a56e96d9ff8b0f4f942ce4d7f22c541b2c826bd2361a9ca503e3c4b2ed"
CHECKPOINT_SHA256 = "f8a4396122e603e8303afdebe3b093819c0f64dac0878394aed0bd63205fd831"
UPSTREAM_REVISION = "1ca775fd436d7ce013a1c0ab946e61ac7ef59ad6"
TOLERANCE = 1e-5  # per-unit for power/voltage, radians for angle differences


def verified_bytes(path, expected, *, text=False):
    data = path.read_bytes()
    if text:
        data = data.replace(b"\r\n", b"\n")
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected SHA-256 for {path.name}")
    return data


def attached_buses(edges, key, count, bus_count):
    links = edges[key]
    sources = np.asarray(links["senders"], dtype=int)
    targets = np.asarray(links["receivers"], dtype=int)
    if (sorted(sources) != list(range(count)) or targets.shape != sources.shape
            or np.any((targets < 0) | (targets >= bus_count))):
        raise ValueError(f"Invalid node links in {key}")
    return targets[np.argsort(sources)]


def make_case(grid):
    """Convert the pinned sample's per-unit graph to PYPOWER's AC-OPF matrices."""
    nodes, edges = grid["nodes"], grid["edges"]
    base = float(grid["context"][0][0][0])
    voltage = np.array(nodes["bus"])
    generation = np.array(nodes["generator"])
    bus_count, gen_count = len(voltage), len(generation)
    bus = np.zeros((bus_count, bu.bus_cols))
    bus[:, bu.BUS_I] = np.arange(bus_count)
    bus[:, [bu.BASE_KV, bu.BUS_TYPE, bu.VMIN, bu.VMAX]] = voltage
    bus[:, [bu.BUS_AREA, bu.ZONE, bu.VM]] = 1

    load = np.asarray(nodes["load"])
    load_bus = attached_buses(edges, "load_link", len(load), bus_count)
    np.add.at(bus[:, bu.PD], load_bus, load[:, 0] * base)
    np.add.at(bus[:, bu.QD], load_bus, load[:, 1] * base)
    if nodes.get("shunt"):
        shunt = np.asarray(nodes["shunt"])
        shunt_bus = attached_buses(edges, "shunt_link", len(shunt), bus_count)
        np.add.at(bus[:, bu.BS], shunt_bus, shunt[:, 0] * base)
        np.add.at(bus[:, bu.GS], shunt_bus, shunt[:, 1] * base)

    gen = np.zeros((gen_count, ge.gen_cols))
    gen[:, ge.GEN_BUS] = attached_buses(edges, "generator_link", gen_count, bus_count)
    gen[:, [ge.MBASE, ge.VG]] = generation[:, [0, 7]]
    gen[:, [ge.PMIN, ge.PMAX, ge.QMIN, ge.QMAX]] = generation[:, [2, 3, 5, 6]] * base
    gen[:, ge.GEN_STATUS] = 1
    cost = np.zeros((gen_count, 7))
    cost[:, [0, 3]] = [2, 3]  # polynomial, three coefficients
    cost[:, 4:] = generation[:, 8:11] / [base**2, base, 1]

    branches = []
    for family in ("ac_line", "transformer"):
        edge = edges[family]
        features = np.asarray(edge["features"])
        branch = np.zeros((len(features), br.branch_cols))
        branch[:, br.F_BUS] = edge["senders"]
        branch[:, br.T_BUS] = edge["receivers"]
        branch[:, [br.ANGMIN, br.ANGMAX]] = np.rad2deg(features[:, :2])
        branch[:, br.BR_STATUS] = 1
        if family == "ac_line":
            branch[:, [br.BR_R, br.BR_X]] = features[:, 4:6]
            branch[:, br.RATE_A] = features[:, 6] * base
            b_from, b_to = features[:, 2:4].T
        else:
            branch[:, [br.BR_R, br.BR_X]] = features[:, 2:4]
            branch[:, br.RATE_A] = features[:, 4] * base
            branch[:, br.TAP] = features[:, 7]
            branch[:, br.SHIFT] = np.rad2deg(features[:, 8])
            b_from, b_to = features[:, 9:11].T
        # PYPOWER divides charging by two at each end. The graph stores
        # the two actual end values, including asymmetric charging.
        branch[:, br.BR_B] = 2 * b_from
        branch[:, br.BR_B_ASYM] = 2 * (b_to - b_from)
        branches.append(branch)

    return dict(version="2", baseMVA=base, bus=bus, gen=gen, branch=np.vstack(branches), gencost=cost)


def assess(case, point):
    """Compute physical limits from voltage phasors and generator injections."""
    magnitude, angle, pg, qg = (np.asarray(x, dtype=float) for x in point)
    bus, gen, branch = (case[key] for key in ("bus", "gen", "branch"))
    if (tuple(x.shape for x in (magnitude, angle, pg, qg))
            != ((len(bus),), (len(bus),), (len(gen),), (len(gen),))
            or any(not np.isfinite(x).all() for x in (magnitude, angle, pg, qg))):
        raise ValueError("Operating point has non-finite or misaligned values")
    base = case["baseMVA"]
    admittance, from_admittance, to_admittance = makeYbus(base, bus, branch)
    phasor = magnitude * np.exp(1j * angle)
    injections = -(bus[:, bu.PD] + 1j * bus[:, bu.QD]) / base
    np.add.at(injections, gen[:, ge.GEN_BUS].astype(int), pg + 1j * qg)
    mismatch = phasor * np.conj(admittance @ phasor) - injections
    from_bus = branch[:, br.F_BUS].astype(int)
    to_bus = branch[:, br.T_BUS].astype(int)
    from_mva = np.abs(phasor[from_bus] * np.conj(from_admittance @ phasor))
    to_mva = np.abs(phasor[to_bus] * np.conj(to_admittance @ phasor))
    angle_difference = angle[from_bus] - angle[to_bus]
    rating = branch[:, br.RATE_A] / base

    def outside(values, lower, upper):
        return (values < lower - TOLERANCE) | (values > upper + TOLERANCE)

    a, b, c = case["gencost"][:, 4:].T
    mw = pg * base
    violations = dict(
        power_balance_buses=int(np.count_nonzero(
            (np.abs(mismatch.real) > TOLERANCE) | (np.abs(mismatch.imag) > TOLERANCE))),
        voltage_buses=int(np.count_nonzero(outside(magnitude, bus[:, bu.VMIN], bus[:, bu.VMAX]))),
        generator_limits=int(np.count_nonzero(
            outside(pg, gen[:, ge.PMIN] / base, gen[:, ge.PMAX] / base)
            | outside(qg, gen[:, ge.QMIN] / base, gen[:, ge.QMAX] / base))),
        thermal_branches=int(np.count_nonzero((rating > 0) & (np.maximum(from_mva, to_mva) > rating + TOLERANCE))),
        angle_branches=int(np.count_nonzero(
            outside(angle_difference, np.deg2rad(branch[:, br.ANGMIN]), np.deg2rad(branch[:, br.ANGMAX])))),
    )
    return dict(feasible=not any(violations.values()), violations=violations,
                max_p_residual_mw=float(np.max(np.abs(mismatch.real)) * base),
                max_q_residual_mvar=float(np.max(np.abs(mismatch.imag)) * base),
                objective=float(np.sum(a * mw**2 + b * mw + c)))


def solve(case, seed=None):
    problem = deepcopy(case)
    if seed is not None:
        magnitude, angle, pg, qg = seed
        reference = int(np.flatnonzero(problem["bus"][:, bu.BUS_TYPE] == bu.REF)[0])
        problem["bus"][:, bu.VM] = magnitude
        problem["bus"][:, bu.VA] = np.rad2deg(angle - angle[reference])
        problem["gen"][:, ge.PG] = pg * case["baseMVA"]
        problem["gen"][:, ge.QG] = qg * case["baseMVA"]
    options = ppoption(VERBOSE=0, OUT_ALL=0, OPF_ALG=560, OPF_FLOW_LIM=0,
                       INIT="flat" if seed is None else "results",
                       OPF_VIOLATION=TOLERANCE, PDIPM_FEASTOL=TOLERANCE)
    start = perf_counter()
    # The apparent-power Hessian in pandapower 3.5.6 still uses the
    # removed SciPy sparse .H alias. Restore it for this solve only.
    with patch.object(csr_matrix, "H", property(csr_matrix.getH), create=True):
        result = opf(problem, options)
    elapsed = perf_counter() - start
    point = (result["bus"][:, bu.VM], np.deg2rad(result["bus"][:, bu.VA]),
             result["gen"][:, ge.PG] / case["baseMVA"], result["gen"][:, ge.QG] / case["baseMVA"])
    termination = result["raw"]["output"]
    return {**assess(case, point), "solver_success": bool(result["success"]),
            "solver_message": termination["message"], "iterations": int(termination["iterations"]),
            "solve_seconds": elapsed}


def run(sample, checkpoint):
    fixture = json.loads(verified_bytes(sample, SAMPLE_SHA256, text=True))
    case = make_case(fixture["grid"])
    bus, generator = (np.asarray(fixture["solution"]["nodes"][name]) for name in ("bus", "generator"))
    upstream = assess(case, (bus[:, 1], bus[:, 0], generator[:, 0], generator[:, 1]))
    if (not upstream["feasible"]
            or not np.isclose(upstream["objective"], fixture["metadata"]["objective"], rtol=1e-8)):
        raise ValueError(f"Independent conversion failed the upstream solution check: {upstream}")
    report = dict(case=SAMPLE, case_sha256=SAMPLE_SHA256, upstream_revision=UPSTREAM_REVISION,
                  buses=len(case["bus"]), generators=len(case["gen"]), branches=len(case["branch"]),
                  solver="pandapower PYPOWER PIPS", pandapower_version=version("pandapower"),
                  feasibility_tolerance_pu_or_rad=TOLERANCE, upstream_solution=upstream,
                  runtime=dict(python=platform.python_version(), platform=platform.platform(),
                               processor=platform.processor(), numpy=version("numpy"), scipy=version("scipy"),
                               thread_settings={name: os.environ.get(name) for name in
                                                ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")}))
    report["cold_ac_opf"] = solve(case)
    if checkpoint is not None:
        verified_bytes(checkpoint, CHECKPOINT_SHA256)
        from gridsfm import load_model, predict

        start = perf_counter()
        model = load_model(checkpoint, device="cpu")
        load_seconds = perf_counter() - start
        start = perf_counter()
        prediction = predict(model, sample)
        inference = perf_counter() - start
        point = tuple(prediction[name].numpy().astype(float) for name in ("V", "theta", "Pg", "Qg"))
        report["checkpoint"] = dict(sha256=CHECKPOINT_SHA256, gridsfm_version=version("gridsfm"),
                                    torch_version=version("torch"), model_load_seconds=load_seconds, device="cpu")
        report["raw_gridsfm"] = {**assess(case, point), "inference_seconds": inference,
                                 "model_feasibility_probability": prediction["feas"]}
        warm = solve(case, point)
        report["gridsfm_warm_ac_opf"] = {
            **warm,
            "inference_plus_solve_seconds": inference + warm["solve_seconds"],
            "model_load_inference_and_solve_seconds": load_seconds + inference + warm["solve_seconds"],
        }
    return report


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path, help="Pinned upstream case500_goc.pyg.json")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--checkpoint", type=Path, help="Pinned GridSFM Open 1.1 checkpoint")
    mode.add_argument("--reference-only", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run(args.sample, args.checkpoint)
    summary = json.dumps(report, allow_nan=False, indent=2)
    if args.output:
        args.output.write_text(summary + "\n", encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
