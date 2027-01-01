"""sim/mc-spacing build: per-corner Monte Carlo requests and their negative controls (issue #173).

    python3 -I -m unittest discover -s sim/harness/tests -p test_dllbench_mc.py

Nothing here simulates.
"""
import hashlib
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import dllbench  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
BENCH = os.path.join(ROOT, "sim", "mc-spacing")
DUT = os.path.join(BENCH, "dut.json")


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


class McSpacingBuild(unittest.TestCase):
    def test_requests_and_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "o")
            dllbench.build(BENCH, out, DUT, 1e9, 0.02, 5, "/osdi")
            files = sorted(os.listdir(os.path.join(out, "requests")))
            self.assertEqual(files, [f"f100_{c}{s}.request.json" for c in ("ff", "ss", "tt") for s in ("", "_ctl")])
            for f in files:
                req = load(os.path.join(out, "requests", f))
                ctl = f.endswith("_ctl.request.json")
                proc = req["corners"]["process"][0]["name"]
                self.assertEqual(proc.endswith("_mismatch"), not ctl, f)
                self.assertEqual(req["monte_carlo"]["n"], 2 if ctl else 32)
                self.assertEqual(req["monte_carlo"]["seed"], 20261210)
                self.assertEqual(len(req["corners"]["process"]), 1)
                self.assertEqual(req["netlist_source"], "extracted", f)
                self.assertFalse([m for m in req["measurements"] if "limits" in m or "max" in m], "MC bench grades no limit")
            manifest = load(os.path.join(out, "manifest.json"))
            self.assertEqual(manifest["dut_netlists"][0]["file"], "layout/dll_top/extract/dll_top.pex.spice")
            self.assertEqual(sum(r["control"] for r in manifest["requests"]), 3)
            self.assertEqual(manifest["dut_extracted_from"], load(DUT)["extracted_from"])


class RunnerOverrides(unittest.TestCase):
    """The corner set and the draw count are the runner's choice within the fleet budget."""

    def build(self, *args):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = os.path.join(tmp.name, "o")
        rc = dllbench.main(["build", BENCH, out, "--dut", DUT, "--osdi-dir", "/osdi", *args])
        self.assertEqual(rc, 0)
        return out, load(os.path.join(out, "manifest.json"))

    def test_a_one_draw_probe_of_named_corners_has_no_control(self):
        out, manifest = self.build("--mc-n", "1", "--mc-corners", "tt,ff", "--mc-no-control")
        self.assertEqual([r["tag"] for r in manifest["requests"]], ["f100_tt", "f100_ff"])
        self.assertEqual([r["control"] for r in manifest["requests"]], [False, False])
        self.assertEqual(manifest["requests"][0]["mc"]["n"], 1)
        self.assertNotIn("control_n", manifest["requests"][0]["mc"])
        self.assertEqual({c["tag"] for c in manifest["requests"][0]["mc"]["corners"]}, {"tt", "ff"})
        for r in manifest["requests"]:
            req = load(os.path.join(out, "requests", f"{r['tag']}.request.json"))
            self.assertEqual(req["monte_carlo"]["n"], 1)
            self.assertEqual(req["monte_carlo"]["seed"], 20261210)
            self.assertEqual(req["corners"]["process"][0]["name"], f"mos_{r['tag'].split('_')[1]}_mismatch")
        staged = b""
        for src in manifest["dut_netlists"]:
            with open(os.path.join(ROOT, *src["file"].split("/")), "rb") as fh:
                staged += fh.read()
        with open(os.path.join(out, "decks", "dut", "dll_top_pex.spice"), "rb") as fh:
            self.assertEqual(fh.read(), staged)

    def test_the_draw_count_alone_keeps_every_corner_and_its_control(self):
        _, manifest = self.build("--mc-n", "8")
        self.assertEqual([r["tag"] for r in manifest["requests"]],
                         ["f100_ss", "f100_ss_ctl", "f100_tt", "f100_tt_ctl", "f100_ff", "f100_ff_ctl"])
        self.assertEqual([r["mc"]["n"] for r in manifest["requests"]], [8] * 6)
        self.assertEqual([r["mc"]["control_n"] for r in manifest["requests"]], [2] * 6)

    def test_an_unknown_corner_is_refused_before_anything_is_built(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "o")
            rc = dllbench.main(["build", BENCH, out, "--dut", DUT, "--osdi-dir", "/osdi", "--mc-corners", "sf"])
            self.assertEqual(rc, 2)
            self.assertFalse(os.path.exists(out))

    def test_overrides_need_a_bench_with_an_mc_block(self):
        with self.assertRaises(dllbench.BenchError):
            dllbench.mc_config(None, {"n": 1})
        with self.assertRaises(dllbench.BenchError):
            dllbench.mc_config({"corners": [{"tag": "tt"}]}, {"corners": ["xx"]})
        with self.assertRaises(dllbench.BenchError):
            dllbench.mc_config({"corners": [{"tag": "tt"}]}, {"corners": []})


class ExtractionIdentity(unittest.TestCase):
    def test_extracted_ports_follow_schematic_order(self):
        """The bench wrapper connects by position, while LVS anchors pins by name."""
        def ports(path):
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    fields = line.split()
                    if len(fields) >= 2 and fields[0].lower() == ".subckt" and fields[1] == "dll_top":
                        return fields[2:]
            self.fail(f"No dll_top subcircuit in {path}")

        schematic = os.path.join(ROOT, "design", "netlist", "dll_top.spice")
        extracted = os.path.join(BENCH, load(DUT)["netlist"][0])
        self.assertEqual(ports(extracted), ports(schematic))

    def test_the_descriptor_cites_the_committed_stream(self):
        """The netlist a run stages, the layout it was extracted from and the run record
        name one stream: a GDS change without a re-extraction fails here (#416)."""
        ex = load(DUT)["extracted_from"]
        with open(os.path.join(ROOT, ex["gds"]), "rb") as fh:
            self.assertEqual(hashlib.sha256(fh.read()).hexdigest(), ex["gds_sha256"])
        with open(os.path.join(ROOT, ex["run_record"]), encoding="utf-8") as fh:
            self.assertIn(ex["gds_sha256"], fh.read())


if __name__ == "__main__":
    unittest.main()
