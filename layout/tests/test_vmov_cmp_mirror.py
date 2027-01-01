"""The drawn-stream half of the matched-pair rule for a hand-planned Cell
(issue #405): Cell.check_mirror_pair compares every layer's shapes in one
instance's bbox with the other's after mirroring, not only the transforms.
Needs klayout; skipped where it is not installed.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from matched import DBU, U, check_mirror_pair  # noqa: E402

try:
    import klayout.db as kdb
    from common import Cell, check_mirrored_windows
except ImportError:  # pragma: no cover
    kdb = None

GDS = Path(__file__).resolve().parent.parent / "vmov_cmp" / "vmov_cmp.gds"

AXIS = 10.0
METAL1 = (8, 0)


def pair(extra=None):
    """Two mirrored copies of a one-shape child about x = AXIS um; `extra`
    is a (layer, box) added to the right-hand copy's window only."""
    c = Cell("pair_top")
    half = c.ly.create_cell("half")
    half.shapes(c.ly.layer(*METAL1)).insert(kdb.Box(U(1), U(0), U(3), U(1)))
    a = kdb.CellInstArray(half.cell_index(), kdb.Trans(kdb.Trans.R0, 0, 0))
    b = kdb.CellInstArray(half.cell_index(),
                          kdb.Trans(kdb.Trans.M90, U(2 * AXIS), 0))
    c.top.insert(a)
    c.top.insert(b)
    if extra:
        layer, box = extra
        c.top.shapes(c.ly.layer(*layer)).insert(kdb.Box(*(U(v) for v in box)))
    return c, a, b


@unittest.skipIf(kdb is None, "klayout not installed")
class DrawnMirrorPair(unittest.TestCase):
    def test_real_pair_passes(self):
        c, a, b = pair()
        c.check_mirror_pair(a, b, AXIS)

    def test_extra_shape_in_one_half_names_the_layer(self):
        c, a, b = pair(extra=((19, 0), (17, 0, 18, 1)))   # Via1 in b's window
        with self.assertRaisesRegex(AssertionError, "layer 19/0"):
            c.check_mirror_pair(a, b, AXIS)

    def test_wrong_axis_fails(self):
        c, a, b = pair()
        with self.assertRaises(AssertionError):
            c.check_mirror_pair(a, b, AXIS + 1.0)


@unittest.skipIf(kdb is None, "klayout not installed")
class CommittedSensorHalves(unittest.TestCase):
    """The committed sensor, not the generator: halves A and B are one cell
    placed as mirror images, and every layer drawn inside the two windows
    (the halves and the top-level wiring that crosses them) mirrors too."""

    def setUp(self):
        self.ly = kdb.Layout()
        self.ly.read(str(GDS))
        self.top = self.ly.top_cell()
        halves = [i for i in self.top.each_inst() if i.cell.name == "vm_half"]
        self.assertEqual(len(halves), 2)
        self.a, self.b = sorted(halves, key=lambda i: i.trans.is_mirror())
        self.axis = (self.a.trans.disp.x + self.b.trans.disp.x) / 2 * DBU

    def placed(self, inst):
        t = inst.trans
        return inst.cell.name, (t.is_mirror(), t.disp.x, t.disp.y)

    def test_one_cell_mirrored_about_one_axis(self):
        self.assertEqual(self.a.trans, kdb.Trans(kdb.Trans.R0, self.a.trans.disp))
        self.assertEqual(self.b.trans, kdb.Trans(kdb.Trans.M90, U(2 * self.axis), 0))
        check_mirror_pair(self.placed(self.a), self.placed(self.b), self.axis)

    def test_drawn_windows_mirror(self):
        check_mirrored_windows(self.ly, self.top, self.a.bbox(), self.b.bbox(),
                               self.axis, "{layer} differs between the halves")

    def test_a_shape_in_one_window_is_caught(self):
        box = self.b.bbox()
        self.top.shapes(self.ly.layer(19, 0)).insert(
            kdb.Box(box.left + 100, box.bottom + 100, box.left + 290, box.bottom + 290))
        with self.assertRaisesRegex(AssertionError, "layer 19/0"):
            check_mirrored_windows(self.ly, self.top, self.a.bbox(), self.b.bbox(),
                                   self.axis, "{layer} differs between the halves")


if __name__ == "__main__":
    unittest.main()
