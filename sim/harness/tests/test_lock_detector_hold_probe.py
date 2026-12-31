"""The lock-detector in-span step probe (issue #539): stimulus and pass rule. Nothing simulates."""

import importlib.util
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.join(HERE, "..", "..", "lock-detector-smoke")
sys.path.insert(0, BENCH)

_SPEC = importlib.util.spec_from_file_location(
    "lock_detector_hold_probe", os.path.join(BENCH, "hold_probe.py")
)
probe = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(probe)
rp = probe.rp


def corner(lock, tapn_delay=1e-9, end=1.2):
    t_ref = [rp.edge(k) for k in range(probe.EDGE_COUNT)]

    def series(name, times, edges):
        return {"name": name, "crossings": {"times": times, "edges": edges}}

    return {
        "supply_v": {"Vdd": 1.2},
        "measurements": [
            series("t_ref", t_ref, ["rise"] * len(t_ref)),
            series("t_tapn", [t + tapn_delay for t in t_ref], ["rise"] * len(t_ref)),
            series("t_lock", [t for t, _ in lock], [e for _, e in lock]),
            {"name": "lock_at_end", "value": end},
        ],
    }


class HoldProbe(unittest.TestCase):
    def test_every_case_stays_inside_the_span_limit_and_returns(self):
        for case, (bias, _) in probe.CASES.items():
            points = probe.pwl(case)
            self.assertAlmostEqual(rp.pwl_span(points, 0, probe.TSTOP), probe.STEP)
            self.assertEqual(points[-1][1], bias)

    def test_both_polarities_are_applied_in_both_phases(self):
        self.assertEqual(
            sorted(probe.CASES),
            sorted(f"{d}_{b}" for d in ("up", "dn") for b in ("0850", "0895", "1000")),
        )

    def test_on_time_lock_that_holds_passes(self):
        unit = probe.evaluate_unit("up_0850", corner([(70e-9, "rise")]))
        self.assertTrue(unit["pass"])
        self.assertAlmostEqual(unit["rise_deadline_s"], rp.edge(192))

    def test_power_up_clear_is_not_a_release(self):
        unit = probe.evaluate_unit(
            "up_0895", corner([(0.9e-9, "fall"), (70e-9, "rise")])
        )
        self.assertTrue(unit["pass"])
        self.assertEqual(unit["lock_falls_before_rise_s"], [0.9e-9])

    def test_failures(self):
        for bad in (
            corner([]),
            corner([(30e-9, "fall"), (70e-9, "rise")]),
            corner([(200e-9, "rise")]),
            corner([(70e-9, "rise"), (260e-9, "fall"), (330e-9, "rise")]),
            corner([(70e-9, "rise")], tapn_delay=1.1e-9),
            corner([(70e-9, "rise")], end=0.0),
        ):
            self.assertFalse(probe.evaluate_unit("dn_1000", bad)["pass"])


if __name__ == "__main__":
    unittest.main()
