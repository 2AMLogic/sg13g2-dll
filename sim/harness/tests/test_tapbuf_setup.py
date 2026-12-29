"""Regressions for the 100 ps setup classification in issues #389 and #509."""

from collections import Counter
from decimal import Decimal
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


BENCH = Path(__file__).resolve().parents[2] / "supervisor-smoke"
ARCHIVE = BENCH / "results/20261210T233500Z-tapbuf-setup"
FOLLOWUP = BENCH / "results/20261229T193656Z-taph-100ps"
REFINEMENTS = [ARCHIVE / f"setup_tapbuf_ss_mc_ref{shard}.envelope.json/report.json"
               for shard in (1, 2, 3)]


def load_module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mc = load_module(ARCHIVE / "mc_tab.py")
refine = load_module(BENCH / "prepare_setup_refinement.py")


class TapBufferSetupTest(unittest.TestCase):
    def test_archived_draws_at_100_ps(self):
        draws, missing_replays = mc.read_draws([mc.ARCHIVE])
        counts = Counter(mc.bracket(points)[2] for points in draws.values())
        self.assertEqual(counts, {"fail": 8, "pass": 6, "unresolved": 18})
        self.assertEqual(missing_replays, [])

    def test_archived_refinement_without_cross_build_replay_is_provisional(self):
        output = subprocess.check_output(
            [sys.executable, "-IB", mc.__file__, *REFINEMENTS], text=True,
        )
        self.assertIn("Cross-build replay unverified", output)
        self.assertIn("b53a1e335ff2", output)
        self.assertIn("Provisional pooled result at 100 ps (32 draws): 12 fail, 11 pass, 9 unresolved", output)

    def test_archived_refinement_requests_match_report_source_leads(self):
        for path in REFINEMENTS:
            with self.subTest(report=path.parent.name):
                name = path.parent.name.removesuffix(".envelope.json")
                request = json.loads((ARCHIVE / "requests" / f"{name}.request.json").read_text())
                report = json.loads(path.read_text())
                leads = Counter(unit["supply_v"]["VLEAD"] for unit in report["corners"])
                self.assertEqual(leads, dict.fromkeys(request["corners"]["supply_v"]["VLEAD"], 32))

    def test_followup_draws_at_printed_precision(self):
        output = subprocess.check_output(
            [sys.executable, "-IB", FOLLOWUP / "mc_tab_509.py"], text=True,
        )
        self.assertIn("At 100 ps (32 draws): 14 fail, 9 pass, 9 unresolved", output)
        unresolved = [int(line.split()[0]) for line in output.splitlines()
                      if line.endswith("  unresolved")]
        self.assertEqual(unresolved, [0, 1, 9, 14, 15, 18, 21, 22, 31])
        self.assertEqual(output, (FOLLOWUP / "mc_tab_509.txt").read_text())

    def test_nominal_straddle_and_printed_endpoints(self):
        report = json.loads((ARCHIVE / "setup_tapbuf_ss_fine.envelope.json/report.json").read_text())
        points = [mc.observation(unit) for unit in report["corners"]]
        self.assertEqual(mc.bracket(points), (Decimal("99.94"), Decimal("100.99"), "unresolved"))
        self.assertEqual(mc.bracket(points + [(Decimal("100.00"), False)])[2], "unresolved")
        self.assertEqual(mc.bracket(points + [(Decimal("100.00"), True)])[2], "unresolved")
        self.assertEqual(mc.bracket(points + [(Decimal("100.01"), False)])[2], "fail")
        self.assertEqual(mc.bracket(points + [(Decimal("99.99"), True)])[2], "pass")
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
        paths = [mc.ARCHIVE, *REFINEMENTS]
        pooled_draws, _ = mc.read_draws(paths)
        refinement = json.loads(REFINEMENTS[0].read_text())
        report = json.loads(mc.ARCHIVE.read_text())
        report["corners"] = [u for u in report["corners"] if u["supply_v"]["VLEAD"] == 0.265]
        report["corner_count"] = len(report["corners"])
        report["environment"]["engine_build"] = refinement["environment"]["engine_build"]
        unit = report["corners"][0]
        with tempfile.TemporaryDirectory() as tmp:
            replay = Path(tmp) / "report.json"
            paths.append(replay)
            replay.write_text(json.dumps(report))
            self.assertEqual(mc.read_draws(paths), (pooled_draws, []))
            crossing = next(m for m in unit["measurements"] if m["name"] == "t_taph_f")
            crossing["value"] += 1e-12
            replay.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "pin lead or capture changed"):
                mc.read_draws(paths)
            unit["monte_carlo"]["mismatch_seed"] += 1
            replay.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "different seed"):
                mc.read_draws(paths)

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
