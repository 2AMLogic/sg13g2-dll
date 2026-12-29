"""Regression for absent pulse edges and the distinct FF K4 timing reference."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "delay-closure"))
from refine_one_stage import refine, refinement_points


class OneStageRefinement(unittest.TestCase):
    def test_pulse_loss_is_probed_without_interpolating_across_it(self):
        points = [(450, 1.1e-9), (500, None), (550, 0.9e-9)]
        self.assertEqual(refinement_points(points), set(range(500, 551, 5)))

    def test_ff_refines_both_timing_references_and_excludes_reset_rail(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            deck = b"* test only\n"
            (out / "open.spice").write_bytes(deck)
            units, results = [], []
            for v, ns in [(0.45, 1.3), (0.50, 1.1), (0.55, 0.8), (0.60, 0.7), (0.65, 0.6), (1.32, 0.4)]:
                bias = {"Vdd": 1.32, "Vc": v}
                units.append({"process": {"name": "mos_ff"}, "temperature_c": -40, "supply_v": bias})
                results.append({"process": "mos_ff", "temperature_c": -40, "supply_v": bias,
                                "status": "pass", "measurements": [
                                    {"name": "rise_t8", "value": ns * 1e-9},
                                    {"name": "rise_t0", "value": 0.2e-9},
                                    {"name": "rise_t8_pfd", "value": (ns + 0.3) * 1e-9}]})
            request = {"netlist": "open.spice", "corners": {"units": units}}
            report = {"environment": {"netlist_sha256": hashlib.sha256(deck).hexdigest()}, "corners": results}
            (out / "open.request.json").write_text(json.dumps(request))
            (out / "open.envelope.json").write_text(json.dumps(report))
            refine(out)
            fine = json.loads((out / "fine.request.json").read_text())["corners"]["units"]
            biases = {u["supply_v"]["Vc"] for u in fine}
            self.assertIn(0.517, biases)  # REF to T8 at 1 ns
            self.assertIn(0.475, biases)  # T0 to T8 at 1 ns
            self.assertIn(0.575, biases)  # REF to the PFD branch at 1 ns
            self.assertEqual(max(biases), 0.65)  # reset rail (1.32 V) stays out
            (out / "open.spice").write_bytes(deck + b"* another candidate\n")
            with self.assertRaisesRegex(ValueError, "candidate deck"):
                refine(out)
