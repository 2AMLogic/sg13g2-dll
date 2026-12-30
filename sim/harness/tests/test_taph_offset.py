"""Check the staged #477 sweep across the 1.8 T to 0.70 T wrap."""

import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path

SIM = Path(__file__).resolve().parents[2]
SOURCE = SIM / "supervisor-smoke" / "taph_offset.py"
SPEC = importlib.util.spec_from_file_location("taph_offset", SOURCE)
SWEEP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SWEEP)


class TaphOffsetTest(unittest.TestCase):
    def test_tap_pulses_and_measurements_share_the_guarded_schedule(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "sweep"
            SWEEP.stage(out, Path(tmp) / "osdi")
            for corner in ("tt", "ff"):
                with self.subTest(corner=corner):
                    deck = (out / f"decks/sweep-{corner}.spice").read_text()
                    for node, prior_fall, next_rise in (
                        ("tapn", 81830, 82200),
                        ("taph", 80930, 81922),
                    ):
                        pwl = re.search(rf"^V{node} {node} 0 PWL\(([^)]+)\)", deck, re.M)[1]
                        times = [float(time.removesuffix("p")) for time in pwl.replace("\n+", "").split()[::2]]
                        self.assertEqual(len(times), 1 + 4 * 160)
                        self.assertTrue(all(a < b for a, b in zip(times, times[1:])))
                        self.assertEqual(times[320:322], [prior_fall, next_rise])
                    request = json.loads((out / f"requests/sweep-{corner}.json").read_text())
                    self.assertEqual(request["analysis"]["args"], "2p 161n")
                    measurements = {m["name"]: m["spice"] for m in request["measurements"]}
                    self.assertTrue(measurements["o0_d1800_rst_min"].endswith("from=77n to=79n"))
                    self.assertTrue(measurements["o72_d700_rst_min"].endswith("from=88n to=90n"))
                    self.assertTrue(measurements["o72_d1800_rst_min"].endswith("from=158n to=160n"))
