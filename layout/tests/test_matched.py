"""Unit tests for the matched-pair rule and the flat LVS references
(issue #366). Stdlib only: both modules import nothing beyond the standard
library, so this runs in CI without klayout, klt or the PDK.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flatref  # noqa: E402
from matched import (  # noqa: E402
    check_matched_routes, check_mirror_pair, check_matched_taps, check_tree_paths,
    mirror_transform, plan_tap_bus)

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


def _route(stubs, segs):
    return {"stubs": stubs, "segs": segs}


class MatchedRoutes(unittest.TestCase):
    """Routed geometry (PFD, #366): matched connections have equal wiring."""

    def pair(self, hi_dn=85.31 + 0.0):
        up = _route([("XED_UP.OUT", 0.95, -4.57, 1.4), ("XLU.S", 19.89, -11.07, 1.4)],
                    [(1.4, 0.95, 19.89)])
        dn = _route([("XED_DN.OUT", 104.25, -4.57, 1.4), ("XLD.S", hi_dn, -11.07, 1.4)],
                    [(1.4, hi_dn, 104.25)])
        return up, dn

    def test_equal_pair_passes(self):
        check_matched_routes(*self.pair(), "set_up", "set_dn")

    def test_lengthened_pair_fails(self):
        up, dn = self.pair(hi_dn=80.0)
        with self.assertRaises(AssertionError):
            check_matched_routes(up, dn, "set_up", "set_dn")

    def test_different_track_height_fails(self):
        up, dn = self.pair()
        dn["stubs"][0] = ("XED_DN.OUT", 104.25, -4.57, 2.1)
        with self.assertRaises(AssertionError):
            check_matched_routes(up, dn, "set_up", "set_dn")

    def reset(self, ld_x=84.71):
        return _route([("XR1.Y", 58.39, -8.27, 2.8), ("XLU.R", 20.49, -9.67, 3.5),
                       ("XLD.R", ld_x, -9.67, 3.5)],
                      [(2.8, 52.6, 58.39), (3.5, 20.49, ld_x)])

    def test_balanced_reset_tree_passes(self):
        check_tree_paths(self.reset(), 52.6, "XR1.Y")

    def test_lengthened_reset_branch_fails(self):
        with self.assertRaises(AssertionError):
            check_tree_paths(self.reset(ld_x=86.0), 52.6, "XR1.Y")

    def test_unbalanced_single_track_reset_fails(self):
        # the old routing: one track, XR1.Y at 50.70 between taps 20.49/58.39
        old = _route([("XR1.Y", 50.70, -8.27, 7.0), ("XLU.R", 20.49, -9.67, 7.0),
                      ("XLD.R", 58.39, -9.67, 7.0)], [(7.0, 20.49, 58.39)])
        with self.assertRaises(AssertionError):
            check_tree_paths(old, 50.70, "XR1.Y")


def _tap_route(run, verticals, vias):
    return {"run": run, "verticals": sorted(verticals), "vias": vias}


class MatchedTaps(unittest.TestCase):
    """The dll_top tap-bus rule (issue #416): T0..T8 carry the same metal."""

    def test_equal_taps_pass(self):
        check_matched_taps({"T0": _tap_route(1389.21, [136.8, 114.9, 107.1, 47.6, 36.9], 5),
                            "T4": _tap_route(1389.21, [114.9, 107.1, 136.8, 47.6, 36.9], 5),
                            "T8": _tap_route(1389.21, [136.8, 47.6, 107.1, 36.9, 114.9], 5)})

    def test_the_stream_before_the_fix_fails(self):
        # the issue's table: 0.6 um of Metal4 on seven taps, 1054 and 1389 on two
        before = {"T0": _tap_route(0.60, [91.80], 1), "T3": _tap_route(0.60, [99.30], 1),
                  "T4": _tap_route(1054.30, [101.80, 36.90], 2),
                  "T7": _tap_route(0.60, [109.30], 1),
                  "T8": _tap_route(1389.21, [111.80, 114.90, 47.60, 107.10], 4)}
        with self.assertRaises(AssertionError):
            check_matched_taps(before)

    def test_a_longer_run_fails(self):
        with self.assertRaisesRegex(AssertionError, "T8.*Metal4 run"):
            check_matched_taps({"T0": _tap_route(0.60, [91.80], 1),
                                "T8": _tap_route(1389.21, [91.80], 1)})

    def test_an_extra_vertical_fails(self):
        with self.assertRaisesRegex(AssertionError, "T8.*Metal3"):
            check_matched_taps({"T0": _tap_route(0.60, [91.80], 1),
                                "T8": _tap_route(0.60, [91.80, 36.90], 2)})

    def test_a_longer_vertical_fails(self):
        with self.assertRaisesRegex(AssertionError, "T1.*Metal3"):
            check_matched_taps({"T0": _tap_route(0.60, [91.80], 1),
                                "T1": _tap_route(0.60, [94.30], 1)})

    def test_the_same_total_in_another_split_fails(self):
        # 128.7 um in one riser is not 91.8 + 36.9 in two: the via count differs too
        with self.assertRaises(AssertionError):
            check_matched_taps({"T0": _tap_route(0.60, [128.70], 1),
                                "T8": _tap_route(0.60, [91.80, 36.90], 2)})

    def test_another_via_count_fails(self):
        with self.assertRaisesRegex(AssertionError, "T8.*Via3 cuts"):
            check_matched_taps({"T0": _tap_route(0.60, [91.80], 1),
                                "T8": _tap_route(0.60, [91.80], 5)})


class TapBusPlan(unittest.TestCase):
    """The constructive half of the tap-bus rule: every tap carries every
    drop at the drop's offset from its owner's main riser."""

    TAPS = ("T0", "T1", "T2")
    COLUMNS = {"T0": 0.0, "T1": 10.0, "T2": 20.0}      # main risers
    TRACKS = {"T0": 100.0, "T1": 102.0, "T2": 104.0}   # channel tracks
    DROPS = [("T2", 50.0, 30.0), ("T1", 15.0, 5.0)]    # (owner, x, length)

    def plan(self, drops=None):
        return plan_tap_bus(self.TAPS, self.COLUMNS, self.TRACKS,
                            self.DROPS if drops is None else drops)

    def test_every_tap_carries_every_drop_length(self):
        _run, dummies = self.plan()
        for tap in self.TAPS:
            real = [length for owner, _x, length in self.DROPS if owner == tap]
            copied = [round(top - bottom, 6) for _x, bottom, top in dummies[tap]]
            self.assertEqual(sorted(real + copied), [5.0, 30.0], tap)

    def test_a_copy_sits_where_its_owner_drop_does(self):
        _run, dummies = self.plan()
        # T2's 30 um drop is 30 um right of T2's riser; T0's copy is 30 um right of T0's
        self.assertEqual([(round(x, 6), round(b, 6), round(t, 6)) for x, b, t in dummies["T0"]],
                         [(30.0, 70.3, 100.3), (5.0, 95.3, 100.3)])
        self.assertEqual([(round(x, 6), round(b, 6), round(t, 6)) for x, b, t in dummies["T1"]],
                         [(40.0, 72.3, 102.3)])
        self.assertEqual([(round(x, 6), round(b, 6), round(t, 6)) for x, b, t in dummies["T2"]],
                         [(25.0, 99.3, 104.3)])

    def test_the_run_covers_the_farthest_drop_on_every_tap(self):
        self.assertEqual(self.plan()[0], 30.6)

    def test_no_drop_needs_no_copy(self):
        run, dummies = self.plan([])
        self.assertEqual(run, 0.6)
        self.assertEqual(dummies, {tap: [] for tap in self.TAPS})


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

    def test_pin_connectivity_is_case_insensitive(self):
        # SPICE node names are case-insensitive: a lower-case use of a formal
        # pin must resolve to the caller's net at every level.
        lower = NETLIST.replace("XMP Y A VDD VDD", "XMP Y a VDD VDD")
        self.assertEqual(flatref.flatten(lower, "top"), flatref.flatten(NETLIST, "top"))
        lower = NETLIST.replace("XMP1 Y A1 VDD", "XMP1 Y a1 VDD")
        self.assertEqual(flatref.flatten(lower, "top"), flatref.flatten(NETLIST, "top"))

    def test_internal_node_spelling_is_one_net(self):
        mixed = NETLIST.replace("XMN2 mid A2", "XMN2 MID A2")
        flat = flatref.flatten(mixed, "top")
        self.assertIn("XMN2.X3 X3.mid Y VSS", flat)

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
