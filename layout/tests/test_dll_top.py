"""dll_top assembly (issue #367): guards on the committed stream, using only
klayout (no PDK). The generator asserts the same invariants at build time, but
CI never runs layout/build.sh, so they are locked here too. Skipped where
klayout is not installed (the rest of this directory is stdlib-only).

The matched tap bus (issue #416) is checked on the same stream: T0..T8 share
Metal3 riser lengths, Metal4 run length and Via3 count. Decision 0024 names
the boundary for post-layout spacing.
"""
import sys
import unittest
from pathlib import Path

try:
    import klayout.db as kdb
except ImportError:  # pragma: no cover
    kdb = None

LAYOUT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAYOUT))
sys.path.insert(0, str(LAYOUT / "dll_top"))
GDS = LAYOUT / "dll_top" / "dll_top.gds"

M2, M3, M4, M5, TM1 = (10, 0), (30, 0), (50, 0), (67, 0), (126, 0)
VIA2, VIA3, VIA4, TVIA1 = (29, 0), (49, 0), (66, 0), (125, 0)
M4_TEXT = (50, 25)
TAPS = tuple("T%d" % k for k in range(9))   # delay_line.spice order: one per phase
# via layer -> (metal below, metal above)
STACK = {VIA2: (M2, M3), VIA3: (M3, M4), VIA4: (M4, M5), TVIA1: (M5, TM1)}


@unittest.skipIf(kdb is None, "klayout not installed")
class DllTop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import generate
        cls.gen = generate
        cls.ports, cls.insts = generate.parse_netlist(generate.NETLIST)
        cls.ly = kdb.Layout()
        cls.ly.read(str(GDS))
        cls.top = cls.ly.top_cell()

    def reg(self, layer):
        li = self.ly.find_layer(*layer)
        if li is None:
            return kdb.Region()
        return kdb.Region(self.top.begin_shapes_rec(li)).merged()

    def test_top_cell_and_instances_follow_the_netlist(self):
        self.assertEqual(self.top.name, "dll_top")
        placed = sorted(self.ly.cell(i.cell_index).name for i in self.top.each_inst())
        self.assertEqual(placed, sorted(sub for _n, sub, _c, _p in self.insts))
        self.assertEqual(len(placed), 8)

    def test_labels_are_exactly_the_netlist_ports(self):
        m4 = self.reg(M4)
        found = {}
        for it in self.top.begin_shapes_rec(self.ly.layer(*M4_TEXT)).each():
            s = it.shape()
            if s.is_text():
                pos = s.text.transformed(it.trans()).position()
                found.setdefault(str(s.text.string), []).append(pos)
        self.assertEqual(sorted(found), sorted(self.ports))
        for name, pts in found.items():
            self.assertEqual(len(pts), 1, f"{name} labelled more than once")
            self.assertTrue(any(p.bbox().contains(pts[0]) for p in m4.each()),
                            f"label {name} is not on Metal4")

    def test_every_via_is_enclosed_above_and_below(self):
        for via, (lo, hi) in STACK.items():
            v = self.reg(via)
            self.assertFalse(v.is_empty(), f"no {via} in the stream")
            for metal in (lo, hi):
                bad = v - self.reg(metal)
                self.assertTrue(bad.is_empty(),
                                f"{bad.count()} via {via} shapes not covered by {metal}")

    def test_no_extracted_open_or_short(self):
        """Extract connectivity over the routing stack: no two port labels
        land on one extracted net (no short between ports)."""
        l2n = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(
            self.ly, self.top, []))
        regs = {k: l2n.make_layer(self.ly.layer(*k), str(k))
                for k in (M2, VIA2, M3, VIA3, M4, VIA4, M5, TVIA1, TM1)}
        for k in regs:
            l2n.connect(regs[k])
        for via, (lo, hi) in STACK.items():
            l2n.connect(regs[lo], regs[via])
            l2n.connect(regs[via], regs[hi])
        l2n.extract_netlist()
        nl = l2n.netlist()
        circuit = nl.circuit_by_name("dll_top")
        self.assertIsNotNone(circuit)
        # Port labels on Metal4 name nets: no two distinct ports share a net.
        shapes = {}
        for it in self.top.begin_shapes_rec(self.ly.layer(*M4_TEXT)).each():
            s = it.shape()
            if s.is_text():
                pos = s.text.transformed(it.trans()).position()
                for p in self.reg(M4).each():
                    if p.bbox().contains(pos):
                        n = l2n.probe_net(regs[M4], pos)
                        shapes[str(s.text.string)] = n.cluster_id if n else None
        self.assertEqual(len(shapes), len(self.ports))
        ids = list(shapes.values())
        self.assertNotIn(None, ids)
        self.assertEqual(len(set(ids)), len(ids), f"two ports short together: {shapes}")

    def test_no_top_metal3_touches_a_child_metal3(self):
        """A riser that touched a child's Metal3 would short the net it
        carries into that child's; the generator refuses to draw one."""
        li = self.ly.layer(*M3)
        own = kdb.Region(self.top.shapes(li)).merged()
        kids = kdb.Region()
        for inst in self.top.each_inst():
            kids += kdb.Region(
                self.ly.cell(inst.cell_index).begin_shapes_rec(li)).transformed(inst.trans)
        bad = own.sized(1) & kids.merged()
        self.assertTrue(bad.is_empty(), f"{bad.count()} top Metal3 shapes touch a child's")


@unittest.skipIf(kdb is None, "klayout not installed")
class MatchedTapRoutes(unittest.TestCase):
    """The matched tap-bus rule (issue #416) on the committed stream: T0..T8
    carry the same top-level interconnect, so the fan-out of T4 and T8 to the
    supervisor, the PFD and the lock detector adds no load the other seven
    taps do not carry as dummy metal."""

    @classmethod
    def setUpClass(cls):
        import generate
        ly = kdb.Layout()
        ly.read(str(GDS))
        cls.routes = generate.tap_routes(ly.top_cell(), TAPS)

    def test_every_tap_carries_the_metal_of_the_fan_out_taps(self):
        from matched import check_matched_taps
        check_matched_taps(self.routes)

    def test_every_tap_bus_is_the_last_tap_moved(self):
        import generate
        generate.check_tap_copies(self.routes, TAPS)

    def test_a_lengthened_tap_fails_the_rule(self):
        from matched import check_matched_taps
        routes = {tap: dict(route) for tap, route in self.routes.items()}
        routes["T5"]["run"] += 2.5
        with self.assertRaisesRegex(AssertionError, "T5.*Metal4 run"):
            check_matched_taps(routes)


RECORD = LAYOUT.parent / "spec" / "decisions" / "0024-tap-bus-matched-grading-boundary.md"


class GradingBoundary(unittest.TestCase):
    """Decision 0024 names the boundary a post-layout spacing number is for
    (#416, for the Monte Carlo bench of #173): the dll_top ports, tap routes
    in, never the delay_line pins. Stdlib only."""

    def test_the_record_grades_spacing_at_the_dll_top_ports(self):
        text = RECORD.read_text(encoding="utf-8")
        self.assertRegex(
            text, r"(?m)^# 0024 — .*post-layout spacing is graded at the `dll_top` ports$")
        self.assertRegex(
            text,
            r"\*\*The `dll_top` ports `T0\.\.T8`\.\*\* A post-layout phase-spacing number")
        self.assertIn("It is not a number for the `delay_line` tap pins", text)
        self.assertIn("The bench #173 builds states this boundary next to its number", text)


@unittest.skipIf(kdb is None, "klayout not installed")
class PinSelection(unittest.TestCase):
    """Child.pin() accepts a track only when the label is on it or it is the
    only wide Metal2 at that y; otherwise it refuses."""

    def child(self, label_x, tracks):
        import generate
        c = generate.Child.__new__(generate.Child)
        c.name = "X"
        c.labels = {generate.M2_TEXT: {"P": (label_x, 1.0)}}
        r = kdb.Region()
        for lo, hi in tracks:
            r.insert(kdb.Box(generate.U(lo), generate.U(0.5), generate.U(hi), generate.U(1.5)))
        c.region = {generate.M2: r}
        return c

    def test_label_on_one_of_several_tracks(self):
        self.assertEqual(self.child(5.0, [(0, 2), (4, 6)]).pin("P")[:3], ("m2", 4.0, 6.0))

    def test_sole_candidate_off_track(self):
        self.assertEqual(self.child(16.0, [(0, 7.5)]).pin("P")[:3], ("m2", 0.0, 7.5))

    def test_off_track_with_several_candidates_refuses(self):
        with self.assertRaises(AssertionError):
            self.child(16.0, [(0, 2), (4, 6)]).pin("P")

    def test_no_track_refuses(self):
        with self.assertRaises(AssertionError):
            self.child(1.0, []).pin("P")


@unittest.skipIf(kdb is None, "klayout not installed")
class OneGridConversion(unittest.TestCase):
    """common and the top generator bind matched's DBU and U rather than
    define their own, so placement, the matched checks and the routing
    convert on one grid (issue #485)."""

    def test_common_and_generate_expose_matcheds_names(self):
        import common
        import generate
        import matched
        for mod in (common, generate):
            self.assertIs(mod.DBU, matched.DBU)
            self.assertIs(mod.U, matched.U)


if __name__ == "__main__":
    unittest.main()
