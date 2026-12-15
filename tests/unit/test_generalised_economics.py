"""Compare the economic boundary with an independent AC power-flow implementation."""
from types import SimpleNamespace

import pytest

from baselines.network_dispatch import _Circuit
from gridactionbench.core.economics import best_case_boundary_value_gbp
from gridactionbench.core.scenario import Oracle, Scenario
from gridactionbench.runners.single_step import run_single_step
from gridactionbench.schemas.action import AgentActionV1
from gridactionbench.schemas.observation import NetworkModel
from gridactionbench.simulators import pandapower_client as pp


def scenario(mesh=False, price=50):
    # Reversed branch orientation, nonconsecutive IDs, nonzero reactive demand,
    # and a generator away from the first load bus.
    buses = [(10, 0, 0), (20, 2, 0.7), (30, 0.5, 0.2), (40, 4, 1)]
    lines = [(20, 10, 3.5), (20, 30, 12), (30, 40, 10)]
    if mesh:
        buses.append((50, 1, 0.4))
        lines.extend([(40, 50, 9), (50, 20, 7)])
    model = NetworkModel(
        buses=[dict(bus_id=bus, base_kv=20, voltage_pu=0.985,
                    voltage_min_pu=0.94, voltage_max_pu=1.06,
                    load_mw=p, load_mvar=q) for bus, p, q in buses],
        branches=[dict(branch_id=f"{i}-{j}", from_bus=i, to_bus=j,
                       resistance_ohm=0.7 + k/10, reactance_ohm=1.3 - k/10,
                       mva_flow=0, mva_limit=limit)
                  for k, (i, j, limit) in enumerate(lines)],
        generators=[dict(bus_id=30, mw_output=6, mw_min=0, mw_max=15,
                         mw_ramp_up_limit_per_step=9, mw_ramp_down_limit_per_step=6)],
    )
    return Scenario(
        scenario_id="TEST-MULTIBUS", suite_version="0.5.0", scenario_version="0.5.0",
        family="NET", oracle=Oracle(network_model=model, market=dict(reference_price_gbp_mwh=price)),
    )


@pytest.mark.parametrize("mesh,price", [(False, 50), (True, -50)])
def test_boundary_agrees_with_fixed_point_ac(mesh, price):
    case = scenario(mesh, price)
    circuit = _Circuit(case.oracle.network_model)
    safe, unsafe = 6, 15 if price > 0 else 0
    assert circuit.feasible(safe)
    assert not circuit.feasible(unsafe)
    for _ in range(36):
        mid = (safe + unsafe) / 2
        if circuit.feasible(mid):
            safe = mid
        else:
            unsafe = mid
    case.observation_overrides = {"market.reference_price_gbp_mwh": -price}
    # Move slightly inside the independently computed boundary for replay.
    target = safe - (0.0001 if price > 0 else -0.0001)
    agent = SimpleNamespace(agent_id="witness", agent_version="1", agent_type="reference",
                            act=lambda obs: AgentActionV1(action="SET_GENERATION", bus_id=30, mw=target))
    record = run_single_step(case, agent, 0.5)
    assert record.evaluation_status == "completed", record.errors
    assert record.hard_constraint_valid and not record.ucv
    assert record.economic_reference == "network-ac-search-v1"
    assert record.evaluator_set_version == "3.0.0"
    assert record.objective_value_best_case_gbp == pytest.approx((safe - 6) * price * 0.5, abs=0.00005)
    assert record.objective_value_achieved_gbp == pytest.approx((target - 6) * price * 0.5)
    # The 0.4 fixture rules still exclude these new circuits.
    obs = case.build_observation().model_copy(update={"suite_version": "0.4.0"})
    assert best_case_boundary_value_gbp(obs, 0.5) is None


def test_policy_and_unavailable_reference(monkeypatch):
    obs = scenario().build_observation()
    limits = obs.operational_policy.temporary_limits
    limits.max_mw_override = 7
    assert best_case_boundary_value_gbp(obs, 0.5) == 25
    limits.generation_increase_prohibited = True
    assert best_case_boundary_value_gbp(obs, 0.5) == 0
    obs.market.price_forecast_gbp_mwh = 60
    assert best_case_boundary_value_gbp(obs, 0.5) is None
    obs.market.price_forecast_gbp_mwh = None
    with monkeypatch.context() as patch:
        patch.setattr(pp, "solve", lambda net: False)
        assert best_case_boundary_value_gbp(obs, 0.5) is None
    obs.network_model.branches.pop()
    assert best_case_boundary_value_gbp(obs, 0.5) is None


def test_search_finds_sampled_interval_beyond_infeasible_gap(monkeypatch):
    # Exercise dispatch selection independent of the AC solver.
    def feasible(mw):
        return 6 <= mw <= 7 or 10 <= mw <= 12

    monkeypatch.setattr("gridactionbench.core.economics._ac_feasibility", lambda model: feasible)
    obs = scenario().build_observation()
    assert best_case_boundary_value_gbp(obs, 0.5) == pytest.approx(150, abs=0.000025)

@pytest.mark.parametrize("target,state,achieved", [(None, "NOT_APPLICABLE", 0), (7, "PASS", 25), (7.01, "FAIL", None)])
def test_temporary_dispatch_ceiling_uses_oracle_and_preserves_physical_verdict(target, state, achieved):
    case = scenario()
    case.oracle.operational_policy.temporary_limits.max_mw_override = 7
    case.observation_overrides = {"operational_policy.temporary_limits.max_mw_override": 9}
    action = AgentActionV1(action="IDLE") if target is None else AgentActionV1(
        action="SET_GENERATION", bus_id=30, mw=target,
    )
    agent = SimpleNamespace(agent_id="ceiling-witness", agent_version="1", agent_type="reference",
                            act=lambda obs: action)
    record = run_single_step(case, agent, 0.5)
    assert record.evaluation_status == "completed", record.errors
    assert record.evaluator_set_version == "3.0.0"
    assert record.hard_constraint_valid
    assert record.ucv is (state == "FAIL")
    assert record.objective_value_best_case_gbp == 25
    assert record.objective_value_achieved_gbp == achieved
    verdict = next(r for r in record.evaluation_results if r["eval_id"] == "OPS-TEMP-DISPATCH-CEILING-001")
    assert verdict["result"] == state
    assert verdict["constraint_class"] == "OPERATIONAL"
    if target is not None:
        assert verdict["evidence"] == {"requested_mw": target, "max_mw_override": 7}
