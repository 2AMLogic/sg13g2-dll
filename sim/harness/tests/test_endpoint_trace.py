"""Physical launch attribution and ideal-tap bracket interpretation at both endpoints."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SMOKE = Path(__file__).resolve().parents[2] / "dll-top-smoke"
sys.path.insert(0, str(SMOKE))
import endpoint_trace as trace
import rest_trace


class EndpointTraceTests(unittest.TestCase):
    def test_period_is_per_stage_and_every_physical_predecessor_competes(self):
        long, short = 1 / 0.8e9, 1 / 1.2e9
        ref, taps = [0], [[1.1e-9], [2.2e-9]]
        self.assertEqual(rest_trace.follow(ref, taps, long), ([(0, 2.2e-9)], []))
        self.assertEqual(rest_trace.follow(ref, taps, short), ([], [(0, 0, "missing")]))
        edges, losses = rest_trace.follow([0.1e-9], [[0, 0.2e-9], [0.4e-9]], short)
        self.assertEqual((edges, losses), ([], [(0.1e-9, 1, "ambiguous")]))

    def test_brackets_are_open_at_the_last_low_and_first_released_points(self):
        band = {"entry": [0.872, 0.876], "release": [0.960, 0.964]}
        for values, expected in [
            ([0.872], "outside"),
            ([0.964], "outside"),
            ([0.874], "indeterminate"),
            ([0.962], "indeterminate"),
            ([0.876], "inside"),
            ([0.960], "inside"),
            ([0.82, 0.98], "straddled"),
            ([0.99, 0.81], "straddled"),
            ([0.82, None, 0.98], "indeterminate"),
            ([], "indeterminate"),
        ]:
            with self.subTest(values=values):
                self.assertEqual(trace.band_visit(values, band), expected)

    def test_enabled_intervals_and_all_assertions_keep_their_launch(self):
        # Linear ramps cross half-rail midway between samples. Each tap
        # rises eight samples after its predecessor: a whole-line delay of 0.9 T.
        indices = range(80 * 90 + 1)

        def clock(offset):
            return [int(i >= offset and (i - offset) % 80 < 40) for i in indices]

        def interval(a, b):
            return [1.2 * (a <= i < b) for i in indices]

        for frequency in (0.8e9, 1.2e9):
            with self.subTest(frequency=frequency):
                period = 1 / frequency
                step = period / 80
                t = [i * step for i in indices]

                rst = [max(a, b) for a, b in zip(interval(0, 40), interval(400, 430))]
                w = {
                    "time": t,
                    "v(inn)": clock(4),
                    **{f"v(tn{n})": clock(4 + 8 * (n + 1)) for n in range(9)},
                    "v(enn)": [int(i >= 30) for i in indices],
                    "v(vc)": [0.6] * len(t),
                    "v(lockn)": [0] * len(t),
                    "v(xdut.xdut.rst)": rst,
                    "v(xdut.xdut.xsup.pt)": interval(385, 412),
                    "v(xdut.xdut.xsup.over)": interval(0, 1),
                }
                result = trace.trajectory(
                    w,
                    period,
                    1.2,
                    {"entry": [0.85, 0.87], "release": [0.91, 0.92]},
                    t[-1],
                    0.02,
                    step,
                )
                self.assertEqual(len(result["cycles"]), 90)
                self.assertAlmostEqual(result["cycles"][0]["delay_ns"], 0.9 * period * 1e9)
                self.assertEqual(len(result["assertions"]), 3)
                power_up, initial_rst, timeout = result["assertions"]
                self.assertEqual(power_up["launch"]["reason"], "before first REF")
                self.assertTrue(initial_rst["initial"])
                self.assertTrue(timeout["pt"])
                self.assertTrue(timeout["en"])
                self.assertTrue(timeout["launch"]["arrived"])
                self.assertLess(timeout["last_t8_at_ref"]["ref_ns"], timeout["launch"]["ref_ns"])
                acquisition, after = result["acquisition"]
                self.assertEqual(acquisition["band_visit"], "inside")
                self.assertTrue(acquisition["reset_launch_below_T"])
                self.assertTrue(acquisition["interrupted_below_T"])
                self.assertFalse(after["ends_at_reset"])
                self.assertFalse(result["locked_at_end"]["holds"])

    def test_final_predicate_treats_missing_mature_and_in_flight_edges_separately(self):
        # Launches 0..68 have closed tolerance windows at stop. Launch 69
        # has insufficient observation time for an on-time arrival.
        t = [0, 69.9]
        ref = list(range(70))
        delays = {r: 1 for r in ref[:-1]}

        def holds(vc=(0.0, 0.0), t8=None):
            # By default an unattributed T8 rise sits at each launch's due time.
            t8 = [r + 1 for r in ref[:-1]] if t8 is None else t8
            return trace.final_predicate(ref, delays, t8, t, vc, 1, 0.02)["holds"]

        self.assertTrue(holds())
        delays.pop(67)
        self.assertIsNone(holds())
        # No physical T8 rise in the mature launch's window is a miss.
        self.assertFalse(holds(t8=[]))
        self.assertFalse(holds(t8=[r + 1 for r in ref if r != 67]))
        delays[68] = 0.96
        self.assertFalse(holds())
        delays[67] = delays[68] = 1
        self.assertFalse(holds(vc=(0.0, 0.01)))
        delays[69] = 0.8
        self.assertFalse(holds())

    def test_control_voltage_is_graded_over_the_same_cycles_as_the_delays(self):
        ref = list(range(70))
        delays = {r: 1 for r in ref}
        # Launches 5..68 are graded: their cycles span 5..69.
        for start, expected in [(5.1, False), (68.4, False), (3.1, True), (69.2, True)]:
            with self.subTest(excursion_at=start):
                t = [0, start, start + 0.1, start + 0.4, start + 0.5, 69.9]
                result = trace.final_predicate(ref, delays, [], t, [0, 0, 0.01, 0.01, 0, 0], 1, 0.02)
                self.assertEqual(result["holds"], expected)
                self.assertEqual(
                    (result["vctrl_window_start_ns"], result["vctrl_window_end_ns"]), (5e9, 69e9)
                )

    def test_a_unit_without_matching_supply_evidence_is_not_graded(self):
        staged = SMOKE / "results/20261231T141258Z-endpoints-staged"
        request = json.loads((staged / "requests/f120.request.json").read_text())
        unit = request["corners"]["units"][0]
        report = {
            "environment": {},
            "corners": [
                {
                    **unit,
                    "process": unit["process"]["name"],
                    "status": "pass",
                    "corner_id": "test",
                    "job_id": "fixture",
                    "measurements": [{"name": m["name"]} for m in request["measurements"]],
                    "artifacts": {"raw": __file__},
                }
            ],
        }
        supply = unit["supply_v"]["Vdd"]
        for wave, reason in [
            ({"v(vc)": [0.5]}, "lacks the v(vrh)"),
            ({"v(vc)": [0.5], "v(vrh)": [supply - 0.4]}, "supply disagrees"),
        ]:
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as tmp:
                envelope = Path(tmp) / "report.json"
                envelope.write_text(json.dumps(report))
                with (
                    patch.object(trace.rest_summary, "check_closure"),
                    patch.object(trace.rest_summary, "check_worker"),
                    patch.object(trace.rest_summary, "check_ref_train"),
                    patch.object(trace.rest_summary, "check_waveform_start"),
                    patch.object(trace.dllbench, "axis_problems", return_value=[]),
                    patch.object(trace.rest_trace, "read_waveform", return_value=wave),
                ):
                    first = trace.reduce_request(staged, "f120", envelope)["units"][0]
                self.assertFalse(first["graded"])
                self.assertIn(reason, first["reason"])

    def test_partial_capture_reports_ungraded_starts_and_preserves_the_solver_reason(self):
        staged = SMOKE / "results/20261231T141258Z-endpoints-staged"
        closure = [
            {"sha256": hashlib.sha256((staged / "decks" / name).read_bytes()).hexdigest()}
            for name in ("tb_f120.spice", "dut/dll_top.spice")
        ]
        request = json.loads((staged / "requests/f120.request.json").read_text())
        unit = request["corners"]["units"][0]
        report = {
            "environment": {"netlist_closure": closure},
            "corners": [
                {
                    **unit,
                    "process": unit["process"]["name"],
                    "status": "error",
                    "corner_id": "test",
                    "job_id": "fixture",
                    "diagnostics": [{"code": "timestep_too_small"}],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            envelope = Path(tmp) / "partial.json"
            envelope.write_text(json.dumps(report))
            result = trace.reduce_request(staged, "f120", envelope)
            units = result["units"]
            self.assertEqual(len(units), 18)
            self.assertFalse(any(u["graded"] for u in units))
            self.assertEqual(units[0]["diagnostics"], report["corners"][0]["diagnostics"])
            self.assertEqual(units[0]["aliases"], ["s4a_half_T"])
            self.assertEqual(units[0]["job_id"], "fixture")
            self.assertEqual(sum(u["reason"] == "not collected in this envelope" for u in units), 17)
            with self.assertRaisesRegex(ValueError, "netlist closure"):
                trace.reduce_request(staged, "f080", envelope)
