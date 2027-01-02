"""sim/mc-spacing/delay_range.py: the open-loop delay-range deck and its record (issue #173).

    python3 -I -m unittest discover -s sim/harness/tests -p test_mc_spacing_delay_range.py

Nothing here simulates: the deck and the requests are built for real against the
bench's DUT descriptor, and every envelope is written from a table of delays.
"""
import hashlib
import importlib.util
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import dllbench  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
BENCH = os.path.join(ROOT, "sim", "mc-spacing")
CTL = os.path.join(ROOT, "sim", "dut", "dll_top.json")
_SPEC = importlib.util.spec_from_file_location("mc_spacing_delay_range", os.path.join(BENCH, "delay_range.py"))
dr = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(dr)

GDS_SHA = hashlib.sha256((Path(ROOT) / "layout/dll_top/dll_top.gds").read_bytes()).hexdigest()
LAWS = {"mos_tt": 1.6, "mos_ss": 3.5, "mos_ff": 0.8}   # T8 (ns) at VCTRL = VDD


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def dump(obj, path):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)


def build(processes=None):
    out = os.path.join(tempfile.mkdtemp(), "run")
    dr.build(out, os.path.join(BENCH, "dut.json"), CTL, "/osdi", processes)
    return out, load(os.path.join(out, "manifest.json"))


def deck_of(out, name="delay_range"):
    with open(os.path.join(out, "decks", name + ".spice"), encoding="utf-8") as fh:
        return fh.read()


def request_of(out, name="delay_range"):
    return load(os.path.join(out, "requests", name + ".request.json"))


def envelope(out, tag):
    """An envelope for built request `tag`: one corner per unit, T8 at VCTRL
    fraction f being LAWS[section] x (1 + 2 (1 - f)^2) ns, T0 and T4 a third
    and two thirds of it, the same at both edges."""
    corners = []
    for unit in request_of(out, tag)["corners"]["units"]:
        section, vdd, temp = unit["process"]["name"], unit["supply_v"]["Vdd"], unit["temperature_c"]
        frac = unit["supply_v"]["vc"] / vdd
        d8 = LAWS[section] * (1 + 2 * (1 - frac) ** 2) * 1e-9
        vals = {name: share * d8 for name, share in (("d0", 1 / 3), ("d4", 2 / 3), ("d8", 1), ("d8_b", 1))}
        corners.append({"corner_id": f"{section}/{vdd:g}V/{temp:g}C/vc{unit['supply_v']['vc']:g}", "process": section,
                        "supply_v": dict(unit["supply_v"]), "temperature_c": temp, "status": "pass", "runtime_s": 120.0,
                        "diagnostics": [],
                        "measurements": [{"name": n, "value": vals[n], "unit": "s", "status": "pass"} for n in sorted(vals)]})
    env = {"schema_version": 4, "status": "pass", "corner_count": len(corners), "passed": len(corners), "failed": 0,
           "errored": 0, "inconclusive": 0, "corners": corners, "measurements": [],
           "environment": {"engine": "ngspice", "engine_version": "47", "engine_host": "worker",
                           "backend": {"resolved": "batch", "source": "flag", "requested": "batch"},
                           "netlist_source": request_of(out, tag)["netlist_source"]}}
    dump(env, os.path.join(out, f"{tag}.envelope.json"))


def record(out):
    err = sys.stderr
    sys.stderr = open(os.devnull, "w")
    try:
        code = dr.summarize(out)
    finally:
        sys.stderr.close()
        sys.stderr = err
    with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
        return code, fh.read()


class Deck(unittest.TestCase):
    def test_one_dut_whose_vctrl_is_an_ideal_source(self):
        out, _ = build()
        deck = deck_of(out)
        self.assertEqual(len(re.findall(r"^Xdut ", deck, re.M)), 1)
        self.assertIn("Xdut vdd ref en " + " ".join(f"t{k}" for k in range(9)) + " lock vc dll_top_bench\n", deck)
        self.assertIn("Vc vc 0 1.2\n", deck)
        self.assertIn("Vdd vdd 0 1.2\n", deck)
        self.assertIn(".include dut/dll_top_pex.spice\n", deck)
        self.assertEqual(len(re.findall(r"^Cl\d t\d 0 20f$", deck, re.M)), 9)
        self.assertIn("Cll lock 0 20f\n", deck)
        for absent in ("Sic", "Bicg", "icv", "Xdut0"):
            self.assertNotIn(absent, deck)

    def test_the_schematic_control_is_built_beside_the_extracted_dut(self):
        out, manifest = build()
        self.assertIn(".include dut/dll_top.spice\n", deck_of(out, "delay_range_ctl"))
        self.assertEqual(request_of(out)["netlist_source"], "extracted")
        self.assertEqual(request_of(out, "delay_range_ctl")["netlist_source"], "schematic")
        self.assertEqual([r["tag"] for r in manifest["requests"]], ["delay_range", "delay_range_ctl"])
        self.assertEqual(manifest["dut_extracted_from"]["gds_sha256"], GDS_SHA)
        control = next(r for r in manifest["requests"] if r["control"])
        self.assertEqual((control["dut"], control["staged"]), ("dll_top", "dll_top.spice"))
        self.assertNotIn("dut_extracted_from", control)

    def test_each_control_voltage_is_its_own_unit(self):
        out, _ = build()
        req = request_of(out)
        units = req["corners"]["units"]
        self.assertEqual(len(units), 3 * len(dr.VC_FRAC))
        self.assertEqual([u["process"]["name"] for u in units], ["mos_tt"] * 7 + ["mos_ss"] * 7 + ["mos_ff"] * 7)
        self.assertEqual([u["supply_v"]["vc"] for u in units[:7]], [1.2, 1.08, 0.96, 0.84, 0.72, 0.6, 0.48])
        self.assertEqual([u["supply_v"]["Vdd"] for u in units[7:14]], [1.08] * 7)
        self.assertEqual([u["temperature_c"] for u in units], [27] * 7 + [125] * 7 + [-40] * 7)
        self.assertEqual([s["section"] if isinstance(s, dict) else s for s in units[0]["process"]["sections"]],
                         ["mos_tt", "res_typ", "cap_typ"])
        self.assertEqual(req["analysis"], {"kind": "tran", "args": "5e-12 1.2e-08 0 2e-11"})
        self.assertEqual(req["options"]["timeout_s"], dr.TIMEOUT_S)
        self.assertEqual(req["batch"], {"job_ceiling_check": "split"})
        self.assertEqual(req["netlist"], "../decks/delay_range.spice")
        by_name = {m["name"]: m for m in req["measurements"]}
        self.assertEqual(sorted(by_name), sorted([f"d{k}" for k in range(9)] + [f"d{k}_b" for k in range(9)]))
        self.assertTrue(all(m.get("optional") and "limits" not in m for m in req["measurements"]))
        self.assertEqual(by_name["d4"]["spice"], ".meas tran d4 trig v(refn) val=0.5 rise=4 targ v(n4) val=0.5 rise=4")
        self.assertEqual(by_name["d4_b"]["spice"], ".meas tran d4_b trig v(refn) val=0.5 rise=6 targ v(n4) val=0.5 rise=6")

    def test_a_named_subset_of_corners_keeps_its_whole_grid(self):
        out, _ = build(["mos_ff"])
        units = request_of(out)["corners"]["units"]
        self.assertEqual([u["process"]["name"] for u in units], ["mos_ff"] * 7)
        self.assertEqual([round(u["supply_v"]["vc"], 6) for u in units], [1.32, 1.188, 1.056, 0.924, 0.792, 0.66, 0.528])
        self.assertEqual(len(request_of(out, "delay_range_ctl")["corners"]["units"]), 7)
        for tag in ("delay_range", "delay_range_ctl"):
            envelope(out, tag)
        code, text = record(out)
        self.assertEqual(code, 0, text)
        with self.assertRaises(dllbench.BenchError):
            build(["mos_sf"])
        with self.assertRaises(dllbench.BenchError):
            build([])

    def test_an_existing_results_directory_is_refused(self):
        out, _ = build()
        with self.assertRaises(dllbench.BenchError):
            dr.build(out, os.path.join(BENCH, "dut.json"), CTL, "/osdi", None)

    def test_the_command_line_bench_dir_is_accepted_and_not_read(self):
        """run.sh and the published command pass BENCH_DIR: whatever it names, the files are build()'s."""
        out, _ = build()
        cli = os.path.join(tempfile.mkdtemp(), "run")
        self.assertEqual(dr.main(["build", "/no/such/bench", cli, os.path.join(BENCH, "dut.json"), CTL, "--osdi-dir", "/osdi"]), 0)
        files = sorted(str(f.relative_to(out)) for f in Path(out).rglob("*") if f.is_file())
        self.assertEqual(sorted(str(f.relative_to(cli)) for f in Path(cli).rglob("*") if f.is_file()), files)
        self.assertIn("manifest.json", files)
        for rel in files:
            self.assertEqual(Path(cli, rel).read_bytes(), Path(out, rel).read_bytes(), rel)


def coordinates(request):
    """(MOS section, temperature, VDD, VCTRL) of every unit, in the request's order."""
    return [(u["process"]["name"], u["temperature_c"], u["supply_v"]["Vdd"], u["supply_v"]["vc"])
            for u in request["corners"]["units"]]


class OneSelection(unittest.TestCase):
    """The extraction and its schematic control expand one selection of corners (issue #561).

    The builder reopened sim/corners.json for each DUT. With the reduced set
    narrowing from three corners to one between the two, it wrote 21 extracted
    units beside 7 control units, and the record, which checks each envelope
    against its own request, reported no problem. Both requests now expand the
    rows of one read.
    """

    def scratch(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return tmp.name

    def test_a_corner_file_rewritten_between_the_two_duts_changes_neither_grid(self):
        # A copy of the corner file stands in for sim/corners.json, and is cut
        # to its first corner as soon as the extracted request is on disk.
        tmp = self.scratch()
        corner_file = os.path.join(tmp, "corners.json")
        spec = load(os.path.join(ROOT, "sim", "corners.json"))
        dump(spec, corner_file)
        reads, real_read, real_write = [], dr.gridspec.load_reduced_set, dr.gridspec.write_request

        def counted(path):
            reads.append(path)
            return real_read(path)

        def narrowing(req, path):
            real_write(req, path)
            if path.endswith(os.path.join("requests", "delay_range.request.json")):
                spec["reduced_set"]["corners"] = spec["reduced_set"]["corners"][:1]
                dump(spec, corner_file)

        out = os.path.join(tmp, "run")
        with mock.patch.object(dr.dllbench, "SIM", tmp), \
                mock.patch.object(dr.gridspec, "load_reduced_set", counted), \
                mock.patch.object(dr.gridspec, "write_request", narrowing):
            dr.build(BENCH, out, os.path.join(BENCH, "dut.json"), CTL, "/osdi")
        self.assertEqual(len(load(corner_file)["reduced_set"]["corners"]), 1)   # the file did change during the build
        extracted, control = coordinates(request_of(out)), coordinates(request_of(out, "delay_range_ctl"))
        self.assertEqual([c[:3] for c in extracted],
                         [("mos_tt", 27, 1.2)] * 7 + [("mos_ss", 125, 1.08)] * 7 + [("mos_ff", -40, 1.32)] * 7)
        self.assertEqual(len(control), len(extracted))
        self.assertEqual(control, extracted)
        manifest = load(os.path.join(out, "manifest.json"))
        self.assertEqual([r["processes"] for r in manifest["requests"]], [["mos_tt", "mos_ss", "mos_ff"]] * 2)
        self.assertEqual(reads, [corner_file])

    def test_each_request_keeps_its_own_dut_s_passive_sections(self):
        # The committed descriptors name the same two sections, so the control
        # here is a copy that names one: the rows are shared, the sections are not.
        tmp = self.scratch()
        ctl = load(CTL)
        ctl["netlist"] = [os.path.join(os.path.dirname(CTL), n) for n in ctl["netlist"]]
        ctl["sections"] = ctl["sections"][:1]
        dump(ctl, os.path.join(tmp, "ctl.json"))
        out = os.path.join(tmp, "run")
        dr.build(BENCH, out, os.path.join(BENCH, "dut.json"), os.path.join(tmp, "ctl.json"), "/osdi")
        extracted, control = request_of(out), request_of(out, "delay_range_ctl")
        self.assertEqual(coordinates(control), coordinates(extracted))
        for req, passives in ((extracted, ["res_typ", "cap_typ"]), (control, ["res_typ"])):
            for u in req["corners"]["units"]:
                self.assertEqual([s["section"] if isinstance(s, dict) else s for s in u["process"]["sections"]],
                                 [u["process"]["name"], *passives])

    def test_a_refused_selection_writes_nothing(self):
        for processes in (["mos_sf"], []):
            out = os.path.join(self.scratch(), "run")
            with self.assertRaises(dllbench.BenchError):
                dr.build(BENCH, out, os.path.join(BENCH, "dut.json"), CTL, "/osdi", processes)
            self.assertFalse(os.path.exists(out))
        # A corner file with no reduced set is refused the same way.
        tmp = self.scratch()
        spec = load(os.path.join(ROOT, "sim", "corners.json"))
        spec.pop("reduced_set")
        dump(spec, os.path.join(tmp, "corners.json"))
        with mock.patch.object(dr.dllbench, "SIM", tmp), self.assertRaises(dr.gridspec.GridError):
            dr.build(BENCH, os.path.join(tmp, "run"), os.path.join(BENCH, "dut.json"), CTL, "/osdi")
        self.assertFalse(os.path.exists(os.path.join(tmp, "run")))
        # An existing results directory is still refused first, whatever the selection.
        out, _ = build()
        with self.assertRaisesRegex(dllbench.BenchError, "append-only"):
            dr.build(BENCH, out, os.path.join(BENCH, "dut.json"), CTL, "/osdi", ["mos_sf"])


class Record(unittest.TestCase):
    def run_record(self, requests=("delay_range", "delay_range_ctl")):
        out, _ = build()
        for tag in requests:
            envelope(out, tag)
        return out, record(out)

    def test_the_record_states_which_corners_make_one_period_and_where(self):
        _, (code, text) = self.run_record()
        self.assertEqual(code, 0, text)
        self.assertIn("**Simulated, post-layout extracted.**", text)
        self.assertIn(f"`layout/dll_top/dll_top.gds` sha256 `{GDS_SHA}`", text)
        self.assertIn("tt: the sampled delays do not bracket one period. The shortest measured delay is 1600 ps = 1.60 T, "
                      "at VCTRL 1.2 V", text)
        self.assertIn("ss: the sampled delays do not bracket one period. The shortest measured delay is 3500 ps = 3.50 T", text)
        self.assertIn("ff: one period lies between VCTRL 0.92 V and 0.79 V, at about 0.86 V by secant. "
                      "The shortest measured delay is 800 ps = 0.80 T, at VCTRL 1.32 V", text)
        self.assertIn("| 1.200 | 1.0 | 533.3 | 1066.7 | 1600.0 | 1.60 | 1600.0 |", text)
        self.assertIn("| 0.792 | 0.6 | 352.0 | 704.0 | 1056.0 | 1.06 | 1056.0 |", text)
        self.assertNotIn("sigma", text.lower())

    def test_the_schematic_control_is_labelled_as_such(self):
        _, (code, text) = self.run_record()
        self.assertEqual(code, 0, text)
        self.assertIn("## delay_range_ctl (schematic control: not a post-layout result)", text)
        self.assertIn("## delay_range (extracted DUT)", text)
        self.assertEqual(text.count("tt: the sampled delays do not bracket one period"), 2)

    def test_range_requires_exactly_the_requested_units(self):
        out, _ = build()
        for mode in ("empty", "partial", "duplicate", "wrong_voltage"):
            with self.subTest(mode=mode):
                for tag in ("delay_range", "delay_range_ctl"):
                    envelope(out, tag)
                    path = os.path.join(out, f"{tag}.envelope.json")
                    env = load(path)
                    points = env["corners"]
                    if mode == "empty":
                        points.clear()
                    elif mode == "partial":
                        points[:] = [points[0], points[4]]
                    elif mode == "duplicate":
                        points[0]["supply_v"] = points[1]["supply_v"]
                    else:
                        points[0]["supply_v"]["vc"] = 1.19
                    env["passed"] = env["corner_count"] = len(points)
                    dump(env, path)
                code, text = record(out)
                self.assertEqual(code, 1)
                for tag in ("delay_range", "delay_range_ctl"):
                    self.assertIn(f"{tag}: missing requested unit", text)
                if mode == "duplicate":
                    self.assertIn("duplicate unit", text)
                if mode == "wrong_voltage":
                    self.assertIn("unexpected unit", text)
                self.assertNotIn("shortest measured delay", text)
                self.assertNotIn("one period lies", text)

    def test_a_delay_still_moving_between_the_two_edges_is_a_problem(self):
        out, _ = build()
        envelope(out, "delay_range")
        envelope(out, "delay_range_ctl")
        path = os.path.join(out, "delay_range.envelope.json")
        env = load(path)
        tt_096 = next(c for c in env["corners"] if c["supply_v"]["vc"] == 0.96)
        m = next(m for m in tt_096["measurements"] if m["name"] == "d8_b")
        m["value"] += 5e-12
        dump(env, path)
        code, text = record(out)
        self.assertEqual(code, 0, text[text.index("## Problems"):] if "## Problems" in text else "")
        m["value"] += 81.4e-12
        dump(env, path)
        code, text = record(out)
        self.assertEqual(code, 1)
        self.assertIn("delay_range: tt/1.2V/27C: T8 moved 86.4 ps (5.0%) between REF edges 4 and 6 at VCTRL 0.96 V", text)

    def no_edge(self, out, supply, names=("d8", "d8_b")):
        """Mark T8 absent at the unit of `supply` in the extracted envelope."""
        path = os.path.join(out, "delay_range.envelope.json")
        env = load(path)
        for m in next(c for c in env["corners"] if c["supply_v"] == supply)["measurements"]:
            if m["name"] in names:
                m["value"] = None
                m["status"] = "absent"
        dump(env, path)

    def test_a_t8_edge_beyond_the_run_at_the_low_end_is_reported_not_faulted(self):
        out, _ = build()
        envelope(out, "delay_range")
        envelope(out, "delay_range_ctl")
        self.no_edge(out, {"Vdd": 1.32, "vc": 0.528})
        self.no_edge(out, {"Vdd": 1.32, "vc": 0.66})
        code, text = record(out)
        self.assertEqual(code, 0, text[text.index("## Problems"):] if "## Problems" in text else "")
        self.assertIn("| 0.528 | 0.4 | 458.7 | 917.3 | - | - | - |", text)
        self.assertIn("ff: one period lies between VCTRL 0.92 V and 0.79 V, at about 0.86 V by secant. The shortest measured delay is "
                      "800 ps = 0.80 T, at VCTRL 1.32 V. The fourth-rise T8 delay is absent at 2 lower sampled voltages (0.66 V down to 0.528 V)", text)
        self.assertIn("The shortest measured delay is 800 ps = 0.80 T, at VCTRL 1.32 V\n", text)

    def test_a_t8_edge_missing_between_measured_points_leaves_the_reading_open(self):
        out, _ = build()
        envelope(out, "delay_range")
        envelope(out, "delay_range_ctl")
        self.no_edge(out, {"Vdd": 1.32, "vc": 1.32})
        code, text = record(out)
        self.assertEqual(code, 1)
        self.assertIn("| 1.320 | 1.0 | 266.7 | 533.3 | - | - | - |", text)
        self.assertIn("- delay_range: ff: one period undetermined. The fourth-rise T8 delay is absent at 1 of 7 sampled voltages", text)
        self.assertIn("tt: the sampled delays do not bracket one period", text)

    def test_a_missing_sixth_rise_preserves_the_fourth_rise(self):
        out, _ = build()
        for tag in ("delay_range", "delay_range_ctl"):
            envelope(out, tag)
        self.no_edge(out, {"Vdd": 1.32, "vc": 1.32}, names=("d8_b",))
        code, text = record(out)
        self.assertEqual(code, 1)
        self.assertIn("| 1.320 | 1.0 | 266.7 | 533.3 | 800.0 | 0.80 | - |", text)
        self.assertIn("T8 delay at rise 6 absent at VCTRL 1.32 V", text)
        self.assertEqual(text.count("ff: one period lies"), 1)  # Complete schematic control.

    def test_a_recovered_operating_point_and_an_absent_optional_measurement_are_notices(self):
        out, _ = build()
        envelope(out, "delay_range")
        envelope(out, "delay_range_ctl")
        path = os.path.join(out, "delay_range_ctl.envelope.json")
        env = load(path)
        env["status"] = "pass_partial"
        env["corners"][0]["diagnostics"] = [
            {"severity": "warning", "code": "nonconvergence", "message": "Warning: Dynamic gmin stepping failed"},
            {"severity": "info", "code": "dc_homotopy_recovery", "recovered_via": "source_stepping", "message": "recovered"}]
        env["corners"][6]["diagnostics"] = [{"severity": "info", "code": "measurement_absent", "message": "no value"}]
        dump(env, path)
        code, text = record(out)
        self.assertEqual(code, 0, text)
        self.assertIn("## Simulator notices", text)
        self.assertIn("[dc_homotopy_recovery] recovered (recovered via source_stepping)", text)
        self.assertIn("optional measurements absent in 1 unit(s)", text)
        self.assertNotIn("## Problems", text)

    def test_a_missing_envelope_or_a_refused_descriptor_is_a_problem(self):
        _, (code, text) = self.run_record(requests=("delay_range_ctl",))
        self.assertEqual(code, 1)
        self.assertIn("- delay_range: no envelope", text)
        out, _ = build()
        envelope(out, "delay_range")
        envelope(out, "delay_range_ctl")
        path = os.path.join(out, "manifest.json")
        manifest = load(path)
        manifest.pop("dut_extracted_from")
        dump(manifest, path)
        code, text = record(out)
        self.assertEqual(code, 1)
        self.assertIn("the DUT descriptor records no extraction: not a post-layout result", text)
        self.assertIn("**Simulated.**", text)


class PicosecondCells(unittest.TestCase):
    """A unit row's picosecond cells are the harness's dllbench.fmt_ps, not a copy kept here (issue #540)."""

    def cells(self, **vals):
        return dr.unit_point("delay_range", "extracted", 1e-9, {"Vdd": 1.2, "vc": 0.96}, vals)[0].split(" | ")

    def test_the_unit_row_renders_missing_zero_and_fractional_delays(self):
        self.assertEqual(self.cells(d0=0.0, d4=125.06e-12), ["0.960", "0.8", "0.0", "125.1", "-", "-", "-"])
        self.assertEqual(self.cells(d8=1e-9, d8_b=1.00006e-9), ["0.960", "0.8", "-", "-", "1000.0", "1.00", "1000.1"])

    def test_every_picosecond_cell_of_the_unit_row_follows_the_harness_formatter(self):
        with mock.patch.object(dllbench, "fmt_ps", lambda x: "PS"):
            cells = self.cells()
        self.assertEqual(cells, ["0.960", "0.8", "PS", "PS", "PS", "-", "PS"])
        self.assertFalse(hasattr(dr, "_ps"))


if __name__ == "__main__":
    unittest.main()
