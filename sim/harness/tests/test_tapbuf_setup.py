"""Regressions for the 100 ps setup classification in issue #389."""

from collections import Counter
from decimal import Decimal
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


BENCH = Path(__file__).resolve().parents[2] / "supervisor-smoke"
ARCHIVE = BENCH / "results/20261210T233500Z-tapbuf-setup"


def load_module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mc = load_module(ARCHIVE / "mc_tab.py")
refine = load_module(BENCH / "prepare_setup_refinement.py")


class TapBufferSetupTest(unittest.TestCase):
    def test_archived_draws_at_100_ps(self):
        draws = mc.read_draws([mc.ARCHIVE])
        counts = Counter(mc.bracket(points)[2] for points in draws.values())
        self.assertEqual(counts, {"fail": 8, "pass": 6, "unresolved": 18})

    def test_nominal_straddle_and_measured_endpoints(self):
        report = json.loads((ARCHIVE / "setup_tapbuf_ss_fine.envelope.json/report.json").read_text())
        points = [mc.observation(unit) for unit in report["corners"]]
        self.assertEqual(mc.bracket(points), (Decimal("99.94"), Decimal("100.99"), "unresolved"))
        self.assertEqual(mc.bracket(points + [(100, False)])[2], "fail")
        self.assertEqual(mc.bracket(points + [(100, True)])[2], "pass")
        with self.assertRaisesRegex(ValueError, "non-monotonic"):
            mc.bracket(points + [(98, True)])

    def test_inconclusive_unit_with_valid_readings_is_rejected(self):
        report = json.loads(mc.ARCHIVE.read_text())
        unit = next(u for u in report["corners"] if u["status"] == "pass")
        mc.observation(unit)
        unit["status"] = "inconclusive"
        unit["diagnostics"][0]["severity"] = "warning"
        with self.assertRaisesRegex(ValueError, "graded inconclusive"):
            mc.observation(unit)

    def test_refinement_must_replay_the_same_draw(self):
        report = json.loads(mc.ARCHIVE.read_text())
        report["corners"] = [u for u in report["corners"] if u["supply_v"]["VLEAD"] == 0.265]
        report["corner_count"] = len(report["corners"])
        sample = report["corners"][0]["monte_carlo"]
        with tempfile.TemporaryDirectory() as tmp:
            replay = Path(tmp) / "report.json"
            replay.write_text(json.dumps(report))
            self.assertEqual(mc.read_draws([mc.ARCHIVE, replay]), mc.read_draws([mc.ARCHIVE]))
            sample["mismatch_seed"] += 1
            replay.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "different seed"):
                mc.read_draws([mc.ARCHIVE, replay])

    def test_staged_requests_keep_deck_seeds_and_control(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            refine.stage(out, Path(tmp) / "osdi")
            requests = {p.name.split(".")[0]: json.loads(p.read_text()) for p in (out / "requests").glob("*.json")}
            self.assertEqual(set(requests), {"ss-below", "ss-above", "ss-mc", "ss-control", "sf"})
            original = json.loads((ARCHIVE / "requests/setup_tapbuf_ss_mc.request.json").read_text())
            for req in requests.values():
                self.assertEqual(((out / "requests") / req["netlist"]).read_bytes(),
                                 (ARCHIVE / "decks/setup_tapbuf.spice").read_bytes())
                self.assertNotIn("t_bup_r", [m["name"] for m in req["measurements"]])
                self.assertEqual(req["backend"], "batch")
            for name in ("ss-control", "ss-mc"):
                self.assertEqual(requests[name]["monte_carlo"], original["monte_carlo"])
            self.assertEqual(requests["ss-control"]["corners"]["process"], ["mos_ss"])
            self.assertIn(0.265, requests["ss-mc"]["corners"]["supply_v"]["VLEAD"])
            self.assertEqual(requests["sf"]["corners"]["process"], ["mos_sf"])
