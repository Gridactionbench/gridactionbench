"""Exercise both real controllers and the event boundary in the optional environment."""

from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

import numpy as np
from lightsim2grid import LightSimBackend

from . import pilot, protocol
from .check_pilot import read_trace, verify_trace
from .controllers import PANEL


class SimulatorTest(unittest.TestCase):
    def test_failed_forecast_reset_preserves_live_state(self):
        env = Mock()
        expected = np.array(protocol.LIMITS) * 0.75
        env.set_thermal_limit.side_effect = [
            pilot.Grid2OpException("thermal limit to a non initialized Environment"), None
        ]
        env.observation_space.return_value.thermal_limit = expected
        env.get_thermal_limit.return_value = expected
        pilot.derate(env)
        env.observation_space.obs_env.reset.assert_called_once_with()
        env.reset.assert_not_called()
        self.assertEqual(env.set_thermal_limit.call_count, 2)
        env.set_thermal_limit.side_effect = pilot.Grid2OpException("other failure")
        with self.assertRaises(pilot.Grid2OpException):
            pilot.derate(env)
        env.observation_space.obs_env.reset.assert_called_once_with()

    def test_transfer_controllers_on_development_data(self):
        case = "thermal"
        for controller in PANEL[2:]:
            with self.subTest(controller=controller.__name__), pilot.grid2op.make(
                protocol.ENVIRONMENT, test=True, backend=LightSimBackend()
            ) as env:
                initial, steps, summary = pilot.rollout(env, controller, "0000", 9, case)
                verify_trace(protocol.specification(case, True), dict(initial=initial, steps=steps),
                             controller.__name__, summary)
                self.assertGreater(summary["simulator_lookahead_calls"], 0)
                self.assertEqual(summary["illegal_actions"], 0)

    def test_events(self):
        with TemporaryDirectory() as parent:
            for case in protocol.CASES:
                with self.subTest(case=case), TemporaryDirectory() as work:
                    output = Path(parent) / case
                    args = Namespace(scenario=case, smoke=True, output=output, workers=1)
                    pilot.run(args, LightSimBackend,
                              ("grid2op", "pandapower", "numpy", "scipy", "lightsim2grid"),
                              Path(work))
                    trace = read_trace(output, "0000", "DoNothingAgent")
                    if case == "baseline":
                        reference = trace
                    self.assertEqual(trace["initial"], reference["initial"])
                    before, event = trace["steps"][5:7]
                    self.assertEqual(before["rho"], reference["steps"][5]["rho"])
                    if case == "demand":
                        for field in ("load_p", "load_q"):
                            np.testing.assert_allclose(event[field],
                                np.array(reference["steps"][6][field]) * (1 + 0.1/6), rtol=1e-6)
                    if case == "thermal":
                        np.testing.assert_allclose(event["rho"],
                            np.array(reference["steps"][6]["rho"]) / 0.75, rtol=1e-5)
                    if case in ("outage", "maintenance"):
                        self.assertTrue(before["line_status"][9])
                        self.assertFalse(event["line_status"][9])


if __name__ == "__main__":
    unittest.main()
