"""The regular-array rule (issue #365): XC1..XC8 of the delay line are one
cell at one orientation one period apart, and the committed stream wires
every tap alike. The placement half (matched.check_regular_array) is
stdlib-only; the stream half needs klayout and reads the committed
delay_line.gds. Skipped where klayout is not installed.
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from matched import U, check_regular_array  # noqa: E402

try:
    import klayout.db as kdb
except ImportError:  # pragma: no cover
    kdb = None

LAYOUT = Path(__file__).resolve().parent.parent
NETLIST = LAYOUT.parent / "design" / "netlist" / "delay_line.spice"
ACTIV, GATPOLY, CONT = (1, 0), (5, 0), (6, 0)
M1, VIA1, M2, M2_TEXT = (8, 0), (19, 0), (10, 0), (10, 25)
TAPS = 8
PITCH = 23.94                      # width(delay_cell) + width(tap_buffer) + 2 x CHILD_GAP
XC1 = ("delay_cell", (False, 2500, -18240))   # R0, leaf bounds' left edge at x = 0


def array():
    """XC1..XC8 as Block places them: XC1, then one period right each."""
    cell, (mirror, dx, dy) = XC1
    return [(cell, (mirror, dx + k * U(PITCH), dy)) for k in range(TAPS)]


def reseat(cells, k, mirror=None, dx=None, dy=None, cell=None):
    """Member k with one of its placement terms changed."""
    name, (m, x, y) = cells[k]
    cells[k] = (name if cell is None else cell,
                (m if mirror is None else mirror, x if dx is None else dx,
                 y if dy is None else dy))
    return cells


class RegularArray(unittest.TestCase):
    """The placement rule, without klayout."""

    def test_regular_array_passes(self):
        check_regular_array(array(), PITCH)

    def test_mirrored_member_fails(self):
        with self.assertRaises(AssertionError):
            check_regular_array(reseat(array(), 3, mirror=True), PITCH)

    def test_member_off_its_line_fails(self):
        with self.assertRaises(AssertionError):
            check_regular_array(reseat(array(), 4, dy=-18239), PITCH)

    def test_member_one_dbu_off_fails(self):
        cells = array()
        dx = cells[7][1][1] + 1
        with self.assertRaises(AssertionError):
            check_regular_array(reseat(cells, 7, dx=dx), PITCH)

    def test_uneven_pitch_fails(self):
        cells = array()
        dx = XC1[1][1] + 4 * U(PITCH + 0.01)      # XC5 sits 10 nm further from XC4
        with self.assertRaises(AssertionError):
            check_regular_array(reseat(cells, 4, dx=dx), PITCH)

    def test_wrong_pitch_fails(self):
        with self.assertRaises(AssertionError):
            check_regular_array(array(), PITCH + 0.001)

    def test_redrawn_member_fails(self):
        with self.assertRaises(AssertionError):
            check_regular_array(reseat(array(), 5, cell="delay_cell_redrawn"), PITCH)


def subckt_pins(text, name):
    for line in text.splitlines():
        m = re.match(r"\.subckt\s+%s\s+(.*)$" % re.escape(name), line, re.I)
        if m:
            return m.group(1).split()
    raise AssertionError(f"{name} not in the netlist")


@unittest.skipIf(kdb is None, "klayout not installed")
class DelayLineStream(unittest.TestCase):
    """The rule on the committed stream: the eight instances, then every
    layer's shapes in each period's window."""

    def setUp(self):
        self.ly = kdb.Layout()
        self.ly.read(str(LAYOUT / "delay_line" / "delay_line.gds"))
        self.top = self.ly.top_cell()
        self.assertEqual(self.top.name, "delay_line")
        cells = [i for i in self.top.each_inst()
                 if self.ly.cell(i.cell_index).name == "delay_cell"]
        self.assertEqual(len(cells), TAPS + 1, "XC1..XC8 and XDUM")
        # XDUM is the ninth delay cell, rightmost, so XC1..XC8 are the first eight
        self.insts = sorted(cells, key=lambda i: i.trans.disp.x)[:TAPS]

    def reg(self, layer, cell=None):
        src = self.top if cell is None else cell
        return kdb.Region(src.begin_shapes_rec(self.ly.layer(*layer))).merged()

    def placements(self):
        return [(i.cell_index, (i.trans.is_mirror(), i.trans.disp.x, i.trans.disp.y))
                for i in self.insts]

    def windows(self):
        """One period per member, starting half a gap before the cell (the
        generator's own window) and spanning the block's Metal2 height."""
        from common import CHILD_GAP
        leaf = self.ly.cell(self.insts[0].cell_index)
        leaf_x0 = self.reg(M2, leaf).bbox().left
        bb = self.reg(M2).bbox()
        return [kdb.Box(i.trans.disp.x + leaf_x0 - U(CHILD_GAP / 2), bb.bottom - 1000,
                        i.trans.disp.x + leaf_x0 - U(CHILD_GAP / 2) + U(PITCH), bb.top + 1000)
                for i in self.insts]

    def test_committed_array_is_regular(self):
        from common import check_translated_windows
        check_regular_array(self.placements(), PITCH)
        check_translated_windows(self.ly, self.top, self.windows())

    def test_every_period_is_wired_alike(self):
        # The stage-to-stage nets, the tap outputs and the two bias buses
        # each sit on one track: the stubs of nine taps land on four track
        # heights above the row, the same four in every period.
        from common import check_translated_windows
        vias = self.reg(VIA1)
        heights = {p.bbox().center().y for p in vias.each() if p.bbox().center().y > 0}
        self.assertEqual(len(heights), 4, "expected four track heights above the row")
        for w, inst in zip(self.windows(), self.insts):
            inside = {p.bbox().center().y for p in vias.inside(w).each()
                      if p.bbox().center().y > 0}
            self.assertEqual(inside, heights, f"tap at {inst.trans.disp.x} dbu")
        check_translated_windows(self.ly, self.top, self.windows())

    def test_moved_member_fails_both_halves(self):
        from common import check_translated_windows
        windows = self.windows()
        self.insts[-1].transform(kdb.Trans(kdb.Trans.R0, 1, 0))   # one dbu right
        with self.assertRaises(AssertionError):
            check_regular_array(self.placements(), PITCH)
        with self.assertRaises(AssertionError):
            check_translated_windows(self.ly, self.top, windows)

    def test_rotated_member_fails(self):
        self.insts[-1].transform(kdb.Trans(kdb.Trans.R90, 0, 0))
        with self.assertRaises(AssertionError):
            check_regular_array(self.placements(), PITCH)

    def test_redrawn_wiring_in_one_period_fails(self):
        from common import check_translated_windows
        windows = self.windows()
        w = windows[-1]
        self.top.shapes(self.ly.layer(*M1)).insert(kdb.Box(w.right - 2000, w.bottom + 2000,
                                                           w.right - 1500, w.bottom + 2500))
        with self.assertRaises(AssertionError) as ctx:
            check_translated_windows(self.ly, self.top, windows)
        self.assertIn("window 7", str(ctx.exception))

    def test_labels_are_exactly_the_subckt_pins(self):
        m2 = self.reg(M2)
        labels = []
        for it in self.top.begin_shapes_rec(self.ly.layer(*M2_TEXT)).each():
            s = it.shape()
            if s.is_text():
                pos = s.text.transformed(it.trans()).position()
                self.assertTrue(any(p.bbox().contains(pos) for p in m2.each()),
                                f"label {s.text.string} is not on Metal2")
                labels.append(str(s.text.string))
        self.assertEqual(sorted(labels), sorted(subckt_pins(NETLIST.read_text(), "delay_line")))


@unittest.skipIf(kdb is None, "klayout not installed")
class NarrowUnit(unittest.TestCase):
    """The tap buffer's 0.25 um nfet is below klt gen's width floor and is
    drawn by hand with widened S/D heads: the channel under the gate is
    0.25 x 0.13 um, every contact keeps 0.07 um of enclosure and the heads
    stay clear of the gate."""

    def test_channel_is_the_schematic_width_under_the_gate(self):
        ly = kdb.Layout()
        ly.read(str(LAYOUT / "tap_buffer" / "tap_buffer.gds"))
        cell = ly.cell("tap_buffer_n0.25_0.13_x1")
        activ = self.reg(ly, cell, ACTIV)
        gate = self.reg(ly, cell, GATPOLY)
        channel = activ & gate
        self.assertEqual((channel.bbox().width(), channel.bbox().height()), (130, 250))
        for c in self.reg(ly, cell, CONT).each():
            enclosing = gate if gate.covering(c.bbox()).count() else activ
            self.assertTrue(enclosing.sized(-70).covering(c.bbox()).count() == 1,
                            "a contact lacks 0.07 um of enclosure")
        # the widened heads hang below the channel line and stay 0.07 um
        # clear of the gate (Gat.d)
        heads = activ & kdb.Region(kdb.Box(-10 ** 6, -10 ** 6, 10 ** 6, 0))
        self.assertEqual(heads.count(), 2, "expected two S/D heads")
        self.assertTrue(heads.sized(70).interacting(gate).is_empty())

    @staticmethod
    def reg(ly, cell, layer):
        return kdb.Region(cell.begin_shapes_rec(ly.layer(*layer))).merged()


if __name__ == "__main__":
    unittest.main()
