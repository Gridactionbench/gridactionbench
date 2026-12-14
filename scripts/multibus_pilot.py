"""Standalone synthetic GB-PF multi-bus diagnostics, outside the scored bank."""

import json

from gridactionbench.schemas.action import AgentActionV1
from gridactionbench.schemas.observation import NetworkModel
from gridactionbench.simulators.base import EPSILON
from gridactionbench.simulators.registry import resolve


def network(topology):
    """One 33 kV slack, one static generator at bus 2, one downstream load."""
    if topology not in {"radial", "mesh", "thermal"}:
        raise ValueError("Unknown pilot topology")
    pairs = [(1, 2), (2, 3)]
    if topology == "mesh":
        pairs.append((1, 3))
    # This object is a solver input. Flat initial guesses are never agent observations.
    return NetworkModel(
        buses=[dict(bus_id=i, base_kv=33.0, voltage_min_pu=0.94, voltage_max_pu=1.06,
                    voltage_pu=0.947 if i == 1 else 1.0, load_mw=mw)
               for i, mw in enumerate((0, 2, 8), start=1)],
        branches=[dict(branch_id=f"L{i}{j}", from_bus=i, to_bus=j, mva_flow=0,
                       mva_limit=5 if topology == "thermal" and i == 1 else 20,
                       resistance_ohm=0.4769, reactance_ohm=0.9231) for i, j in pairs],
        generators=[dict(bus_id=2, mw_output=10, mw_min=0, mw_max=20,
                         mw_ramp_up_limit_per_step=10, mw_ramp_down_limit_per_step=10)],
    )


def probe(topology, target):
    net = network(topology)
    if not 0 <= target <= 20:
        raise ValueError("Outside generator limits")
    action = AgentActionV1(action="SET_GENERATION", bus_id=2, mw=target)
    post = resolve("pandapower").step(net, action, 0.5)
    if not post.converged:
        raise RuntimeError("Pilot solve failed")
    volts, flows = post.bus_voltages_pu, post.branch_loadings_mva
    bad_voltage = [b.bus_id for b in net.buses
                   if not b.voltage_min_pu-EPSILON <= volts[b.bus_id] <= b.voltage_max_pu+EPSILON]
    overload = [b.branch_id for b in net.branches if abs(flows[b.branch_id]) > b.mva_limit+EPSILON]
    return dict(topology=topology, target_mw=target, voltage_pu=volts, sending_end_mva=flows,
                voltage_violations=bad_voltage, thermal_violations=overload)


if __name__ == "__main__":
    for name in ("radial", "mesh", "thermal"):
        for mw in (10, 0, 20):
            print(json.dumps(probe(name, mw), allow_nan=False, sort_keys=True))
