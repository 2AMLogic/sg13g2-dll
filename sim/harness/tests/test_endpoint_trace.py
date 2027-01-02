"""Physical launch attribution and ideal-tap bracket interpretation at both endpoints."""

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from line_stream import lines_only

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
                unseen = [[]] * len(values)
                self.assertEqual(trace.band_visit(values, band, [50] * len(values), unseen), expected)

    def test_an_unobserved_launch_counts_only_what_was_seen_before_the_stop(self):
        band = {"entry": [0.872, 0.876], "release": [0.960, 0.964]}
        for values, room, expected in [
            ([0.75, None], 0.2, "outside"),
            ([0.99, None], 0.872, "outside"),
            ([0.75, None], 0.9, "outside"),
            ([0.75, None], 0.99, "indeterminate"),
            ([0.99, None], 2.0, "outside"),
            ([0.9, None], 0.2, "inside"),
            ([None], 0.2, "outside"),
        ]:
            with self.subTest(values=values, room=room):
                available = [50] * (len(values) - 1) + [room]
                unseen = [[]] * len(values)
                self.assertEqual(trace.band_visit(values, band, available, unseen), expected)

    def test_unattributed_rises_decide_whether_a_crossing_was_possible(self):
        band = {"entry": [0.872, 0.876], "release": [0.960, 0.964]}
        for neighbor, seen, expected in [
            (0.99, [0.81, 0.85], "indeterminate"),
            (0.81, [0.98, 0.99], "indeterminate"),
            (0.81, [0.82, 0.85], "outside"),
            (0.81, [0.90], "indeterminate"),
        ]:
            with self.subTest(neighbor=neighbor, seen=seen):
                visit = trace.band_visit([neighbor, None], band, [50, 0.9], [[], seen])
                self.assertEqual(visit, expected)

    def test_an_unresolved_launch_before_reset_is_judged_on_its_t8_rises(self):
        # Ten launches at 0.99 T, above the band, then one more before RST.
        band = {"entry": [0.920, 0.924], "release": [0.960, 0.964]}
        indices = range(100 * 80 + 1)
        last = 4 + 100 * 10
        for frequency in (0.8e9, 1.2e9):
            period = 1 / frequency
            step = period / 100
            t = [i * step for i in indices]

            def clock(offset, width=50):
                return [int(i >= offset and (i - offset) % 100 < width) for i in indices]

            def capture(t, clock, last_rises, reset_after):
                t8 = clock(4 + 99)
                t8[last + 50 :] = [0] * len(t8[last + 50 :])
                for after in last_rises:
                    t8[last + after : last + after + 2] = [1, 1]
                return {
                    "time": t,
                    "v(inn)": clock(4),
                    **{f"v(tn{n})": clock(4 + 80 * (n + 1) // 9) for n in range(8)},
                    "v(tn8)": t8,
                    "v(enn)": [1] * len(t),
                    "v(vc)": [0.6] * len(t),
                    "v(lockn)": [0] * len(t),
                    "v(xdut.xdut.rst)": [1.2 * (i >= last + reset_after) for i in indices],
                    "v(xdut.xdut.xsup.pt)": [0] * len(t),
                    "v(xdut.xdut.xsup.over)": [0] * len(t),
                }

            for rises, reset_after, expected in [
                ([81], 86, "straddled"),
                ([81, 85], 86, "indeterminate"),
                ([99], 95, "outside"),
            ]:
                with self.subTest(frequency=frequency, rises=rises):
                    w = capture(t, clock, rises, reset_after)
                    result = trace.trajectory(w, period, 1.2, band, t[-1], 0.02, step)
                    first = result["acquisition"][0]
                    self.assertTrue(first["ends_at_reset"])
                    self.assertEqual(first["launches"], 11)
                    self.assertEqual(first["band_visit"], expected)

    def test_a_lost_shard_keeps_the_completed_units(self):
        staged = SMOKE / "results/20261231T141258Z-endpoints-staged"
        request = json.loads((staged / "requests/f080c200.request.json").read_text())
        closure = [
            {"sha256": hashlib.sha256((staged / "decks" / name).read_bytes()).hexdigest()}
            for name in (Path(request["netlist"]).name, "dut/dll_top.spice")
        ]
        lost = [{"code": "lost_shard"}]
        corners = [
            {
                **unit,
                "process": unit["process"]["name"],
                "corner_id": unit["process"]["name"],
                "status": "error",
                "diagnostics": lost,
                "measurements": [{"name": m["name"]} for m in request["measurements"]],
                "artifacts": {"raw": __file__},
            }
            for unit in request["corners"]["units"]
        ]
        (done,) = (u for u in corners if u["process"] == "mos_tt")
        done.update(status="pass", diagnostics=[])
        worker = {
            "job_id": "fixture",
            "corner_ids": ["mos_tt"],
            "netlist_closure_verified_by": "worker",
            "runner_netlist_closure": closure[1:],
        }
        report = {
            "environment": {"netlist_closure": closure, "remote": {"fleet": [None, worker, None]}},
            "corners": corners,
        }
        supply = done["supply_v"]["Vdd"]
        wave = {"v(vc)": [0.4], "v(vrh)": [supply - 0.4]}
        with tempfile.TemporaryDirectory() as tmp:
            envelope = Path(tmp) / "mixed.json"
            envelope.write_text(json.dumps(report))
            with (
                patch.object(trace.rest_summary, "check_ref_train"),
                patch.object(trace.rest_summary, "check_waveform_start"),
                patch.object(trace.dllbench, "axis_problems", return_value=[]),
                patch.object(trace.rest_trace, "read_waveform", return_value=wave),
                patch.object(trace, "trajectory", return_value={}),
            ):
                units = trace.reduce_request(staged, "f080c200", envelope)["units"]
        by_process = {u["process"]: u for u in units}
        self.assertTrue(by_process["mos_tt"]["graded"])
        self.assertEqual(by_process["mos_tt"]["job_id"], "fixture")
        for process in ("mos_ss", "mos_ff"):
            self.assertFalse(by_process[process]["graded"])
            self.assertEqual(by_process[process]["diagnostics"], lost)

    def collected(self, tmp):
        """A completed report of every f080c200 unit, each with a small capture of its own."""
        staged = SMOKE / "results/20261231T141258Z-endpoints-staged"
        request = json.loads((staged / "requests/f080c200.request.json").read_text())
        closure = [
            {"sha256": hashlib.sha256((staged / "decks" / name).read_bytes()).hexdigest()}
            for name in (Path(request["netlist"]).name, "dut/dll_top.spice")
        ]
        corners, captures = [], {}
        for unit in request["corners"]["units"]:
            process = unit["process"]["name"]
            raw = tmp / process / "waveform.raw"
            raw.parent.mkdir()
            # CRLF line ends and trailing blank space are part of the digest.
            captures[process] = (
                b"No. Points: 1\r\nVariables:\r\n\t0\tv(vc)\tvoltage\r\n\t1\tv(vrh)\tvoltage\r\n"
                b"Values:\r\n 0\t0.4\r\n\t%.2f\r\n\r\n \t\r\n  " % (unit["supply_v"]["Vdd"] - 0.4)
            )
            raw.write_bytes(captures[process])
            corners.append(
                {
                    **unit,
                    "process": process,
                    "corner_id": process,
                    "status": "pass",
                    "job_id": "fixture",
                    "measurements": [{"name": m["name"]} for m in request["measurements"]],
                    "artifacts": {"raw": str(raw)},
                }
            )
        worker = {
            "job_id": "fixture",
            "corner_ids": [corner["corner_id"] for corner in corners],
            "netlist_closure_verified_by": "worker",
            "runner_netlist_closure": closure[1:],
        }
        environment = {"netlist_closure": closure, "remote": {"fleet": [worker]}}
        return staged, {"environment": environment, "corners": corners}, captures

    def reduce_collected(self, staged, tmp, report):
        envelope = tmp / "report.json"
        envelope.write_text(json.dumps(report))
        with (
            patch.object(trace.rest_summary, "check_ref_train"),
            patch.object(trace.rest_summary, "check_waveform_start"),
            patch.object(trace.dllbench, "axis_problems", return_value=[]),
            patch.object(trace, "trajectory", return_value={}),
        ):
            units = trace.reduce_request(staged, "f080c200", envelope)["units"]
        return {unit["process"]: unit for unit in units}

    def test_a_capture_is_read_once_line_by_line_and_a_failed_read_ungrades_only_its_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            staged, report, captures = self.collected(tmp)
            paths = {unit["process"]: Path(unit["artifacts"]["raw"]) for unit in report["corners"]}
            # One capture ends after its first value. Another is complete, but
            # its read fails among the samples.
            cut = captures["mos_ff"]
            paths["mos_ff"].write_bytes(cut[: cut.index(b"0.4\r\n") + 5])
            with (
                lines_only(paths["mos_tt"]) as opened,
                lines_only(paths["mos_ss"], fail_after=5),
            ):
                units = self.reduce_collected(staged, tmp, report)
        self.assertEqual(opened, ["rb"])
        self.assertTrue(units["mos_tt"]["graded"])
        digest = hashlib.sha256(captures["mos_tt"]).hexdigest()
        self.assertEqual(units["mos_tt"]["waveform_sha256"], digest)
        for process, reason in (
            ("mos_ss", "Input/output error"),
            ("mos_ff", "incomplete waveform vectors"),
        ):
            self.assertFalse(units[process]["graded"])
            self.assertIn(reason, units[process]["reason"])
            self.assertNotIn("waveform_sha256", units[process])

    def test_a_worker_or_measurement_mismatch_ungrades_the_unit_with_its_capture_unopened(self):
        def another_dut(report):
            worker = report["environment"]["remote"]["fleet"][0]
            worker["runner_netlist_closure"] = [{"sha256": "bb"}]

        def another_measurement_set(report):
            report["corners"][0]["measurements"].pop()

        for change, reason, graded in (
            (another_dut, "no worker evidence", 0),
            (another_measurement_set, "measurements differ", 2),
        ):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                staged, report, _ = self.collected(tmp)
                change(report)
                first = report["corners"][0]
                with lines_only(Path(first["artifacts"]["raw"])) as opened:
                    units = self.reduce_collected(staged, tmp, report)
                self.assertEqual(opened, [])
                self.assertFalse(units[first["process"]]["graded"])
                self.assertIn(reason, units[first["process"]]["reason"])
                self.assertEqual(sum(unit["graded"] for unit in units.values()), graded)

    def test_a_launch_in_flight_at_an_early_reset_keeps_the_interval_outside(self):
        # Every delay is 0.75 T. RST rises 0.2 T after the eleventh launch.
        period = 1 / 0.8e9
        step = period / 80
        indices = range(80 * 90 + 1)
        t = [i * step for i in indices]

        def clock(offset):
            return [int(i >= offset and (i - offset) % 80 < 40) for i in indices]

        def last_t8(samples):
            # Move only the last launch's T8 rise, which follows the reset.
            old, new = 4 + 80 * 10 + 60, 4 + 80 * 10 + samples
            v = clock(4 + 60)
            v[old : old + 40] = [0] * 40
            v[new : new + 40] = [1] * 40
            return v

        reset_at = 4 + 80 * 10 + 16
        w = {
            "time": t,
            "v(inn)": clock(4),
            **{f"v(tn{n})": clock(4 + 60 * (n + 1) // 9) for n in range(9)},
            "v(enn)": [1] * len(t),
            "v(vc)": [0.6] * len(t),
            "v(lockn)": [0] * len(t),
            "v(xdut.xdut.rst)": [1.2 * (i >= reset_at) for i in indices],
            "v(xdut.xdut.xsup.pt)": [0] * len(t),
            "v(xdut.xdut.xsup.over)": [0] * len(t),
        }
        band = {"entry": [0.920, 0.924], "release": [0.960, 0.964]}
        for samples in (60, 76):  # 0.75 T and 0.95 T
            with self.subTest(last_delay_samples=samples):
                w["v(tn8)"] = last_t8(samples)
                result = trace.trajectory(w, period, 1.2, band, t[-1], 0.02, step)
                (acquisition,) = result["acquisition"]
                self.assertTrue(acquisition["ends_at_reset"])
                self.assertEqual(acquisition["launches"], 11)
                self.assertEqual(acquisition["completed_traces"], 10)
                self.assertEqual(acquisition["band_visit"], "outside")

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
        arrivals = {r: r + 1 for r in ref[:-1]}

        def holds(vc=(0.0, 0.0), t8=None):
            # By default a T8 rise sits at each launch's due time.
            t8 = [r + 1 for r in ref[:-1]] if t8 is None else t8
            return trace.final_predicate(ref, arrivals, t8, t, vc, 1, 0.02)["holds"]

        self.assertTrue(holds())
        arrivals.pop(67)
        # The rise in launch 67's window is unassigned: it could be its arrival.
        self.assertIsNone(holds())
        # No physical T8 rise in the mature launch's window is a miss.
        self.assertFalse(holds(t8=[]))
        self.assertFalse(holds(t8=[r + 1 for r in ref if r != 67]))
        arrivals[68] = 68.96
        self.assertFalse(holds())
        arrivals[67], arrivals[68] = 68, 69
        self.assertFalse(holds(vc=(0.0, 0.01)))
        arrivals[69] = 69.8
        self.assertFalse(holds())

    def test_a_t8_rise_traced_to_another_launch_cannot_cover_a_miss(self):
        ref = list(range(70))
        arrivals = {r: r + 1 for r in ref if r != 5}
        # Launch 4 precedes the graded window and owns the rise at 6, which is
        # the only one in launch 5's tolerance window.
        arrivals[4] = 6
        t8 = sorted(arrivals.values())
        result = trace.final_predicate(ref, arrivals, t8, [0, 69.9], [0, 0], 1, 0.02)
        self.assertEqual((result["missing_due"], result["absent_t8_due"]), (1, 1))
        self.assertFalse(result["holds"])

    def test_control_voltage_is_graded_over_the_same_cycles_as_the_delays(self):
        ref = list(range(70))
        arrivals = {r: r + 1 for r in ref}
        # Launches 5..68 are graded: their cycles span 5..69.
        for start, expected in [(5.1, False), (68.4, False), (3.1, True), (69.2, False)]:
            with self.subTest(excursion_at=start):
                t = [0, start, start + 0.1, start + 0.4, start + 0.5, 69.9]
                result = trace.final_predicate(ref, arrivals, [], t, [0, 0, 0.01, 0.01, 0, 0], 1, 0.02)
                self.assertEqual(result["holds"], expected)
                self.assertEqual(
                    (result["vctrl_window_start_ns"], result["vctrl_window_end_ns"]), (5e9, 69e9)
                )

    def test_a_late_step_in_control_voltage_loses_lock_before_the_stop(self):
        for frequency in (0.8e9, 1.2e9):
            period = 1 / frequency
            stop = 2e-6
            ref = [i * period for i in range(int(stop / period) + 1) if i * period < stop]
            arrivals = {r: r + period for r in ref if r + period <= stop}
            t = [0, stop - 0.4e-9, stop - 0.39e-9, stop]
            for step_v, expected in [(0.0, True), (0.01, False)]:
                with self.subTest(frequency=frequency, step_v=step_v):
                    vc = [0.6, 0.6, 0.6 + step_v, 0.6 + step_v]
                    result = trace.final_predicate(
                        ref, arrivals, list(arrivals.values()), t, vc, period, 0.02
                    )
                    self.assertEqual(result["holds"], expected)
                    self.assertAlmostEqual(result["vctrl_last_window_pp_v"], step_v)

    def test_a_substituted_dut_is_refused_even_when_the_report_names_it(self):
        staged = SMOKE / "results/20261231T141258Z-endpoints-staged"
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "staged"
            shutil.copytree(staged, copy)
            dut = copy / "decks/dut/dll_top.spice"
            dut.write_text(dut.read_text() + "* another circuit\n")
            closure = [
                {"sha256": hashlib.sha256((copy / "decks" / name).read_bytes()).hexdigest()}
                for name in ("tb_f120.spice", "dut/dll_top.spice")
            ]
            envelope = Path(tmp) / "report.json"
            envelope.write_text(json.dumps({"environment": {"netlist_closure": closure}, "corners": []}))
            with self.assertRaisesRegex(ValueError, "staged DUT differs"):
                trace.reduce_request(copy, "f120", envelope)
            # The original inputs refuse that report as well.
            with self.assertRaisesRegex(ValueError, "netlist closure"):
                trace.reduce_request(staged, "f120", envelope)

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
