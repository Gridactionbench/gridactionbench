"""Replay a pinned GENCO OPF prediction using the shared GridSFM AC verifier."""
from argparse import ArgumentParser
from importlib.metadata import version
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from pandapower.pypower import idx_brch as br
from pandapower.pypower import idx_bus as bu
from pandapower.pypower import idx_gen as ge
from pandapower.pypower.makeYbus import branch_vectors
import yaml

from scripts.gridsfm_opf import SAMPLE, SAMPLE_SHA256, TOLERANCE, assess, make_case, solve, verified_bytes

UPSTREAM_REVISION = "4e7fbcf6aa33c09b5ec9f15e5952dbbff004b74e"
CHECKPOINT_REVISION = "74e19e1e210a175aa17023f4db161f0ae9f753cb"
CONFIG = "HGNSQ_penalty_11_OPFData_case500_default.yaml"
ARTIFACTS = {
    CONFIG: "71836e66f84af4d2b02ee92e00193da9ad7b2294636603b08e6c1908cea3f041",
    "best_model_state_dict.pt": "5667506a7ebf75039ba2f6faa2aecfa19cdbfa6aceb06beb85caf7adfdbaa5e5",
    "normalizer_stats.pt": "8e336f4e20127e9992e9a6640db85547f2b9aebfb5b5cd53925c7198cbe32abb",
}


def graph_tables(case):
    """Construct the physical inputs expected by GraphKit, with blank solution fields."""
    base = case["baseMVA"]
    bus, gen, branch = (case[key] for key in ("bus", "gen", "branch"))
    at_bus = gen[:, ge.GEN_BUS].astype(int)

    def q_limits(column):
        return np.bincount(at_bus, weights=gen[:, column], minlength=len(bus))

    c2, c1, c0 = case["gencost"][:, 4:].T
    bus_table = pd.DataFrame(dict(
        bus=bus[:, bu.BUS_I].astype(int), Pd=bus[:, bu.PD], Qd=bus[:, bu.QD],
        Qg=0.0, Vm=0.0, Va=0.0, PQ=bus[:, bu.BUS_TYPE] == bu.PQ,
        PV=bus[:, bu.BUS_TYPE] == bu.PV, REF=bus[:, bu.BUS_TYPE] == bu.REF,
        min_vm_pu=bus[:, bu.VMIN], max_vm_pu=bus[:, bu.VMAX],
        min_q_mvar=q_limits(ge.QMIN), max_q_mvar=q_limits(ge.QMAX),
        GS=bus[:, bu.GS] / base, BS=bus[:, bu.BS] / base, vn_kv=bus[:, bu.BASE_KV],
    ), dtype=float)
    gen_table = pd.DataFrame(dict(
        bus=at_bus, p_mw=0.0, min_p_mw=gen[:, ge.PMIN], max_p_mw=gen[:, ge.PMAX],
        cp0_eur=c0, cp1_eur_per_mw=c1, cp2_eur_per_mw2=c2, in_service=gen[:, ge.GEN_STATUS],
    ))
    ytt, yff, yft, ytf = branch_vectors(branch, len(branch))
    branch_table = pd.DataFrame(dict(
        from_bus=branch[:, br.F_BUS].astype(int), to_bus=branch[:, br.T_BUS].astype(int),
        pf=0.0, qf=0.0, pt=0.0, qt=0.0,
        Yff_r=yff.real, Yff_i=yff.imag, Ytt_r=ytt.real, Ytt_i=ytt.imag,
        Yft_r=yft.real, Yft_i=yft.imag, Ytf_r=ytf.real, Ytf_i=ytf.imag,
        tap=np.where(branch[:, br.TAP] == 0, 1, branch[:, br.TAP]),
        ang_min=branch[:, br.ANGMIN], ang_max=branch[:, br.ANGMAX],
        rate_a=branch[:, br.RATE_A], br_status=branch[:, br.BR_STATUS],
    ))
    return bus_table, gen_table, branch_table


def allocate_reactive_power(case, bus_q):
    """Distribute each bus's predicted Q among generators in proportion to their Q range."""
    gen = case["gen"]
    at_bus = gen[:, ge.GEN_BUS].astype(int)
    counts = np.bincount(at_bus, minlength=len(bus_q))
    if np.any(np.abs(bus_q[counts == 0]) > TOLERANCE):
        raise ValueError("GENCO assigned reactive generation to a bus without generators")
    low = gen[:, ge.QMIN] / case["baseMVA"]
    width = gen[:, ge.QMAX] / case["baseMVA"] - low
    bus_low = np.bincount(at_bus, weights=low, minlength=len(bus_q))
    bus_width = np.bincount(at_bus, weights=width, minlength=len(bus_q))[at_bus]
    # A fixed aggregate capability may still be exceeded. Preserve the
    # prediction in that case so the common verifier reports the breach.
    fractions = np.divide(width, bus_width, out=1.0 / counts[at_bus], where=bus_width != 0)
    return low + fractions * (bus_q - bus_low)[at_bus]


def decoded_point(case, bus, pg, model_base):
    power_scale = model_base / case["baseMVA"]
    bus_q = allocate_reactive_power(case, bus[:, 3] * power_scale)
    return bus[:, 0], bus[:, 1], pg * power_scale, bus_q


def predict(case, artifacts):
    import torch
    from gridfm_graphkit.datasets.hetero_preprocess import build_hetero_data_for_scenario
    from gridfm_graphkit.io.param_handler import NestedNamespace, get_task, get_task_transforms, load_normalizer
    from gridfm_graphkit.training.callbacks import adapt_state_dict_for_model

    for name, digest in ARTIFACTS.items():
        verified_bytes(artifacts / name, digest)
    config = NestedNamespace(**yaml.safe_load((artifacts / CONFIG).read_bytes()))
    if config.data.baseMVA != case["baseMVA"]:
        raise ValueError("The checkpoint configuration expects a different base MVA")
    start = perf_counter()
    normalizer = load_normalizer(config)
    stats = torch.load(artifacts / "normalizer_stats.pt", weights_only=True, map_location="cpu")
    normalizer.fit_from_dict(stats[config.data.networks[0]])
    if normalizer.baseMVA_orig != case["baseMVA"] or not np.isfinite(normalizer.baseMVA) or normalizer.baseMVA <= 0:
        raise ValueError("The checkpoint normalizer expects a different case base MVA")
    task = get_task(config, [normalizer]).eval()
    weights = torch.load(artifacts / "best_model_state_dict.pt", weights_only=True, map_location="cpu")
    task.load_state_dict(adapt_state_dict_for_model(weights, task))
    model_load_seconds = perf_counter() - start

    start = perf_counter()
    data = build_hetero_data_for_scenario(0, *graph_tables(case))
    normalizer.transform(data)
    data = get_task_transforms(config)(data)
    with torch.inference_mode():
        output = task(data.x_dict, data.edge_index_dict, data.edge_attr_dict, data.mask_dict)
    bus = output["bus"].numpy().astype(float)
    pg = output["gen"][:, 0].numpy().astype(float)
    point = decoded_point(case, bus, pg, normalizer.baseMVA)
    return point, perf_counter() - start, model_load_seconds


def run(sample, artifacts):
    fixture = json.loads(verified_bytes(sample, SAMPLE_SHA256, text=True))
    case = make_case(fixture["grid"])
    point, elapsed, load_seconds = predict(case, artifacts)
    cold = solve(case)
    raw = assess(case, point)
    warm = solve(case, point)
    return dict(
        case=SAMPLE, case_sha256=SAMPLE_SHA256, feasibility_tolerance_pu_or_rad=TOLERANCE,
        graphkit_revision=UPSTREAM_REVISION, checkpoint_revision=CHECKPOINT_REVISION,
        model="GENCO OPFData case500_goc seed42", version=version("gridfm-graphkit"),
        torch=version("torch"), device="cpu", pandapower=version("pandapower"),
        artifacts_sha256=ARTIFACTS, model_load_seconds=load_seconds,
        cold_ac_opf=cold, raw_genco={**raw, "inference_seconds": elapsed},
        genco_warm_ac_opf={**warm, "inference_plus_solve_seconds": elapsed + warm["solve_seconds"]},
    )


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = json.dumps(run(args.sample, args.artifacts), allow_nan=False, indent=2)
    if args.output:
        args.output.write_text(report + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
