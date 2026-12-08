"""rail_cmp ladder taps (issue #376): each of the 23 joints of the 24-unit
rppd ladder lands on its own Metal2 track in the committed stream. Skipped
where klayout is not installed (the rest of this directory is stdlib-only).
"""
import unittest
from pathlib import Path

try:
    import klayout.db as kdb
except ImportError:  # pragma: no cover
    kdb = None

GDS = Path(__file__).resolve().parent.parent / "rail_cmp" / "rail_cmp.gds"
TAPS = ["refh"] + ["lad%d" % k for k in range(1, 22)] + ["refl"]


@unittest.skipIf(kdb is None, "klayout not installed")
class LadderTaps(unittest.TestCase):
    def test_every_tap_has_its_own_metal2_track(self):
        ly = kdb.Layout()
        ly.read(str(GDS))
        top = ly.top_cell()
        m2 = kdb.Region(top.begin_shapes_rec(ly.layer(10, 0))).merged()
        ys = {}
        for it in top.begin_shapes_rec(ly.layer(10, 25)).each():
            s = it.shape()
            if s.is_text() and str(s.text.string) in TAPS:
                pos = s.text.transformed(it.trans()).position()
                ys.setdefault(str(s.text.string), []).append(pos.y)
                self.assertTrue(
                    any(p.bbox().contains(pos) for p in m2.each()),
                    f"label {s.text.string} is not on Metal2")
        self.assertEqual(sorted(ys), sorted(TAPS))
        tracks = [ys[t][0] for t in TAPS]
        self.assertEqual(len(set(tracks)), 23, "two taps share a track y")


if __name__ == "__main__":
    unittest.main()
