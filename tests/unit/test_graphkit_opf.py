import numpy as np
import pytest

from scripts.graphkit_opf import allocate_reactive_power, decoded_point, ge, graph_tables
from scripts.gridsfm_opf import make_case


def case_fixture():
    return make_case({
        "context": [[[100]]],
        "nodes": {
            "bus": [[110, 3, 0.9, 1.1], [110, 1, 0.9, 1.1]],
            "generator": [
                [100, 0.4, 0, 2, 0.3, -1, 1, 1, 250, 100, 0],
                [100, 0.4, 0, 2, 0.3, 0, 4, 1, 0, 120, 0],
            ],
            "load": [[0.5, 0.1]],
            "shunt": [[0.2, 0]],
        },
        "edges": {
            "generator_link": {"senders": [0, 1], "receivers": [0, 0]},
            "load_link": {"senders": [0], "receivers": [1]},
            "shunt_link": {"senders": [0], "receivers": [1]},
            "ac_line": {"senders": [0], "receivers": [1],
                        "features": [[-0.5, 0.5, 0, 0, 0.01, 0.1, 2, 2, 2]]},
            "transformer": {"senders": [1], "receivers": [0],
                            "features": [[-0.5, 0.5, 0.01, 0.1, 2, 2, 2, 1, 0, 0, 0]]},
        },
    })


def test_graphkit_inputs_preserve_constraints_and_blank_solution_fields():
    bus, gen, branch = graph_tables(case_fixture())
    assert bus.Pd.tolist() == [0, 50]
    assert bus.BS.tolist() == [0, 0.2]
    assert bus.min_q_mvar.tolist() == [-100, 0]
    assert bus.max_q_mvar.tolist() == [500, 0]
    assert gen.cp2_eur_per_mw2.tolist() == [0.025, 0]
    assert branch.rate_a.tolist() == [200, 200]
    assert not bus[["Vm", "Va", "Qg"]].to_numpy().any()
    assert not gen.p_mw.to_numpy().any()
    assert not branch[["pf", "qf", "pt", "qt"]].to_numpy().any()


def test_reactive_allocation_preserves_even_an_overlimit_bus_total():
    case = case_fixture()
    assert allocate_reactive_power(case, np.array([2, 0])) == pytest.approx([0, 2])
    assert allocate_reactive_power(case, np.array([6, 0])) == pytest.approx([4 / 3, 14 / 3])
    case["gen"][:, ge.QMAX] = case["gen"][:, ge.QMIN]
    assert allocate_reactive_power(case, np.array([1, 0])) == pytest.approx([0, 1])
    with pytest.raises(ValueError, match="without generators"):
        allocate_reactive_power(case, np.array([2, 0.1]))

def test_decoding_converts_the_training_base_to_the_case_base():
    bus = np.array([[1, 0, 0, 1], [1, 0, 0, 0]])
    _, _, pg, qg = decoded_point(case_fixture(), bus, np.array([0.3, 0.4]), model_base=200)
    assert pg == pytest.approx([0.6, 0.8])
    assert qg == pytest.approx([0, 2])
