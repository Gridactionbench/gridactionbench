"""Exercise both real controllers and the event boundary in the optional environment."""

from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from lightsim2grid import LightSimBackend

from . import pilot, protocol
from .check_pilot import read_trace


class SimulatorTest(unittest.TestCase):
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
