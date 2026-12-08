"""supervisor block (issue #379): the committed stream labels exactly the
pins of its subckt, and the XMRST pull-up's well reaches the VDD rail through
a drawn n+ tie. Skipped where klayout is not installed (the rest of this
directory is stdlib-only).
"""
import re
import sys
import unittest
from pathlib import Path

try:
    import klayout.db as kdb
except ImportError:  # pragma: no cover
    kdb = None

LAYOUT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAYOUT))
GDS = LAYOUT / "supervisor" / "supervisor.gds"
NETLIST = LAYOUT.parent / "design" / "netlist" / "supervisor.spice"
ACTIV, NSD, NWELL, M1, VIA1, M2, M2_TEXT = (1, 0), (7, 0), (31, 0), (8, 0), (19, 0), (10, 0), (10, 25)


def subckt_pins(text, name):
    for line in text.splitlines():
        m = re.match(r"\.subckt\s+%s\s+(.*)$" % re.escape(name), line, re.I)
        if m:
            return m.group(1).split()
    raise AssertionError(f"{name} not in the netlist")


@unittest.skipIf(kdb is None, "klayout not installed")
class Supervisor(unittest.TestCase):
    def setUp(self):
        self.ly = kdb.Layout()
        self.ly.read(str(GDS))
        self.top = self.ly.top_cell()
        self.assertEqual(self.top.name, "supervisor")

    def reg(self, layer):
        return kdb.Region(self.top.begin_shapes_rec(self.ly.layer(*layer))).merged()

    def labels(self):
        m2 = self.reg(M2)
        out = {}
        for it in self.top.begin_shapes_rec(self.ly.layer(*M2_TEXT)).each():
            s = it.shape()
            if not s.is_text():
                continue
            pos = s.text.transformed(it.trans()).position()
            self.assertTrue(any(p.bbox().contains(pos) for p in m2.each()),
                            f"label {s.text.string} is not on Metal2")
            out.setdefault(str(s.text.string), []).append(pos)
        return out

    def test_labels_are_exactly_the_subckt_pins(self):
        labels = self.labels()
        self.assertEqual(sorted(labels), sorted(subckt_pins(NETLIST.read_text(), "supervisor")))
        self.assertTrue(all(len(v) == 1 for v in labels.values()), "a pin is labelled twice")

    def test_xmrst_well_tie_reaches_the_vdd_rail(self):
        # XMRST is the one 20 um tall Activ island; its NWell must hold an n+
        # island whose Metal1 pad carries a Via1 onto the VDD rail.
        activ = kdb.Region([p for p in self.reg(ACTIV).each()
                            if abs(p.bbox().height() * self.ly.dbu - 20.0) < 0.01])
        self.assertEqual(activ.count(), 1, "XMRST activ island not found exactly once")
        well = self.reg(NWELL).interacting(activ)
        ties = self.reg(NSD) & well
        self.assertEqual(ties.count(), 1, "XMRST well tie island not found exactly once")
        pad = self.reg(M1).interacting(ties)
        pos = self.labels()["VDD"][0]
        rail = kdb.Region([p for p in self.reg(M2).each() if p.bbox().contains(pos)])
        vias = self.reg(VIA1).inside(pad) & self.reg(VIA1).inside(rail)
        self.assertFalse(vias.is_empty(), "the XMRST well tie has no via onto the VDD rail")

    def test_check_column_fires_on_a_riser_crossing_the_cells_metal1(self):
        # The guard compares a child-frame band with block-frame Metal1; a
        # frame mix-up made it pass every column. x=9.0 crosses rail_cmp's own
        # Metal1 over the riser window and must raise; the committed risers
        # must pass.
        from common import Block
        blk = Block("probe", ["VDD", "VSS"], str(LAYOUT / "supervisor"))
        inst = blk.child(str(LAYOUT / "rail_cmp" / "rail_cmp.gds"), "rail_cmp",
                         "XRAIL", 0.0, dy=-40.1, risers={})
        window = (13.85, 39.8)
        with self.assertRaises(AssertionError):
            blk.check_column(inst, 9.0, *window)
        for x in (35.0, 142.1, 142.7):
            blk.check_column(inst, x, *window)


if __name__ == "__main__":
    unittest.main()
