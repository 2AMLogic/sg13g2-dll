"""Check decision 0031's published DRC and LVS limits against the reports.

klt signoff grades the verdicts without checking the coverage disclosure.
"""
import json
import unittest
from pathlib import Path


LAYOUT = Path(__file__).resolve().parent.parent
README = (LAYOUT / "README.md").read_text(encoding="utf-8")
DECISION = LAYOUT.parent / "spec/decisions/0031-lock-detector-slow-ramp-release.md"
SUBCELLS = ("vmov_cmp", "lock_detector")


def report(cell, check):
    return json.loads((LAYOUT / cell / f"{check}_report.json").read_text(encoding="utf-8"))


def section(heading):
    text = README.partition(heading + "\n")[2].split("\n#", 1)[0]
    return " ".join(text.replace("`", "").split())


class DetectorDisclosures(unittest.TestCase):
    def test_shared_drc_coverage(self):
        top = report("dll_top", "drc")
        assembly = section("## dll_top assembly (issue #367)")
        disclosure = section("### Lock detector coverage")
        decision = DECISION.read_text(encoding="utf-8")
        self.assertIn("(../../layout/README.md#lock-detector-coverage)", decision)
        self.assertIn("(#dll_top-assembly-issue-367)", disclosure)
        self.assertIn("coverage.layers_in_stream_without_rules", disclosure)
        self.assertIn(top["provenance"]["deck"]["content_hash"], assembly)
        shared = ("rules_skipped", "deck_scope")
        for field in shared:
            self.assertIn(f"coverage.{field}", disclosure)
            self.assertIn(", ".join(top["coverage"][field]), assembly)
        for cell in SUBCELLS:
            with self.subTest(cell=cell):
                drc = report(cell, "drc")
                self.assertIn(f"({cell}/drc_report.json)", disclosure)
                layers = drc["coverage"]["layers_in_stream_without_rules"]
                self.assertIn(", ".join(layers), disclosure)
                # The cross-reference depends on a common deck, skipped rules and scope.
                self.assertEqual(drc["provenance"]["deck"], top["provenance"]["deck"])
                for field in shared:
                    self.assertEqual(drc["coverage"][field], top["coverage"][field])

    def test_lvs_warning_table(self):
        rows = [line for line in README.splitlines() if "/lvs_report.json)" in line]
        for cell in (*SUBCELLS, "dll_top"):
            with self.subTest(cell=cell):
                lvs = report(cell, "lvs")
                counts = lvs["category_counts"]
                anchored = next(m for m in lvs["mismatches"]
                                if m["category"] == "topology.top_level_pins_anchored")
                passive = sum(counts[name] for name in ("device.geometry_not_compared",
                                                        "device.placeholder_value",
                                                        "device.parameter_excluded"))
                flattened = counts.get("topology.flattened", 0)
                self.assertEqual(lvs["error_count"], 0)
                row = (f"| [`{cell}`]({cell}/lvs_report.json) | {anchored['details']['pin_count']} "
                       f"| {passive} | {flattened} | {lvs['mismatch_count']} |")
                self.assertIn(row, rows)

    def test_lvs_compares_passive_geometry(self):
        # Warning totals alone cannot tell which parameters were compared.
        for cell in (*SUBCELLS, "dll_top"):
            with self.subTest(cell=cell):
                coverage = {d["class"]: d for d in report(cell, "lvs")["device_parameter_coverage"]}
                self.assertCountEqual(coverage["rppd"]["compared"], ["L", "W"])
                self.assertCountEqual(coverage["cap_cmim"]["compared"], ["A", "P"])
