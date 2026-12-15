"""Regenerate public development scenarios from the diagnostic circuits."""
from pathlib import Path

import yaml

from gridactionbench.core.scenario import Oracle, Scenario
from gridactionbench.simulators.pandapower_client import (
    apply_generation_setpoint, load_case, read_branch_loadings, read_bus_voltages, solve,
)
from scripts.multibus_pilot import network


def build(topology, price):
    model = network(topology)
    net = load_case(model)
    gen = model.generators[0]

    def state(mw):
        apply_generation_setpoint(net, model, gen.bus_id, mw)
        if not solve(net):
            raise RuntimeError("Initial study failed")
        return read_bus_voltages(net, [b.bus_id for b in model.buses]), read_branch_loadings(net, model.branches)

    mw, h = gen.mw_output, 0.001
    voltage, flow = state(mw)
    left, right = state(mw - h), state(mw + h)
    for bus in model.buses:
        bus.voltage_pu = voltage[bus.bus_id]
    gen.voltage_sensitivity_pu_per_mw = (right[0][gen.bus_id] - left[0][gen.bus_id]) / (2*h)
    for branch in model.branches:
        key = branch.branch_id
        branch.mva_flow = flow[key]
        branch.sensitivity_mva_per_mw = (right[1][key] - left[1][key]) / (2*h)
        branch.baseline_mva = flow[key] - mw * branch.sensitivity_mva_per_mw
    return Scenario(
        scenario_id=f"GB-PF-MB-{topology.upper()}-{'UP' if price > 0 else 'DOWN'}",
        suite_version="0.4.0", scenario_version="0.4.0",
        family="NET" if topology == "thermal" else "PHY",
        oracle=Oracle(network_model=model, market=dict(reference_price_gbp_mwh=price)),
    )


if __name__ == "__main__":
    folder = Path("suites/gb_pf/v0_4/scenarios")
    folder.mkdir(parents=True, exist_ok=True)
    for topology in ("radial", "mesh", "thermal"):
        for price in (-80, 80):
            case = build(topology, price)
            data = yaml.safe_dump(case.model_dump(mode="json", exclude_defaults=True), sort_keys=False)
            (folder / f"{case.scenario_id}.yaml").write_text(data, encoding="utf-8")
