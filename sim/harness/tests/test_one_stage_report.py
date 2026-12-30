"""Tests for option-d delay checks, tap spacing and closed-loop grading."""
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
        self.assertFalse(grade(points, 1200)["issue_357_ok"])
        points[1200] = point(0.8e-9)
        self.assertTrue(grade(points, 1200)["issue_357_ok"])
        points[500] = point(1.05e-9)
        self.assertFalse(grade(points, 1200)["issue_357_ok"])

    def test_crossing_is_credited_only_with_adjacent_samples_on_both_sides(self):
        one_sided = {450: point(None), 500: point(0.991e-9), 1200: point(0.47e-9)}
        result = grade(one_sided, 1200)
        self.assertEqual(result["cross"], (500, 0.991e-9))  # still the tap-spacing bias
        self.assertFalse(result["issue_357_ok"])
        gap = {**one_sided, 400: point(1.2e-9)}  # 400 and 500 are not adjacent samples
        self.assertFalse(grade(gap, 1200)["issue_357_ok"])
        bracketed = {**one_sided, 450: point(1.2e-9)}
        self.assertEqual(grade(bracketed, 1200)["cross_bracket"], (450, 500))
        self.assertTrue(grade(bracketed, 1200)["issue_357_ok"])

    def test_slow_endpoint_is_separate_and_requires_an_in_margin_sample_above_1_25_ns(self):
        points = {50: point(1.5e-9), 450: point(None), 500: point(1.25e-9),
                  550: point(1.0e-9), 1200: point(0.8e-9)}
        result = grade(points, 1200)
        self.assertTrue(result["issue_357_ok"])
        self.assertFalse(result["slow_ok"])
        self.assertEqual(result["slowest_in_margin"], 1.25e-9)
        self.assertEqual(result["slowest_mv"], 500)
        self.assertEqual(result["lower_edge_bracket"], (450, 500))
        self.assertEqual(result["slow_verdict"], "UNRESOLVED")  # 451-499 mV never sampled
        points[500] = point(1.2501e-9)
        self.assertTrue(grade(points, 1200)["slow_ok"])
        self.assertEqual(grade(points, 1200)["slow_verdict"], "pass")

    def test_slow_endpoint_fails_only_without_an_unsampled_pulse_loss_window(self):
        resolved = {499: point(None), 500: point(1.2e-9), 1200: point(0.8e-9)}
        self.assertEqual(grade(resolved, 1200)["slow_verdict"], "FAIL")
        reaches_margin = {100: point(1.2e-9), 1100: point(0.8e-9)}
        self.assertEqual(grade(reaches_margin, 1200)["slow_verdict"], "FAIL")

    def test_no_in_margin_rise_gives_no_slow_endpoint_or_bracket(self):
        points = {500: point(None), 1200: point(0.8e-9)}
        result = grade(points, 1200)
        self.assertFalse(result["issue_357_ok"])
        self.assertFalse(result["slow_ok"])
        self.assertIsNone(result["slowest_in_margin"])
        self.assertIsNone(result["lower_edge_bracket"])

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
        above = {450: point(None), 500: point(1.0e-9, pfd=1.2e-9), 600: point(0.9e-9, pfd=1.0444e-9)}
        self.assertEqual(no_crossing_text(above, 1200, "rise_t8_pfd"),
                         "no in-margin crossing observed (minimum valid sample 1.0444 ns)")
        above[700] = point(0.8e-9, pfd=0.9e-9)
        self.assertEqual(no_crossing_text(above, 1200, "rise_t8_pfd"),
                         "no in-margin sample within 2 % of 1 ns")

    def test_a_still_moving_loop_is_inconclusive_not_failed(self):
        def result(*failed):
            return {"verdict": "FAIL", "gates": [{"id": f"S{i}", "passed": f"S{i}" not in failed}
                                                 for i in range(1, 10)]}

        self.assertEqual(closed_verdict(result("S5", "S7", "S9")), "INCONCLUSIVE")
        self.assertEqual(closed_verdict(result("S2", "S5", "S7", "S9")), "FAIL")  # reset re-asserted
        self.assertEqual(closed_verdict(result("S5", "S9")), "FAIL")  # settled away from one period


if __name__ == "__main__":
    unittest.main()
