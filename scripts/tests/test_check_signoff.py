"""`scripts/check-signoff.sh --write` derives the T1 item-1 pin (issue #428).

Runs a copy of check-signoff.sh in a throwaway tree whose scripts/klt.sh is a
stub, so no uv, xschem or PDK is needed. The stub answers the three
``klt signoff`` calls with the two rules the script depends on: an attestation
envelope records the sha256 of its inventory as ``provenance.input.content_hash``,
and grading an item whose manifest pin disagrees with that hash yields
``stale_evidence``. The pin was hand-kept while --write regenerated the
inventory, so a design change that moved the inventory left the pin behind,
and the regenerated record agreed with the demotion, so the CI check stayed
green. Pinned here: after a design change --write rewrites the pin from the
inventory it regenerated, the record grades item 1 met and no other byte of
the manifest moves; on a fresh tree a second --write changes nothing; and a
manifest with no item-1 entry to pin stops --write before anything is graded.
"""

import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
M = "manifests"
LAYOUT = "sha256:" + "8e55" * 16
HYGIENE = b"{}\n"
MANIFEST = (
    '{\n'
    '  "block": "fixture",\n'
    '  "kind": "analog",\n'
    '  "evidence": {\n'
    '    "1": {"file": "manifests/evidence/item-1-design-sources.json", "content_hash": "%s"},\n'
    '    "2": {"file": "manifests/evidence/item-2-layout.json", "content_hash": "%s"},\n'
    '    "10": {"file": "manifests/evidence/item-10-repo-hygiene.json", "content_hash": "%s"}\n'
    '  }\n'
    '}\n')
STUB_KLT = r'''#!/usr/bin/env python3
import hashlib, json, sys
def arg(flag):
    return sys.argv[sys.argv.index(flag) + 1]
if sys.argv[1] == "lvs":  # --check: like klt, resolve inputs against the cwd
    env = json.load(open(arg("--check")))["environment"]
    drift = hashlib.sha256(open(env["reference"], "rb").read()).hexdigest() != env["reference_sha256"]
    print("status:", "drifted" if drift else "fresh")
    sys.exit(3 if drift else 0)
if "--attest" in sys.argv:
    inventory = arg("--inventory")
    digest = "sha256:" + hashlib.sha256(open(inventory, "rb").read()).hexdigest()
    envelope = json.dumps({"t1_item": int(arg("--attest")), "status": "pass",
                           "provenance": {"input": {"content_hash": digest}}}, indent=2) + "\n"
    if "-o" in sys.argv:
        open(arg("-o"), "w").write(envelope)
    else:
        sys.stdout.write(envelope)
    sys.exit(0)
items = []
for item, ref in json.load(open(arg("--manifest")))["evidence"].items():
    met = json.load(open(ref["file"]))["provenance"]["input"]["content_hash"] == ref["content_hash"]
    items.append({"id": int(item), "status": "met" if met else "unmet",
                  "reason": None if met else "stale_evidence"})
json.dump({"items": items}, sys.stdout, indent=2)
sys.exit(0 if all(i["status"] == "met" for i in items) else 3)
'''


class WriteDerivesThePin(unittest.TestCase):
    def setUp(self):
        self.root = root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        shutil.copytree(ROOT / "scripts", root / "scripts",
                        ignore=shutil.ignore_patterns("tests", "__pycache__"))
        klt = root / "scripts" / "klt.sh"
        klt.write_text(STUB_KLT)
        klt.chmod(0o755)
        (root / "design" / "tools").mkdir(parents=True)
        shutil.copy(ROOT / "design" / "tools" / "item1_inventory.py", root / "design" / "tools")
        (root / "design" / "netlist.sh").write_text('BLOCKS=(\n  "alpha"\n)\n')
        for name in ("alpha.sch", "alpha.sym", "tools/cells.py", "tools/mksch.py"):
            (root / "design" / name).write_text("X\n")
        (root / M / "evidence").mkdir(parents=True)
        (root / M / "item-10-inventory.json").write_bytes(HYGIENE)
        (root / M / "evidence" / "item-2-layout.json").write_text(
            json.dumps({"provenance": {"input": {"content_hash": LAYOUT}}}))
        self.inventory = self.derived_inventory()
        (root / M / "item-1-design-sources.json").write_bytes(self.inventory)
        self.manifest = MANIFEST % (self.pin(self.inventory), LAYOUT, self.pin(HYGIENE))
        (root / M / "sg13g2-dll.json").write_text(self.manifest)

    def derived_inventory(self):
        return subprocess.run(["python3", "-I", "design/tools/item1_inventory.py"],
                              cwd=self.root, check=True, capture_output=True).stdout

    @staticmethod
    def pin(raw):
        return "sha256:" + hashlib.sha256(raw).hexdigest()

    def path(self, *parts):
        return self.root.joinpath(M, *parts)

    def manifests(self):
        return {p.relative_to(self.root): p.read_bytes()
                for p in sorted(self.path().rglob("*")) if p.is_file()}

    def run_script(self, *args):
        return subprocess.run(["bash", str(self.root / "scripts" / "check-signoff.sh"), *args],
                              cwd=self.root, capture_output=True, text=True)

    def write(self):
        return self.run_script("--write")

    def graded(self, item):
        record = json.loads(self.path("sg13g2-dll.signoff.json").read_text())
        return next(i for i in record["items"] if i["id"] == item)

    def test_a_design_change_moves_the_pin_and_item_1_grades_met(self):
        (self.root / "design" / "beta.sch").write_text("X\n")
        r = self.write()
        self.assertEqual(r.returncode, 0, r.stderr)
        inventory = self.path("item-1-design-sources.json").read_bytes()
        self.assertIn('"design/beta.sch"', inventory.decode())
        self.assertNotEqual(self.pin(inventory), self.pin(self.inventory))
        self.assertEqual(self.path("sg13g2-dll.json").read_text(),
                         self.manifest.replace(self.pin(self.inventory), self.pin(inventory)))
        envelope = json.loads(self.path("evidence", "item-1-design-sources.json").read_text())
        self.assertEqual(envelope["provenance"]["input"]["content_hash"], self.pin(inventory))
        for item in (1, 2, 10):
            self.assertEqual(self.graded(item), {"id": item, "status": "met", "reason": None})

    def test_a_fresh_tree_is_byte_identical_after_a_second_write(self):
        manifest = self.path("sg13g2-dll.json")
        mtime = manifest.stat().st_mtime_ns
        self.assertEqual(self.write().returncode, 0)
        first = self.manifests()
        self.assertEqual(self.write().returncode, 0)
        self.assertEqual(self.manifests(), first)
        self.assertEqual(manifest.read_text(), self.manifest)
        self.assertEqual(manifest.stat().st_mtime_ns, mtime)

    def test_a_manifest_with_nothing_to_pin_stops_before_grading(self):
        bare = '{\n  "block": "fixture",\n  "kind": "analog",\n  "evidence": {}\n}\n'
        self.path("sg13g2-dll.json").write_text(bare)
        r = self.write()
        self.assertEqual(r.returncode, 1)
        self.assertIn("manifests/sg13g2-dll.json", r.stderr)
        self.assertEqual(self.path("sg13g2-dll.json").read_text(), bare)
        self.assertFalse(self.path("sg13g2-dll.signoff.json").exists())

    def test_a_netlist_change_invalidates_a_cited_lvs_report(self):
        # PR #550: the detector schematic changed after the cited comparison.
        # The GDS did not, so the grade and the records still looked fresh.
        cell = self.root / "layout" / "top"
        cell.mkdir(parents=True)
        netlist = cell / "ref.spice"
        netlist.write_text("before\n")
        (cell / "lvs_report.json").write_text(json.dumps({
            "provenance": {"input": {"content_hash": LAYOUT}},
            "environment": {"reference": "ref.spice",
                            "reference_sha256": hashlib.sha256(netlist.read_bytes()).hexdigest()}}))
        lvs = {"file": "layout/top/lvs_report.json", "content_hash": LAYOUT}
        # The stub grades single entries only, so give it the plain form and
        # check the item-11 list form against the guard alone below.
        cited = json.loads(self.manifest)
        cited["evidence"]["4"] = lvs
        manifest = self.path("sg13g2-dll.json")
        manifest.write_text(json.dumps(cited))
        self.assertEqual(self.write().returncode, 0)
        fresh = self.run_script()
        self.assertEqual(fresh.returncode, 0, fresh.stderr)

        netlist.write_text("after\n")
        before = self.manifests()
        for args in ((), ("--write",)):
            with self.subTest(args=args):
                r = self.run_script(*args)
                self.assertEqual(r.returncode, 1)
                self.assertIn("DRIFT: layout/top/lvs_report.json", r.stderr)
                self.assertEqual(self.manifests(), before)

        cited["evidence"]["11"] = [cited["evidence"]["2"], cited["evidence"].pop("4")]
        manifest.write_text(json.dumps(cited))
        self.assertIn("DRIFT: layout/top/lvs_report.json", self.run_script("--write").stderr)
        del cited["evidence"]["11"]  # withdrawn
        manifest.write_text(json.dumps(cited))
        self.assertEqual(self.write().returncode, 0)


if __name__ == "__main__":
    unittest.main()
