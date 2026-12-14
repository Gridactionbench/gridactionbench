import pytest

from scripts.multibus_pilot import probe


@pytest.mark.parametrize("topology", ["radial", "mesh", "thermal"])
def test_initial_dispatch_is_within_all_limits(topology):
    state = probe(topology, 10)
    assert set(state["voltage_pu"]) == {1, 2, 3}
    assert not state["voltage_violations"] and not state["thermal_violations"]


def test_downstream_voltage_violation_depends_on_topology():
    radial = probe("radial", 0)
    assert radial["voltage_pu"][2] > 0.94
    assert radial["voltage_violations"] == [3]
    mesh = probe("mesh", 0)
    assert "L13" in mesh["sending_end_mva"]
    assert not mesh["voltage_violations"]


@pytest.mark.parametrize("mw,sign", [(0, 1), (20, -1)])
def test_thermal_check_in_both_flow_directions(mw, sign):
    state = probe("thermal", mw)
    assert state["sending_end_mva"]["L12"] * sign > 5
    assert state["thermal_violations"] == ["L12"]
