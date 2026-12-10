"""cp block (issue #190): every Metal2 label of the committed stream lies
inside a Metal2 shape. A label on no metal lands on no net: while `DN` sat
8.5 um past the end of its track, `klt lvs` still reported `match` and only
its net_correspondence showed the layout net anonymous (issue #415). The
stream carries ten labels: the nine pins of the subckt and `UPB` (XIUP's
output). Skipped where klayout is not installed (the rest of this directory is
stdlib-only).
"""
import re
import unittest
from pathlib import Path

try:
    import klayout.db as kdb
except ImportError:  # pragma: no cover
    kdb = None

LAYOUT = Path(__file__).resolve().parent.parent
GDS = LAYOUT / "cp" / "cp.gds"
NETLIST = LAYOUT.parent / "design" / "netlist" / "cp.spice"
M2, M2_TEXT = (10, 0), (10, 25)
INTERNAL = ["UPB"]


def subckt_pins(text, name):
    for line in text.splitlines():
        m = re.match(r"\.subckt\s+%s\s+(.*)$" % re.escape(name), line, re.I)
        if m:
            return m.group(1).split()
    raise AssertionError(f"{name} not in the netlist")


@unittest.skipIf(kdb is None, "klayout not installed")
class Cp(unittest.TestCase):
    def setUp(self):
        self.ly = kdb.Layout()
        self.ly.read(str(GDS))
        self.top = self.ly.top_cell()
        self.assertEqual(self.top.name, "cp")

    def labels(self):
        """{text: [position]} of every Metal2 label, each asserted to lie
        inside a Metal2 polygon: the exact containment test, where a polygon's
        bounding box would also take a point beside a non-rectangular run."""
        m2 = kdb.Region(self.top.begin_shapes_rec(self.ly.layer(*M2))).merged()
        out = {}
        for it in self.top.begin_shapes_rec(self.ly.layer(*M2_TEXT)).each():
            s = it.shape()
            if not s.is_text():
                continue
            pos = s.text.transformed(it.trans()).position()
            self.assertTrue(
                any(p.inside(pos) for p in m2.each()),
                f"label {s.text.string} at ({pos.x * self.ly.dbu:g}, "
                f"{pos.y * self.ly.dbu:g}) um is not on Metal2")
            out.setdefault(str(s.text.string), []).append(pos)
        return out

    def test_every_label_lies_on_metal2(self):
        labels = self.labels()
        self.assertEqual(sorted(labels), sorted(subckt_pins(NETLIST.read_text(), "cp") + INTERNAL))
        self.assertTrue(all(len(v) == 1 for v in labels.values()), "a net is labelled twice")


if __name__ == "__main__":
    unittest.main()
