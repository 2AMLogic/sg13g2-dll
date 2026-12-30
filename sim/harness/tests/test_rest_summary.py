import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "dll-top-smoke"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rest_summary


def measurements(**values):
    return [{"name": n, "value": v, "status": "pass"} for n, v in values.items()]


class RestSummaryTests(unittest.TestCase):
    def test_pulse_width_and_peak_are_interpolated_at_half_supply(self):
        t = [0, 1e-12, 2e-12, 3e-12]
        (pulse,) = rest_summary.pulses(t, [0.0, 1.08, 1.08, 0.0])
        self.assertAlmostEqual(pulse["at_ns"], 0.5e-3)
        self.assertAlmostEqual(pulse["width_ps"], 2.0)
        self.assertEqual(pulse["peak_v"], 1.08)

    def test_unfinished_pulse_has_no_width(self):
        (pulse,) = rest_summary.pulses([0, 1e-12], [0.0, 1.0])
        self.assertIsNone(pulse["width_ps"])

    def test_locked_needs_delay_and_ripple(self):
        good = dict(perr=0.01, vcpp=0.001, rail_hi=0.3, rail_lo=0.7)
        self.assertTrue(rest_summary.grade(measurements(**good))["locked"])
        for change in ({"perr": 0.3}, {"perr": None}, {"vcpp": 0.006}):
            row = rest_summary.grade(measurements(**{**good, **change}))
            self.assertFalse(row["locked"], change)
        self.assertTrue(rest_summary.grade(measurements(**{**good, "rail_lo": 0.01}))["on_rail"])

    def test_window_charge_is_a_total_and_needs_four_cycles(self):
        rows = [
            {name: 1.0 for name in rest_summary.FIELDS}
            | {"ref_ns": 200.05 + i, "pair": "unique"}
            for i in range(4)
        ]
        picked = rest_summary.window(rows, 200.05, 0)
        self.assertEqual(picked["filter_fC"], 4.0)
        self.assertEqual(picked["delay_ns"], 1.0)
        self.assertIsNone(rest_summary.window(rows, 200.05, 1))


if __name__ == "__main__":
    unittest.main()
