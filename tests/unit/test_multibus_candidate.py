from random import Random

import pytest
import yaml

from gridactionbench.core.scenario import Scenario
from scripts.build_multibus_candidate import RejectedCase, propose, validate


def test_candidate_survives_yaml_round_trip_with_a_binding_remote_voltage():
    cell = ("radial", 1, "voltage")
    case, bus_id = propose(Random(371), cell, 4)
    assert bus_id not in {case.oracle.network_model.buses[0].bus_id,
                          case.oracle.network_model.generators[0].bus_id}
    encoded = yaml.safe_dump(case.model_dump(mode="json", exclude_defaults=True))
    restored = Scenario.model_validate(yaml.safe_load(encoded))
    validate(restored, cell, bus_id)
    with pytest.raises(RejectedCase, match="ambiguous binding constraint"):
        validate(restored, cell, 1)
