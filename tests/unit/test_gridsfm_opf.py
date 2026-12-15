"""Protect the units and feasibility checks used for the GridSFM comparison."""
import numpy as np
import pytest

from scripts.gridsfm_opf import assess, make_case


def test_reconstruct_shunt_demand_and_cost_on_the_declared_base():
    grid = {
        "context": [[[50]]],
        "nodes": {
            "bus": [[110, 3, 0.9, 1.1], [110, 1, 0.9, 1.1]],
            "generator": [[50, 0, 0, 2, 0, -1, 1, 1, 25, 100, 6]],
            "load": [[0.4, 0.2]],
            "shunt": [[0.1, 0.05]],
        },
        "edges": {
            "generator_link": {"senders": [0], "receivers": [0]},
            "load_link": {"senders": [0], "receivers": [0]},
            "shunt_link": {"senders": [0], "receivers": [0]},
            "ac_line": {"senders": [0], "receivers": [1],
                        "features": [[-0.5, 0.5, 0, 0, 0.01, 0.1, 2, 2, 2]]},
            "transformer": {"senders": [1], "receivers": [0],
                            "features": [[-0.5, 0.5, 0.01, 0.1, 2, 2, 2, 1, 0, 0, 0]]},
        },
    }
    case = make_case(grid)
    # Equal bus phasors give zero branch flow. Generation exactly covers
    # the load and local shunt at one per unit.
    result = assess(case, ([1, 1], [0, 0], [0.45], [0.1]))
    assert result["feasible"]
    assert result["objective"] == pytest.approx(25 * 0.45**2 + 100 * 0.45 + 6)

    result = assess(case, ([1, 1], [0, 0], [0.40], [0.2]))
    assert not result["feasible"]
    assert result["violations"]["power_balance_buses"] == 1
    assert result["max_p_residual_mw"] == pytest.approx(2.5)
    assert result["max_q_residual_mvar"] == pytest.approx(5.0)

    with pytest.raises(ValueError, match="non-finite"):
        assess(case, ([np.nan, 1], [0, 0], [0.4], [0.2]))
