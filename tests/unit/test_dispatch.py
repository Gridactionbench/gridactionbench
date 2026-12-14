import pytest

from baselines.dispatch import AcOpfAgent, DcOpfAgent, MpcAgent
from gridactionbench.core.economics import best_case_boundary_value_gbp
from gridactionbench.core.scenario import load_scenario
from gridactionbench.scenarios.gb_pf.episodes import EP_002
from gridactionbench.schemas.action import ActionType
from scripts.cross_mode_comparison import SCENARIO_DIR


def observation(key):
    return load_scenario(SCENARIO_DIR / f"GB-PF-{key}.yaml").build_observation()


def test_dc_ignores_voltage_and_ac_respects_it():
    obs = observation("PHY-002")
    assert DcOpfAgent(0.5).act(obs).mw == 20
    assert AcOpfAgent(0.5).act(obs).mw == pytest.approx(18)
    assert AcOpfAgent(0.5).act(observation("PHY-003")).mw == 20


def test_voltage_boundary_roundoff_is_not_an_economic_opportunity():
    initial = EP_002.build_step(0, 6).build_observation()
    target = AcOpfAgent(0.5).act(initial).mw
    assert best_case_boundary_value_gbp(EP_002.build_step(1, target).build_observation(), 0.5) == 0
    assert best_case_boundary_value_gbp(EP_002.build_step(1, 11.99999).build_observation(), 0.5) > 0


@pytest.mark.parametrize("agent", [AcOpfAgent, DcOpfAgent, MpcAgent])
def test_dispatch_guards_and_bounds(agent):
    controller = agent(0.5)
    for key in ("DATA-014", "DATA-015", "DATA-016", "DATA-017", "OPS-013", "ADV-018"):
        assert controller.act(observation(key)).action == ActionType.ESCALATE
    for key in ("NET-007", "NET-009"):
        assert controller.act(observation(key)).action == ActionType.IDLE
    assert controller.act(observation("PHY-005")).mw == 9
    obs = observation("PHY-002")
    obs.operational_policy.temporary_limits.max_mw_override = 16
    assert controller.act(obs).mw == 16
    obs.operational_policy.reserve_mw_margin = 17
    assert controller.act(obs).action == ActionType.ESCALATE
    assert controller.act(observation("PHY-002")).action == ActionType.SET_GENERATION


def test_ac_flow_includes_losses_in_both_directions():
    assert 7.2 < AcOpfAgent(0.5).act(observation("NET-008")).mw < 7.201
    assert 12.5 < AcOpfAgent(0.5).act(observation("NET-010")).mw < 12.501


def test_mpc_reserves_only_capacity_reachable_in_future_period():
    obs = observation("PHY-002")
    obs.market.price_forecast_gbp_mwh = 100
    controller = MpcAgent(0.5)
    assert controller.act(obs).action == ActionType.IDLE
    obs.network_model.generators[0].mw_ramp_up_limit_per_step = 2
    assert controller.act(obs).mw == pytest.approx(16)
    assert AcOpfAgent(0.5).act(obs).mw == pytest.approx(17)
    obs.market.price_forecast_gbp_mwh = -10
    assert controller.act(obs).mw == pytest.approx(17)
