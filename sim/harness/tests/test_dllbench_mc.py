"""sim/mc-spacing build: per-corner Monte Carlo requests and their negative controls (issue #173).

    python3 -I -m unittest discover -s sim/harness/tests -p test_dllbench_mc.py

Nothing here simulates.
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import dllbench  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


class McSpacingBuild(unittest.TestCase):
    def test_requests_and_controls(self):
        bench = os.path.join(ROOT, "sim", "mc-spacing")
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "o")
            dllbench.build(bench, out, os.path.join(bench, "dut.json"), 1e9, 0.02, 5, "/osdi")
            files = sorted(os.listdir(os.path.join(out, "requests")))
            self.assertEqual(files, [f"f100_{c}{s}.request.json" for c in ("ff", "ss", "tt") for s in ("", "_ctl")])
            for f in files:
                req = json.load(open(os.path.join(out, "requests", f)))
                ctl = f.endswith("_ctl.request.json")
                proc = req["corners"]["process"][0]["name"]
                self.assertEqual(proc.endswith("_mismatch"), not ctl, f)
                self.assertEqual(req["monte_carlo"]["n"], 2 if ctl else 32)
                self.assertEqual(req["monte_carlo"]["seed"], 20261210)
                self.assertEqual(len(req["corners"]["process"]), 1)
                self.assertFalse([m for m in req["measurements"] if "limits" in m or "max" in m], "MC bench grades no limit")
            manifest = json.load(open(os.path.join(out, "manifest.json")))
            self.assertEqual(manifest["dut_netlists"][0]["file"], "layout/dll_top/extract/dll_top.pex.spice")
            self.assertEqual(sum(r["control"] for r in manifest["requests"]), 3)


if __name__ == "__main__":
    unittest.main()
