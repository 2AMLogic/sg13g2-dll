import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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

    def test_timeout_reset_is_measured_on_rst_not_on_the_request(self):
        requests = [{"at_ns": 23.6, "width_ps": 189.6, "peak_v": 1.143}]
        rst = [{"at_ns": at} for at in (0.0, 23.69, 23.9, 40.0)]
        self.assertEqual(rest_summary.timeout_rst_pulses(requests, rst), [{"at_ns": 23.69}])
        self.assertEqual(rest_summary.timeout_rst_pulses(requests, rst[:1]), [])

    def test_release_reports_its_immediate_pair_or_why_not(self):
        rows = [
            {"refm_ns": 902.165, "pair": "unique", "fb_ns": 801.3,
             "fb_launch_ns": 800.05, "periods_back": 102},
        ]
        releases = [{"first_refm_ns": at} for at in (902.165, None, 5.0)]
        first, none, outside = rest_summary.immediate_pairs(releases, rows)
        self.assertEqual(first["immediate_pair"]["periods_back"], 102)
        self.assertEqual(none["immediate_pair"], {"pair": "no REFM"})
        self.assertEqual(outside["immediate_pair"], {"pair": "REFM outside the cycle table"})

    def test_report_of_another_dut_is_rejected_before_anything_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            manifest = {"staged_dut_sha256": "aa", "requests": []}
            (tmp / "manifest.json").write_text(json.dumps(manifest))
            report = {"environment": {"netlist_closure": [{"sha256": "bb"}]}}
            (tmp / "retry.json").write_text(json.dumps(report))
            args = [str(tmp), str(tmp / "out"), f"f100={tmp / 'retry.json'}"]
            with self.assertRaisesRegex(ValueError, "lacks the staged DUT"):
                rest_summary.main(args)
            self.assertFalse((tmp / "out").exists())

    def test_power_up_mask_is_reported_only_when_rst_starts_low(self):
        def observe(initial_v, refm_ns):
            rows = [{"ref_ns": 0.05, "refm_ns": refm_ns, "pair": "x"}]
            events = {"events": {"xdut.xdut.rst": {"initial_v": initial_v}}}
            return rest_summary.power_up(rows, events)

        self.assertEqual(observe(0.0, 0.16)["raw_rises_skipped"], 0)
        self.assertIsNone(observe(0.0, None)["raw_rises_skipped"])
        self.assertIsNone(observe(1.08, 0.16))

    def stage(self, tmp):
        """Two staged starts with one good ss report for both."""
        (tmp / "waveform.raw").write_bytes(b"raw")
        (tmp / "requests").mkdir()
        states = [{"name": n, "ic": {"vic": i}} for i, n in enumerate(("a", "b"))]
        manifest = {"staged_dut_sha256": "aa", "requests": [{"tag": "f100", "states": states}]}
        (tmp / "manifest.json").write_text(json.dumps(manifest))
        corner = {"temperature_c": 125, "supply_v": {"Vdd": 1.08, "vic": 0}}
        staged = {"corners": {"units": [
            {**corner, "process": {"name": "mos_ss"}},
            {**corner, "process": {"name": "mos_ss"}, "supply_v": {"Vdd": 1.08, "vic": 1}},
        ]}}
        (tmp / "requests/f100.request.json").write_text(json.dumps(staged))
        unit = {
            **corner,
            "process": "mos_ss",
            "status": "fail",
            "corner_id": "c",
            "job_id": "j",
            "measurements": [],
            "artifacts": {"raw": str(tmp / "waveform.raw")},
        }
        job = {
            "job_id": "j",
            "corner_ids": ["c"],
            "netlist_closure_verified_by": "worker",
            "runner_netlist_closure": [{"sha256": "aa"}],
        }
        environment = {"netlist_closure": [{"sha256": "aa"}], "remote": {"fleet": [job]}}
        return {"environment": environment, "corners": [unit]}

    def reduce(self, tmp, *reports):
        args = [str(tmp), str(tmp / "out")]
        for i, report in enumerate(reports):
            (tmp / f"{i}.json").write_text(json.dumps(report))
            args.append(f"f100={tmp / f'{i}.json'}")
        with (
            mock.patch.object(rest_summary.rest_trace, "load", return_value={}),
            mock.patch.object(rest_summary.rest_trace, "analyse", return_value=([], {})),
        ):
            rest_summary.main(args)
        return json.loads((tmp / "out" / "summary.json").read_text())

    def test_unit_without_a_complete_cycle_does_not_abort_the_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            summary = self.reduce(tmp, self.stage(tmp))
            self.assertFalse(summary["a"]["graded"])
            self.assertIn("no complete REF cycle", summary["a"]["reduction_error"])
            self.assertEqual(summary["b"]["status"], "not collected")

    def test_report_of_another_corner_does_not_replace_the_staged_unit(self):
        for change in (
            {"process": "mos_ff"},
            {"temperature_c": -40},
            {"supply_v": {"Vdd": 1.32, "vic": 0}},
        ):
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                good = self.stage(tmp)
                other = json.loads(json.dumps(good))
                other["corners"][0].update(change, status="pass")
                self.assertEqual(self.reduce(tmp, good, other)["a"]["status"], "fail", change)

    def test_worker_that_did_not_run_the_staged_dut_is_rejected(self):
        for change in (
            {"runner_netlist_closure": [{"sha256": "bb"}]},
            {"netlist_closure_verified_by": "client"},
            {"job_id": "other"},
        ):
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                report = self.stage(tmp)
                report["environment"]["remote"]["fleet"][0].update(change)
                with self.assertRaisesRegex(ValueError, "no worker evidence"):
                    self.reduce(tmp, report)
                self.assertFalse((tmp / "out").exists())

if __name__ == "__main__":
    unittest.main()
