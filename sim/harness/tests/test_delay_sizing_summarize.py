"""delay-sizing dead zone is the highest Vc with no edge, rail rows included.

`sim/delay-sizing/summarize.py` derives the dead zone `dz` in the same pass
that writes the tap table (`table()`, #267/#270): a row whose 16 tap delays are
incomplete (`steps()` -> None) emits `no edge / no value` and raises `dz` to
the highest such Vc. The derivation deliberately does not apply the
usable-window filter that `main_grid()` applies to the returned points
(`RAIL` from both rails), so a no-edge row inside the rail margin still
reports a dead zone, and because `rows()` runs once, a corner's diagnostics
land in `bad` exactly once each.

The committed runs have no no-edge row inside the rail margin, so the
envelopes are built in memory instead (`rows()`/`evidence.mvals()` shape).
Nothing here simulates.
"""
import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(os.path.dirname(HERE))
SUMMARIZE = os.path.join(SIM, "delay-sizing", "summarize.py")

_SPEC = importlib.util.spec_from_file_location("delay_sizing_summarize", SUMMARIZE)
summarize = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(summarize)

STEP = 12e-12
VDD = 1.5
TAG = "b_ss_1GHz"


def _corner(vc, blank=(), diags=0):
    """One corner at `vc` with all 16 tap delays; the names in `blank` are None."""
    m = {f"d{e}{k}": STEP * k for e in "rf" for k in range(1, 9)}
    m.update({n: None for n in blank})
    return {"corner_id": f"vc{vc:.2f}",
            "supply_v": {"VC": vc, "Vdd": VDD},
            "measurements": [{"name": n, "value": v} for n, v in sorted(m.items())],
            "diagnostics": [{"code": f"E{i}", "message": f"synthetic {i}"} for i in range(diags)]}


def _env(rows):
    """Envelope with one corner per `(Vc, blanked taps, diagnostics)` row."""
    return {"corners": [_corner(*r) for r in rows]}


class DelaySizingDeadZone(unittest.TestCase):
    def _table(self, rows):
        bad = []
        L, pts, dz = summarize.table(_env(rows), "a", bad, TAG)
        return L, pts, dz, bad

    def test_no_edge_inside_rail_margin_still_sets_dead_zone(self):
        for vc in (1.45, 0.05):
            with self.subTest(vc=vc):
                self.assertFalse(summarize.RAIL <= vc <= VDD - summarize.RAIL,
                                 "fixture row must sit outside the usable window")
                L, pts, dz, _ = self._table([(vc, ("dr1",), 0)])
                self.assertEqual(dz, vc)
                self.assertEqual(pts, [])
                self.assertTrue(L[2].startswith(f"| {vc:.2f} | no edge / no value |"), L[2])

    def test_dead_zone_is_highest_no_edge_vc_whatever_the_row_order(self):
        cases = [([(0.9, ("dr1",)), (0.3, ("dr1",)), (0.6, ("dr1",))], 0.9),
                 ([(0.3, ("df5",)), (0.9, ()), (0.6, ("dr8",))], 0.6)]
        for rows, want in cases:
            with self.subTest(rows=[r[0] for r in rows]):
                _, _, dz, _ = self._table(rows)
                self.assertEqual(dz, want)

    def test_all_edges_present_gives_no_dead_zone(self):
        L, pts, dz, _ = self._table([(0.3, ()), (0.6, ()), (0.9, ())])
        self.assertIsNone(dz)
        self.assertEqual([p[0] for p in pts], [0.3, 0.6, 0.9])
        self.assertFalse(any("no edge" in line for line in L))
        for p in pts:
            self.assertAlmostEqual(p[2], STEP)

    def test_single_missing_tap_marks_the_row(self):
        for tap in ("dr1", "dr8", "df1", "df5"):
            with self.subTest(tap=tap):
                L, pts, dz, _ = self._table([(0.6, (tap,))])
                self.assertEqual(dz, 0.6)
                self.assertEqual(pts, [])
                self.assertTrue(L[2].startswith("| 0.60 | no edge / no value |"), L[2])

    def test_diagnostics_are_appended_once_per_corner(self):
        L, pts, dz, bad = self._table([(0.3, (), 2), (0.6, ("dr2",), 3)])
        self.assertEqual(len(bad), 5)
        self.assertEqual(sum("vc0.30" in b for b in bad), 2)
        self.assertEqual(sum("vc0.60" in b for b in bad), 3)
        self.assertTrue(all(b.startswith(f"{TAG} ") for b in bad))
        self.assertEqual(dz, 0.6)


if __name__ == "__main__":
    unittest.main()
