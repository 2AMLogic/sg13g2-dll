"""Acquisition requests must be ready to replay as soon as dllbench stages them."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SMOKE = Path(__file__).resolve().parents[2] / "dll-top-smoke"
sys.path.insert(0, str(SMOKE))
import near_lock_starts


class NearLockStartsTest(unittest.TestCase):
    def test_both_clock_groups_have_capture_if_interrupted_after_staging(self):
        build = near_lock_starts.dllbench.build

        def interrupt_after_build(*args, **kwargs):
            build(*args, **kwargs)
            raise InterruptedError

        replay = SMOKE / "results/20261225T192024Z-near-lock-ss/requests"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "starts"
            with mock.patch.object(near_lock_starts.dllbench, "build", interrupt_after_build):
                with self.assertRaises(InterruptedError):
                    near_lock_starts.build(out, Path(tmp))

            for tag in ("f100", "f100c200"):
                with self.subTest(tag=tag):
                    name = f"{tag}.request.json"
                    options = json.loads((out / "requests" / name).read_text())["options"]
                    expected = json.loads((replay / name).read_text())["options"]
                    self.assertIs(options.get("waveforms"), True)
                    self.assertEqual(options["save_vectors"], expected["save_vectors"])
                    base = json.loads((out / "base" / f"{tag}.base.request.json").read_text())
                    self.assertNotIn("waveforms", base["options"])
                    self.assertNotIn("save_vectors", base["options"])

    def test_endpoint_clock_groups_cover_the_nine_named_starts_at_each_corner(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "starts"
            near_lock_starts.build(out, Path(tmp), ("mos_ss", "mos_tt", "mos_ff"), endpoints=True)
            manifest = json.loads((out / "manifest.json").read_text())
            self.assertEqual(manifest["f0_hz"], 1e9)
            self.assertEqual(manifest["run_s"], 2e-6)
            dut = (out / "decks/dut/dll_top.spice").read_bytes()
            self.assertEqual(manifest["staged_dut_sha256"], hashlib.sha256(dut).hexdigest())
            self.assertTrue(manifest["reduced_set"])
            groups = {r["tag"]: r for r in manifest["requests"]}
            self.assertEqual(set(groups), {"f080", "f080c200", "f120", "f120c200"})
            for tag, frequency in (("f080", 0.8e9), ("f120", 1.2e9)):
                states = []
                for group, count in ((tag, 18), (tag + "c200", 3)):
                    info = groups[group]
                    self.assertEqual(info["period_s"], 1 / frequency)
                    self.assertEqual(info["freq_hz"], frequency)
                    request = json.loads((out / "requests" / f"{group}.request.json").read_text())
                    self.assertEqual(len(request["corners"]["units"]), count)
                    self.assertEqual(len(request["measurements"]), 142)
                    peak = next(m for m in request["measurements"] if m["name"] == "lock_peak")
                    self.assertEqual(peak["spice"], ".meas tran lock_peak max v(lockn) from=0 to=2e-06")
                    self.assertEqual(request["options"]["save_vectors"], near_lock_starts.SAVE_VECTORS)
                    states.extend(s["name"] for s in info["states"])
                aliases = groups[tag]["state_aliases"]
                self.assertEqual(aliases, {"s4a_half_T": "s1_min_rail", "s4b_one_and_half_T": "s3_mid"})
                self.assertCountEqual(states + list(aliases), near_lock_starts.dllbench.STATES)
            self.assertEqual(near_lock_starts.dllbench.check(out), 0)
