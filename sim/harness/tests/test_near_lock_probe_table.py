"""Regression for sampled versus newly launched edges in the #477 probe."""

import importlib.util
import json
import unittest
from pathlib import Path

ARCHIVE = (Path(__file__).resolve().parents[2] / "dll-top-smoke" / "results"
           / "20261227T180000Z-near-lock-probe-ttff")
SPEC = importlib.util.spec_from_file_location("probe_table", ARCHIVE / "probe_table.py")
TABLE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TABLE)


class NearLockProbeTableTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.traces = json.loads((ARCHIVE / "probe_trace.json").read_text())

    def test_ff_assertions_use_the_sampled_t8_and_t4_pulse(self):
        expected = {
            8.05: (808.6, 47.7, 521.0, 797.2),
            98.05: (807.2, 47.9, 521.8, 793.6),
            101.05: (807.9, 48.2, 520.3, 796.5),
            191.05: (806.7, 48.9, 520.5, 794.4),
        }
        actual = {}
        for tag, trace in self.traces.items():
            if tag.startswith("mos_ff"):
                for row in trace["assertions"]:
                    previous = trace["per_edge"][row["ref_edge"] - 2]
                    actual[row["ref_ns"]] = (*TABLE.sampled_pulse(previous, row), row["delay_ps"])
        self.assertEqual(actual, expected)

    def test_tt_mask_uses_the_sampled_launch(self):
        trace = next(trace for tag, trace in self.traces.items() if tag.startswith("mos_tt") and "vic0p500" in tag)
        initial, masked, asserts = trace["per_edge"][:3]
        self.assertEqual(TABLE.sampled_pulse(None, initial), (None, None, None))
        self.assertEqual(TABLE.sampled_pulse(initial, masked)[0], 961.5)
        self.assertEqual(TABLE.sampled_pulse(masked, asserts)[0], 939.3)
        self.assertEqual(asserts["delay_ps"], 936.6)
