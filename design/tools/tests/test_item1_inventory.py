"""The item-1 inventory is derived from the tree, not hand-kept.

`klt signoff --attest 1` hashes the paths `manifests/item-1-design-sources.json`
lists and nothing else, so a design source missing from that file is attested
by nothing while the attestation still reads `pass` (#369). `design/tools/
item1_inventory.py` derives both lists, and `scripts/check-signoff.sh` writes
and byte-compares its output. Pinned here: the committed file is exactly what
the real tree yields; a fixture tree proves the rule (schematics, then symbols,
each sorted, then the generators; one `derived` entry per `BLOCKS` row in
order; nothing else under design/ leaks in); and a tree the rule cannot read is
refused on stderr with a non-zero exit and nothing on stdout, so a redirected
run cannot leave a half-written inventory behind. Nothing simulates and nothing
in the repo is written.
"""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

DESIGN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOT = os.path.dirname(DESIGN)
sys.path.insert(0, os.path.join(DESIGN, "tools"))

import item1_inventory  # noqa: E402

COMMITTED = Path(ROOT) / "manifests" / "item-1-design-sources.json"

NETLIST_SH = """\
#!/usr/bin/env bash
# One row per export. The first word names the export.
BLOCKS=(
  "zeta alpha beta"
  # a comment line inside the array
  "alpha"

  "beta"
)
TOP=""
case "$1" in
  --check) CHECK=1; shift ;;
  *) echo "unknown $1" >&2; exit 2 ;;
esac
for row in "${BLOCKS[@]}"; do
  blk="${row%% *}"
done
"""


def derived(top):
    return {
        "path": f"design/netlist/{top}.spice",
        "generator": "design/netlist.sh (klt netlist --block)",
        "check": {"argv": ["design/netlist.sh", "--check", "--top", top], "local_only": True},
    }


class CommittedInventory(unittest.TestCase):
    def test_main_prints_the_committed_file_byte_for_byte(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(item1_inventory.main(), 0)
        self.assertEqual(out.getvalue().encode(), COMMITTED.read_bytes())


class FixtureTree(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        d = self.root / "design"
        d.mkdir()
        for name in ("zeta.sch", "alpha.sch", "mid.sym", "alpha.sym", "NOTES.md", "xschemrc"):
            (d / name).write_text("X\n")
        (d / "netlist").mkdir()
        for name in ("zeta.spice", "alpha.spice", "beta.spice"):
            (d / "netlist" / name).write_text("* spice\n")
        (d / "tools" / "tests").mkdir(parents=True)
        for name in ("cells.py", "mksch.py", "item1_inventory.py", "probe.sch",
                     Path("tests") / os.path.basename(__file__)):
            (d / "tools" / name).write_text("# tool\n")
        self.write_netlist(NETLIST_SH)

    def write_netlist(self, text):
        (self.root / "design" / "netlist.sh").write_text(text)

    def inventory(self):
        return item1_inventory.inventory(str(self.root / "design"))

    def test_sources_are_schematics_then_symbols_then_generators(self):
        self.assertEqual(self.inventory()["sources"], [
            "design/alpha.sch", "design/zeta.sch",
            "design/alpha.sym", "design/mid.sym",
            "design/tools/cells.py", "design/tools/mksch.py",
        ])

    def test_derived_is_one_entry_per_blocks_row_in_order(self):
        self.assertEqual(self.inventory()["derived"], [derived("zeta"), derived("alpha"), derived("beta")])

    def test_the_header_is_the_item_1_inventory(self):
        inv = self.inventory()
        self.assertEqual((inv["schema_version"], inv["kind"], inv["t1_item"]),
                         (1, "t1-attestation-inventory", 1))
        self.assertEqual(inv["description"], item1_inventory.DESCRIPTION)

    def test_render_is_the_inventory_indented_two_with_one_final_newline(self):
        text = item1_inventory.render(str(self.root / "design"))
        self.assertEqual(json.loads(text), self.inventory())
        self.assertTrue(text.endswith("}\n"))
        self.assertEqual(text.splitlines()[0], "{")
        self.assertEqual(text.splitlines()[1], '  "schema_version": 1,')

    def test_a_new_cell_and_block_row_show_up_in_both_lists(self):
        before = item1_inventory.render(str(self.root / "design"))
        (self.root / "design" / "dffr_fast.sch").write_text("X\n")
        (self.root / "design" / "dffr_fast.sym").write_text("X\n")
        self.write_netlist(NETLIST_SH.replace('  "beta"\n', '  "beta"\n  "dffr_fast alpha"\n'))
        inv = json.loads(item1_inventory.render(str(self.root / "design")))
        self.assertNotEqual(item1_inventory.render(str(self.root / "design")), before)
        self.assertEqual(inv["sources"][:3],
                         ["design/alpha.sch", "design/dffr_fast.sch", "design/zeta.sch"])
        self.assertIn("design/dffr_fast.sym", inv["sources"])
        self.assertEqual(inv["derived"][-1], derived("dffr_fast"))


class RefusedTree(unittest.TestCase):
    def broken_tree(self, netlist_sh):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        (d / "netlist.sh").write_text(netlist_sh)
        return d

    def test_a_netlist_sh_without_a_blocks_array_is_refused(self):
        d = self.broken_tree("# BLOCKS=( ... ) is only mentioned in this comment\nBLOCKS=()\n)\n")
        with self.assertRaisesRegex(ValueError, r"design/netlist\.sh: BLOCKS=\( \.\.\. \) not found"):
            item1_inventory.tops(str(d))

    def test_an_unquoted_or_empty_blocks_row_is_refused(self):
        for row in ("zeta alpha", '""', 'zeta="alpha"'):
            with self.subTest(row=row):
                d = self.broken_tree(f"BLOCKS=(\n  {row}\n)\n")
                with self.assertRaisesRegex(ValueError, "BLOCKS row is not a quoted word list"):
                    item1_inventory.tops(str(d))

    def test_an_empty_blocks_array_is_refused(self):
        d = self.broken_tree("BLOCKS=(\n  # nothing exported yet\n)\n")
        with self.assertRaisesRegex(ValueError, "BLOCKS has no rows"):
            item1_inventory.tops(str(d))

    def test_main_fails_on_stderr_with_nothing_on_stdout_for_a_tree_it_cannot_read(self):
        trees = {
            "missing design/": os.path.join(ROOT, "no-such-design"),
            "unparseable BLOCKS": self.broken_tree("BLOCKS=(\n  unquoted row\n)\n"),
        }
        for name, tree in trees.items():
            with self.subTest(tree=name):
                out, err = io.StringIO(), io.StringIO()
                with mock.patch.object(item1_inventory, "DESIGN", str(tree)):
                    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                        self.assertEqual(item1_inventory.main(), 1)
                self.assertEqual(out.getvalue(), "")
                self.assertIn("item1_inventory.py:", err.getvalue())


if __name__ == "__main__":
    unittest.main()
