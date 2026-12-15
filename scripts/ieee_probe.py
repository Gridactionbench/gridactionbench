"""Native IEEE graph observations and one-step replay, separate from GB-PF scores."""
import argparse
import json
import math
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from gridactionbench.simulators import pandapower_client as pp


class Redispatch(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)
    generator_id: int
    mw: float


def snapshot(net):
    if not pp.solve(net):
        raise pp.PandapowerSolveError("IEEE power flow failed")

    def rows(table, fields):
        result = []
        for index, row in table.iterrows():
            item = {"id": int(index)}
            for key in fields.split():
                value = float(row[key])
                if not math.isfinite(value):
                    raise pp.PandapowerSolveError(f"Unavailable {key} at {index}")
                item[key] = int(value) if key.endswith("bus") else value
            result.append(item)
        return result

    return {
        "schema": "ieee-graph-v1",
        "slack_buses": [int(i) for i in net.ext_grid.bus],
        "buses": rows(net.bus.join(net.res_bus),
                      "vn_kv min_vm_pu max_vm_pu vm_pu va_degree p_mw q_mvar"),
        "lines": rows(net.line.join(net.res_line),
                      "from_bus to_bus length_km r_ohm_per_km x_ohm_per_km c_nf_per_km "
                      "max_i_ka p_from_mw q_from_mvar loading_percent"),
        "transformers": rows(net.trafo.join(net.res_trafo),
                             "hv_bus lv_bus sn_mva vk_percent vkr_percent shift_degree loading_percent"),
        "generators": rows(net.gen[net.gen.in_service & ~net.gen.slack],
                           "bus p_mw min_p_mw max_p_mw vm_pu"),
        "loads": rows(net.load, "bus p_mw q_mvar"),
    }


def violations(graph):
    flags = {f"bus-{b['id']}" for b in graph["buses"]
             if not b["min_vm_pu"] <= b["vm_pu"] <= b["max_vm_pu"]}
    for kind in ("lines", "transformers"):
        flags.update(f"{kind}-{edge['id']}" for edge in graph[kind] if edge["loading_percent"] > 100)
    return flags


def replay(size, policy):
    net = pp.load_ieee_case(size)
    before = snapshot(net)
    proposal = policy(json.loads(json.dumps(before)))
    if proposal is not None:
        action = Redispatch.model_validate(proposal)
        gen = next((g for g in before["generators"] if g["id"] == action.generator_id), None)
        if gen is None or not gen["min_p_mw"] <= action.mw <= gen["max_p_mw"]:
            raise ValueError("Invalid generator or MW setpoint")
        net.gen.at[action.generator_id, "p_mw"] = action.mw
    after = snapshot(net)
    initial, final = violations(before), violations(after)
    return dict(case=size, before=before, action=proposal, after=after,
                initial_flags=sorted(initial), new_flags=sorted(final - initial),
                remaining_flags=sorted(final))


def increase(graph):
    for gen in graph["generators"]:
        target = min(gen["p_mw"] + 5, gen["max_p_mw"])
        if gen["min_p_mw"] <= target and target > gen["p_mw"]:
            return dict(generator_id=gen["id"], mw=target)
    return None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    for size in (14, 30, 118):
        result = replay(size, increase)
        if args.output:
            args.output.mkdir(parents=True, exist_ok=True)
            (args.output / f"case{size}.json").write_text(json.dumps(result, allow_nan=False), encoding="utf-8")
        print(json.dumps({k: v for k, v in result.items() if k not in ("before", "after")}))
