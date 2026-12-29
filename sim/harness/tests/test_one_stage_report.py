"""delay-closure option-d grader: verified crossings, margins, steps and the K4 secant."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "delay-closure"))
from report_one_stage import closed_verdict, crossing, grade, k4, no_crossing_text, steps


def point(t8, t0=0.2e-9, pfd=None):
    return {"rise_t8": t8, "rise_t0": t0, "rise_t8_pfd": pfd}


class OneStageReport(unittest.TestCase):
    def test_crossing_needs_a_near_sample_inside_the_margins(self):
        points = {50: point(1.0e-9), 500: point(1.05e-9), 600: point(0.95e-9)}
        self.assertIsNone(crossing(points, 1200, "rise_t8"))
        points[550] = point(1.01e-9)
        self.assertEqual(crossing(points, 1200, "rise_t8"), (550, 1.01e-9))

    def test_grade_needs_both_the_fast_end_and_the_crossing(self):
        points = {500: point(1.0e-9), 1200: point(0.9e-9)}
        self.assertFalse(grade(points, 1200)["pass"])
        points[1200] = point(0.8e-9)
        self.assertTrue(grade(points, 1200)["pass"])

    def test_steps_refuse_a_missing_tap(self):
        m = {f"rise_t{k}": k * 1e-10 for k in range(9)}
        self.assertEqual(len(steps(m, "rise")), 8)
        m["rise_t3"] = None
        self.assertIsNone(steps(m, "rise"))

    def test_k4_secant_uses_t0_to_t8_on_the_named_grid(self):
        points = {495: point(1.25e-9), 500: point(1.21e-9), 501: point(5e-9), 505: point(1.17e-9)}
        lo, hi, kdl, value = k4(points, 1320, 5)
        self.assertEqual((lo, hi), (500, 505))  # mean T0->T8 delay 0.99 ns; 501 mV is off-grid
        self.assertAlmostEqual(kdl, 8e-9)
        self.assertAlmostEqual(value, 8e-9 * 18.55e-6 / 1e-12)

    def test_missing_crossing_is_told_apart_from_an_unresolved_grid(self):
        above = {500: point(1.0e-9, pfd=1.2e-9), 600: point(0.9e-9, pfd=1.0389e-9)}
        self.assertIn("minimum 1.0389 ns", no_crossing_text(above, 1200, "rise_t8_pfd"))
        above[700] = point(0.8e-9, pfd=0.9e-9)
        self.assertNotIn("no crossing", no_crossing_text(above, 1200, "rise_t8_pfd"))

    def test_a_still_moving_loop_is_inconclusive_not_failed(self):
        def result(*failed):
            return {"verdict": "FAIL", "gates": [{"id": f"S{i}", "passed": f"S{i}" not in failed}
                                                 for i in range(1, 10)]}

        self.assertEqual(closed_verdict(result("S5", "S7", "S9")), "INCONCLUSIVE")
        self.assertEqual(closed_verdict(result("S2", "S5", "S7", "S9")), "FAIL")  # reset re-asserted
        self.assertEqual(closed_verdict(result("S5", "S9")), "FAIL")  # settled away from one period


if __name__ == "__main__":
    unittest.main()
