"""Unit tests for the matched-pair rule and the flat LVS references
(issue #366). Stdlib only: both modules import nothing beyond the standard
library, so this runs in CI without klayout, klt or the PDK.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flatref  # noqa: E402
from matched import check_mirror_pair, mirror_transform  # noqa: E402

AXIS = 48.755
UP = ("edgedet", (False, 95010, -10540))          # XED_UP: R0 at (95.01, -10.54)


class MirrorTransform(unittest.TestCase):
    def test_mirror_maps_both_orientations(self):
        self.assertEqual(mirror_transform((False, 1000, -7), 10.0), (True, 19000, -7))
        self.assertEqual(mirror_transform((True, 19000, -7), 10.0), (False, 1000, -7))

    def test_mirror_is_an_involution(self):
        t = (False, 12345, 6789)
        self.assertEqual(mirror_transform(mirror_transform(t, 3.333), 3.333), t)


class MatchedPair(unittest.TestCase):
    """The PFD rule: XED_UP/XED_DN (and XLU/XLD) are one cell, mirrored."""

    def test_mirrored_pair_passes(self):
        check_mirror_pair(UP, (UP[0], mirror_transform(UP[1], AXIS)), AXIS)

    def test_offset_partner_fails(self):
        # a deliberately offset XED_DN: one dbu to the right of its place
        dx, dy = mirror_transform(UP[1], AXIS)[1:]
        with self.assertRaises(AssertionError):
            check_mirror_pair(UP, ("edgedet", (True, dx + 1, dy)), AXIS)

    def test_unmirrored_partner_fails(self):
        with self.assertRaises(AssertionError):
            check_mirror_pair(UP, ("edgedet", (False, 95010, -10540)), AXIS)

    def test_shifted_partner_fails(self):
        dx, dy = mirror_transform(UP[1], AXIS)[1:]
        with self.assertRaises(AssertionError):
            check_mirror_pair(UP, ("edgedet", (True, dx, dy + 100)), AXIS)

    def test_other_cell_fails(self):
        # same transform, but a redrawn copy is not "the same cell geometry"
        with self.assertRaises(AssertionError):
            check_mirror_pair(UP, ("edgedet_redrawn", mirror_transform(UP[1], AXIS)), AXIS)

    def test_wrong_axis_fails(self):
        dn = (UP[0], mirror_transform(UP[1], AXIS))
        with self.assertRaises(AssertionError):
            check_mirror_pair(UP, dn, AXIS + 0.5)


NETLIST = """\n* header
.subckt top A Y VDD VSS
*.ipin A
X1 A n VDD VSS inv
X2 n Y VDD VSS inv
X3 A Y m VDD VSS nnd
.ends top

.subckt inv A Y VDD VSS
XMP Y A VDD VDD sg13_lv_pmos w=1u l=0.13u ng=1 m=1
XMN Y A VSS VSS sg13_lv_nmos w=0.5u l=0.13u ng=1 m=1
.ends inv
.subckt nnd A1 A2 Y VDD VSS
XMP1 Y A1 VDD VDD sg13_lv_pmos w=1u l=0.13u ng=1 m=1
XMN1 Y A1 mid VSS sg13_lv_nmos w=1u l=0.13u ng=1 m=1
XMN2 mid A2 VSS VSS sg13_lv_nmos w=1u l=0.13u ng=1 m=1
.ends nnd
"""


class FlatReference(unittest.TestCase):
    def test_inlines_every_subcircuit_once_with_instance_paths(self):
        self.assertEqual(
            flatref.flatten(NETLIST, "top").splitlines(),
            [
                ".subckt top A Y VDD VSS",
                # the top's own nets (n, m) keep their names; the inlined
                # cells' internal nodes carry their instance path
                "XMP.X1 n A VDD VDD sg13_lv_pmos w=1u l=0.13u ng=1 m=1",
                "XMN.X1 n A VSS VSS sg13_lv_nmos w=0.5u l=0.13u ng=1 m=1",
                "XMP.X2 Y n VDD VDD sg13_lv_pmos w=1u l=0.13u ng=1 m=1",
                "XMN.X2 Y n VSS VSS sg13_lv_nmos w=0.5u l=0.13u ng=1 m=1",
                "XMP1.X3 m A VDD VDD sg13_lv_pmos w=1u l=0.13u ng=1 m=1",
                "XMN1.X3 m A X3.mid VSS sg13_lv_nmos w=1u l=0.13u ng=1 m=1",
                "XMN2.X3 X3.mid Y VSS VSS sg13_lv_nmos w=1u l=0.13u ng=1 m=1",
                ".ends top",
            ])

    def test_a_nested_top_keeps_its_own_internal_net_names(self):
        flat = flatref.flatten(NETLIST, "nnd")
        self.assertIn("XMN1 Y A1 mid VSS sg13_lv_nmos w=1u l=0.13u ng=1 m=1", flat)
        self.assertTrue(flat.startswith(".subckt nnd A1 A2 Y VDD VSS\n"))

    def test_top_matches_case_insensitively_and_keeps_its_defined_spelling(self):
        self.assertTrue(flatref.flatten(NETLIST, "TOP").startswith(".subckt top A Y"))

    def test_is_a_pure_function_of_its_text(self):
        self.assertEqual(flatref.flatten(NETLIST, "top"), flatref.flatten(NETLIST, "top"))

    def test_render_names_the_source(self):
        text = flatref.render(NETLIST, "top", "design/netlist/x.spice")
        self.assertIn("design/netlist/x.spice", text.splitlines()[0])
        self.assertIn(".subckt top A Y VDD VSS", text)

    def test_unknown_top_raises(self):
        with self.assertRaises(ValueError):
            flatref.flatten(NETLIST, "nope")

    def test_wrong_node_count_raises(self):
        bad = NETLIST.replace("X1 A n VDD VSS inv", "X1 A n VSS inv")
        with self.assertRaises(ValueError):
            flatref.flatten(bad, "top")

    def test_unterminated_subckt_raises(self):
        with self.assertRaises(ValueError):
            flatref.flatten(NETLIST.replace(".ends inv", ""), "top")


if __name__ == "__main__":
    unittest.main()
