"""Acquisition requests must be ready to replay as soon as dllbench stages them."""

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
