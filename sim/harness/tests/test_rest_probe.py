"""Guard the row-8 controls and the attribution of half-rail PFD pulses."""

import csv
import gzip
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from line_stream import lines_only

SMOKE = Path(__file__).resolve().parents[2] / "dll-top-smoke"
sys.path.insert(0, str(SMOKE))
import near_lock_starts
import rest_charge
import rest_probe
import rest_trace


class RestProbeTest(unittest.TestCase):
    def test_replay_preserves_every_start_and_measurement(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            original, baseline, candidate = (
                root / name for name in ("original", "baseline", "candidate")
            )
            near_lock_starts.build(original, root)
            rest_probe.build(baseline, root, "replay")
            rest_probe.build(candidate, root, "replay", True)
            for path in (original / "requests").glob("*.json"):
                ref = json.loads(path.read_text())
                for out in (baseline, candidate):
                    req = json.loads((out / "requests" / path.name).read_text())
                    for key in ("corners", "analysis", "models", "measurements", "batch"):
                        self.assertEqual(req[key], ref[key])
                    self.assertIn(rest_probe.FILTER_I, req["options"]["save_vectors"])
            dut = "decks/dut/dll_top.spice"
            self.assertEqual((original / dut).read_bytes(), (baseline / dut).read_bytes())
            self.assertEqual(
                (candidate / dut).read_text(), rest_probe.add_detector((original / dut).read_text())
            )
            manifest = json.loads((candidate / "manifest.json").read_text())
            self.assertEqual(
                manifest["dut_netlists"],
                [
                    {
                        "file": dut,
                        "sha256": hashlib.sha256((candidate / dut).read_bytes()).hexdigest(),
                    }
                ],
            )
            with self.assertRaises(FileExistsError):
                rest_probe.build(baseline, root, "replay")

    def test_pairing_rejects_a_shared_rise_and_incomplete_pulses(self):
        ns = 1e-9
        self.assertEqual(rest_trace.matched([0, 0.5 * ns], [[0.8 * ns]]), {})
        self.assertIsNone(rest_trace.pulse_at(0.5, [], [0.6]))
        self.assertIsNone(rest_trace.pulse_at(0.5, [0.1], []))
        self.assertIsNone(rest_trace.pulse_at(0.5, [0.1], [0.4]))
        self.assertEqual(rest_trace.pulse_at(0.5, [0.1], [0.8]), (0.1, 0.8))

    def test_detector_retains_the_original_supervisor_smoke_gates(self):
        source = json.loads(
            (SMOKE.parent / "supervisor-smoke/requests/sup.request.json").read_text()
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name, enabled in (("base", False), ("candidate", True)):
                out = root / name
                rest_probe.build(out, root, "release", enabled)
                request = json.loads((out / "requests/release.request.json").read_text())
                for key in ("analysis", "corners"):
                    self.assertEqual(request[key], source[key])
                n = len(source["measurements"])
                self.assertEqual(request["measurements"][:n], source["measurements"])
                self.assertEqual(
                    [m["name"] for m in request["measurements"][n:]],
                    ["rst_timeout_peak", "rst_timeout_width"],
                )

    def test_common_reset_identifies_fb_from_two_launches_earlier(self):
        # Eight 1 ns launches. T0..T8 are successive 250 ps tap steps;
        # the PFD sees the 2.15 T arrival 50 ps after masked REF.
        times = [i * 1e-11 for i in range(801)]

        def train(first, width, high=1.08, omit=None):
            return [
                high
                if any(
                    k != omit and first + 100 * k <= i < first + 100 * k + width for k in range(8)
                )
                else 0.0
                for i in range(len(times))
            ]

        wave = {
            "time": times,
            "v(inn)": train(5, 50, 1.0),
            "v(vc)": [0.54] * len(times),
            rest_trace.CURRENT: [1e-6] * len(times),
            "v(xdut.xdut.refm)": train(15, 50),
            "v(xdut.xdut.up)": train(55, 33),
            "v(xdut.xdut.dn)": train(264, 22),
            "v(xdut.xdut.xpfd.reset)": train(270, 20),
        }
        for i in range(9):
            wave[f"v(tn{i})"] = train(20 + i * 25, 50, 1.0)
        for n in (
            "lockn",
            "xdut.xdut.rst",
            "xdut.xdut.xsup.over",
            "xdut.xdut.xsup.near",
            "xdut.xdut.xsup.pt",
        ):
            wave[f"v({n})"] = [0.0] * len(times)
        for term in ("a_up", "a_dn_n", "b_up"):
            wave[f"v(xdut.xdut.xsup.xwin.{term})"] = [0.0] * len(times)
        rows, _ = rest_trace.analyse(wave, 8)
        self.assertEqual(rows[4]["periods_back"], 2)
        self.assertAlmostEqual(rows[4]["fb_minus_refm_ps"], 50)
        self.assertAlmostEqual(rows[4]["filter_fC"], 1)
        self.assertAlmostEqual(rows[4]["up_ps"], 330)
        self.assertAlmostEqual(rows[4]["dn_ps"], 220)
        wave["v(tn4)"] = train(120, 50, 1.0, omit=2)
        rows, _ = rest_trace.analyse(wave, 8)
        self.assertEqual(rows[4]["pair"], "untraced FB launch")
        self.assertIsNone(rows[4]["periods_back"])
        # Release between launches 3 and 4. With launch 4 explicitly
        # suppressed, the first admitted REFM belongs to launch 5.
        wave["v(xdut.xdut.rst)"] = [1.08 if i <= 385 else 0.0 for i in range(len(times))]
        wave["v(xdut.xdut.refm)"] = train(15, 50, omit=4)
        _, summary = rest_trace.analyse(wave, 8)
        release = summary["reset_releases"][0]
        self.assertEqual(release["raw_rises_skipped"], 1)
        self.assertAlmostEqual(release["first_refm_launch_ns"], rows[5]["ref_ns"])

    def test_hashed_load_reads_once_line_by_line_and_digests_every_byte(self):
        # CRLF line ends, padded fields and trailing blank space all count.
        capture = (
            b"Title: capture\r\nNo. Points: 2\r\nVariables:\r\n"
            b"\t0\ttime\ttime\r\n\t1\tv(vc)\tvoltage \r\nValues:\r\n"
            b" 0\t0.0\r\n\t0.5\r\n\r\n 1\t1e-9 \r\n\t0.25\t\r\n\r\n \t \r\n  "
        )
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "waveform.raw"
            path.write_bytes(capture)
            plain = rest_trace.load(path)
            for source in (path, str(path)):
                with self.subTest(source=type(source).__name__), lines_only(path) as opened:
                    wave, digest = rest_trace.load_hashed(source)
                    self.assertEqual(opened, ["rb"])
                    self.assertEqual(wave, {"time": [0.0, 1e-9], "v(vc)": [0.5, 0.25]})
                    self.assertEqual(wave, plain)
                    self.assertEqual(digest, hashlib.sha256(capture).hexdigest())

    def test_hashed_load_digest_does_not_depend_on_where_the_parser_stops(self):
        capture = b"one\ntwo\r\nthree"
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "waveform.raw"
            path.write_bytes(capture)
            # A parser that takes the first line and leaves the rest unread.
            with mock.patch.object(rest_trace, "read_waveform", next):
                wave, digest = rest_trace.load_hashed(path)
        self.assertEqual(wave, b"one\n")
        self.assertEqual(digest, hashlib.sha256(capture).hexdigest())

    def test_charge_interpolates_both_ends_and_preserves_sign(self):
        # Integral of -2t from .5 to 2.5 on an uneven time grid.
        self.assertAlmostEqual(rest_trace.charge([0, 1, 3], [0, -2, -6], 0.5, 2.5), -6)
        with self.assertRaisesRegex(ValueError, "outside"):
            rest_trace.charge([0, 1], [0, 1], 0, 2)
        with self.assertRaisesRegex(ValueError, "ends at"):
            rest_trace.analyse({"time": [0, 1e-9]}, 2)

    def _pins(self, path, segments):
        with gzip.open(path, "wt", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["end_ns", "time_s", *rest_probe.PUMP_PINS, "vc"])
            for end, times, vc in segments:
                for t in times:
                    writer.writerow([end, t * 1e-9, 1, 0, 0.8, 0.7, 0.3, 0.4, vc])

    def test_pump_replay_scores_windows_of_one_continuous_record(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pins = root / "pins.csv.gz"
            self._pins(pins, [(90, (0, 36, 40, 86, 90), 0.54)])
            out = root / "replay"
            rest_charge.build(pins, out, root, score_ends=[40, 90])
            req = json.loads((out / "request.json").read_text())
            measures = {m["name"]: m["spice"] for m in req["measurements"]}
            self.assertEqual(len(measures), 22)
            self.assertIn("from=3.6e-08 to=4e-08", measures["q_40_observed_sum"])
            self.assertIn("from=8.6e-08 to=9e-08", measures["q_90_tracking_p"])
            deck = (out / "pump.spice").read_text()
            self.assertIn("Vsum_lower out_lower vc -0.12", deck)
            self.assertIn("Etrack VDUMP VSS VOUT VSS 1", deck)
            self.assertEqual(req["corners"]["units"][0]["supply_v"], {"Vdd": 1.08})

    def test_pump_replay_never_carries_state_between_captures(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            kept = (90, (74, 86, 90), 0.54)
            decks = []
            for name, preceding in (("high", 0.94), ("low", 0.54)):
                pins = root / f"{name}.csv.gz"
                self._pins(pins, [(40, (24, 36, 40), preceding), kept])
                with self.assertRaisesRegex(ValueError, "separate segments"):
                    rest_charge.build(pins, root / name, root)
                rest_charge.build(pins, root / name, root, segment_end=90)
                decks.append((root / name / "pump.spice").read_text())
            self.assertEqual(*decks)
            with self.assertRaisesRegex(ValueError, "warm-up or capture"):
                rest_charge.build(pins, root / "other", root, segment_end=90, score_ends=[40])
