"""The recovery sweep must retain the launch identity across two REF periods."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BENCH = Path(__file__).resolve().parents[2] / "dll-top-smoke"
sys.path.insert(0, str(BENCH))
import recovery_range


class RecoveryRangeTest(unittest.TestCase):
    def test_lost_tap_rise_cannot_be_reported_as_coverage(self):
        # One 20 ns plateau at 0.5 V on a 1 V test rail. Every tap interval
        # is below one period, but the end-to-end delay is 2.20 periods.
        time = [tick * 1e-11 for tick in range(2001)]

        def train(offset_ticks, omit=None):
            return [
                float(
                    any(
                        k != omit and 0 <= i - (55 + 100 * k + offset_ticks) < 50 for k in range(20)
                    )
                )
                for i in range(len(time))
            ]

        wave = {"time": time, "v(ref)": train(0), "v(vc)": [0.5] * len(time)}
        for i in range(9):
            wave[f"v(t{i})"] = train(12 + i * 26)
        for node in ("raw_n", "xdut.fault_n", "xdut.xsup.over", "xdut.xsup.pt", "xdut.rst"):
            wave[f"v({node})"] = [0.0] * len(time)
        with patch.object(recovery_range.rest_trace, "load", return_value=wave):
            (row,) = recovery_range.summarize("waveform.raw", 1, [500])
            self.assertEqual(row["traced"], 8)
            self.assertTrue(row["gradeable"])
            self.assertTrue(row["raw_request"])
            self.assertAlmostEqual(row["min_delay_ns"], 2.20)
            self.assertAlmostEqual(row["max_delay_ns"], 2.20)
            wave["v(t4)"] = train(12 + 4 * 26, omit=12)
            (row,) = recovery_range.summarize("waveform.raw", 1, [500])
            self.assertLess(row["traced"], 8)
            self.assertFalse(row["gradeable"])

    def test_batch_report_binds_every_pvt_to_the_staged_receiver(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(recovery_range, "BIASES", [500]):
            root = Path(temp)
            staged = root / "range"
            recovery_range.build(staged, root)
            plan = json.loads((staged / "manifest.json").read_text())
            digest = plan["export_sha256"]
            (tag,) = plan["banks"]
            request = json.loads((staged / f"requests/{tag}.json").read_text())
            deck_hash = hashlib.sha256((staged / f"decks/{tag}.spice").read_bytes()).hexdigest()
            units = []
            workers = []
            for unit in request["corners"]["units"]:
                process = unit["process"]["name"]
                units.append(
                    {
                        **unit,
                        "process": process,
                        "job_id": process,
                        "corner_id": process,
                        "status": "pass",
                        "artifacts": {"raw": "unit.raw"},
                    }
                )
                workers.append(
                    {
                        "job_id": process,
                        "corner_ids": [process],
                        "netlist_closure_verified_by": "worker",
                        "runner_netlist_closure": [{"sha256": digest}],
                    }
                )
            report = {
                "environment": {
                    "backend": {"resolved": "batch"},
                    "netlist_sha256": deck_hash,
                    "netlist_closure": [{"sha256": digest}],
                    "remote": {"fleet": workers},
                },
                "corners": units,
            }
            path = root / "envelope.json"

            def sample(_raw, vdd, _biases):
                delay = 2.18 if vdd == 1.08 else 1.2
                return [
                    {
                        "bias_permille": 500,
                        "vctrl_v": vdd / 2,
                        "gradeable": True,
                        "min_delay_ns": delay,
                        "max_delay_ns": delay,
                        "raw_request": vdd == 1.08,
                        "wired_request": vdd == 1.32,
                        "legacy_over": False,
                    }
                ]

            with patch.object(recovery_range, "summarize", side_effect=sample):
                path.write_text(json.dumps(report))
                by_corner = recovery_range.collect(staged, [path])["summary"]
                self.assertEqual(len(by_corner["ss"]["ss_rest_samples"]), 1)
                self.assertEqual(len(by_corner["ff"]["sub_1p5_assertions"]), 1)
                self.assertEqual(by_corner["tt"]["sub_1p5_assertions"], [])
                workers[0]["runner_netlist_closure"] = []
                path.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, "no worker evidence"):
                    recovery_range.collect(staged, [path])
