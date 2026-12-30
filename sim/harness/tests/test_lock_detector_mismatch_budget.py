"""Check decision 0019's input-referred offset table against the nominal tt replay."""

import json
import math
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / "sim/lock-detector-smoke/results/20261230T014857Z-sink-gm-tt"
ADR = ROOT / "spec/decisions/0019-vmov-cmp-replica-threshold.md"


class MismatchBudgetTests(unittest.TestCase):
    def test_four_pair_budget_at_each_ladder_bias(self):
        envelope = json.loads((RUN / "gm.envelope.json").read_bytes())
        corner, = envelope["corners"]
        self.assertEqual((corner["corner_id"], corner["status"]), ("mos_tt/1.200V/27C", "pass"))
        values = {m["name"]: m["value"] for m in corner["measurements"]}

        table = ADR.read_text().split("Four-term RSS (mV rms) |", 1)[1].split("\n\n", 1)[0]
        rows = [line.strip().strip("|").split("|") for line in table.strip().splitlines()[1:]]
        self.assertEqual([float(row[0]) for row in rows], [0.600, 0.783, 0.850, 0.895, 1.000])
        for row, interval_v in zip(rows, [0.010, 0.005, 0.010, 0.010, 0.010]):
            tag = f"{round(float(row[0]) * 1000):04d}"
            with self.subTest(bias=row[0].strip()):
                gain = (values[f"vsa_hi_{tag}"] - values[f"vsa_lo_{tag}"]) / interval_v
                terms = (
                    3.90 * gain,
                    7.80 * gain * values[f"sink_gm_{tag}"] / values[f"follower_gm_{tag}"],
                    math.sqrt(2) * 2.20 / math.sqrt(4.0),
                    7.80 * values[f"mirror_gm_{tag}"] / values[f"ota_gm_{tag}"],
                )
                expected = [round(value, 2) for value in (*terms, math.hypot(*terms))]
                self.assertEqual([float(cell) for cell in row[1:]], expected)
