"""Regression for absent pulse edges and the distinct FF K4 timing reference."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "delay-closure"))
from refine_one_stage import refine, refinement_points, verify
from report_one_stage import load, main


def unit(process, vc):
    return {"process": {"name": process}, "temperature_c": 27, "supply_v": {"Vdd": 1.2, "Vc": vc}}


def corner(process, vc, ns, t4=None):
    delay = None if ns is None else ns * 1e-9
    values = {"rise_t8": delay, "rise_t0": 0.2e-9, "rise_t8_pfd": delay}
    if t4 is not None:  # the full measurement set, so the report CLI can render every section
        fall = t4 * 1e-9
        values.update({f"{edge}_t{k}": (0.2 + 0.1 * k) * 1e-9 for edge in ("rise", "fall") for k in range(9)})
        values.update({"rise_t0": 0.2e-9, "rise_t8": delay, "fall_t4": fall, "fall_t4_sup": fall})
    return {"process": process, "temperature_c": 27, "supply_v": {"Vdd": 1.2, "Vc": vc}, "status": "pass",
            "measurements": [{"name": k, "value": v} for k, v in values.items()]}


def write_run(out, name, deck_name, corners, units=None, remote=None):
    deck = f"* {deck_name}\n".encode()
    (out / f"{deck_name}.spice").write_bytes(deck)
    if units is None:
        units = [unit(c["process"], c["supply_v"]["Vc"]) for c in corners]
    if remote is None:
        remote = {"job_id": f"test-{name}"}
    (out / f"{name}.request.json").write_text(json.dumps(
        {"netlist": f"{deck_name}.spice", "corners": {"units": units}}))
    (out / f"{name}.envelope.json").write_text(json.dumps(
        {"environment": {"netlist_sha256": hashlib.sha256(deck).hexdigest(), "remote": remote},
         "corners": corners}))


CORNERS = ("mos_ss", "mos_tt", "mos_ff")


def fine_stage(out):
    """Corners answering every unit refine() asks for, leaving the 1 ns bracket open."""
    refine(out)
    units = json.loads((out / "fine.request.json").read_text())["corners"]["units"]
    (out / "fine.request.json").unlink()
    return [corner(u["process"]["name"], u["supply_v"]["Vc"], 1.05 if u["supply_v"]["Vc"] < 0.525 else 0.95)
            for u in units]


def run_cli(script, out):
    path = Path(__file__).resolve().parents[2] / "delay-closure" / script
    return subprocess.run([sys.executable, "-I", str(path), str(out)], check=True, capture_output=True, text=True).stdout


def batch_jobs(record):
    prefix = "- batch jobs: "
    line, = [line for line in record.splitlines() if line.startswith(prefix)]
    return json.loads(line.removeprefix(prefix))


class OneStageRefinement(unittest.TestCase):
    def test_pulse_loss_is_probed_without_interpolating_across_it(self):
        points = [(450, 1.1e-9), (500, None), (550, 0.9e-9)]
        self.assertEqual(refinement_points(points), set(range(500, 551, 5)))

    def test_ff_refines_both_timing_references_and_excludes_reset_rail(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            deck = b"* test only\n"
            (out / "open.spice").write_bytes(deck)
            units, results = [], []
            for v, ns in [(0.45, 1.3), (0.50, 1.1), (0.55, 0.8), (0.60, 0.7), (0.65, 0.6), (1.32, 0.4)]:
                bias = {"Vdd": 1.32, "Vc": v}
                units.append({"process": {"name": "mos_ff"}, "temperature_c": -40, "supply_v": bias})
                results.append({"process": "mos_ff", "temperature_c": -40, "supply_v": bias,
                                "status": "pass", "measurements": [
                                    {"name": "rise_t8", "value": ns * 1e-9},
                                    {"name": "rise_t0", "value": 0.2e-9},
                                    {"name": "rise_t8_pfd", "value": (ns + 0.3) * 1e-9}]})
            request = {"netlist": "open.spice", "corners": {"units": units}}
            report = {"environment": {"netlist_sha256": hashlib.sha256(deck).hexdigest()}, "corners": results}
            (out / "open.request.json").write_text(json.dumps(request))
            (out / "open.envelope.json").write_text(json.dumps(report))
            refine(out)
            fine = json.loads((out / "fine.request.json").read_text())["corners"]["units"]
            biases = {u["supply_v"]["Vc"] for u in fine}
            self.assertIn(0.517, biases)  # REF to T8 at 1 ns
            self.assertIn(0.475, biases)  # T0 to T8 at 1 ns
            self.assertIn(0.575, biases)  # REF to the PFD branch at 1 ns
            self.assertEqual(max(biases), 0.65)  # reset rail (1.32 V) stays out
            (out / "open.spice").write_bytes(deck + b"* another candidate\n")
            with self.assertRaisesRegex(ValueError, "candidate deck"):
                refine(out)

    def test_grader_rejects_an_incomplete_grid_and_keeps_absent_measurements(self):
        corners = [corner("mos_ss", 0.5, None), corner("mos_ss", 0.55, 1.2)]
        units = [unit("mos_ss", 0.5), unit("mos_ss", 0.55)]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for name in ("open", "fine"):
                write_run(out, name, "open", corners, units)
            self.assertIsNone(load(out)[0]["mos_ss"][500]["rise_t8"])
            for returned in (corners[:1], corners + corners[:1]):
                write_run(out, "fine", "open", returned, units)
                with self.assertRaisesRegex(ValueError, "requested units"):
                    load(out)

    def test_report_waits_for_a_requested_or_needed_refinement(self):
        coarse = [corner(c, v, ns) for c in CORNERS for v, ns in ((0.5, 1.1), (0.55, 0.9))]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_run(out, "open", "open", coarse)
            (out / "record.md").write_text("saved\n")
            with self.assertRaisesRegex(ValueError, "fine stage pending"):
                main(out)  # never requested, but the coarse grid has a bracket
            fine = fine_stage(out)
            write_run(out, "fine", "open", fine)
            with self.assertRaisesRegex(ValueError, "verify stage pending"):
                main(out)  # no sample within 2 % of 1 ns
            for name in ("verify", "fine"):
                write_run(out, name, "open", fine)
                (out / f"{name}.envelope.json").unlink()
                with self.assertRaisesRegex(ValueError, f"{name} stage pending"):
                    main(out)
                write_run(out, "fine", "open", fine)
            self.assertEqual((out / "record.md").read_text(), "saved\n")

    def test_grader_rejects_a_returned_stage_that_omits_needed_units(self):
        coarse = [corner(c, v, ns) for c in CORNERS for v, ns in ((0.5, 1.1), (0.55, 0.9))]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_run(out, "open", "open", coarse)
            (out / "record.md").write_text("saved\n")
            fine = fine_stage(out)
            write_run(out, "fine", "open", fine[:-1])
            with self.assertRaisesRegex(ValueError, "fine stage incomplete"):
                main(out)
            write_run(out, "fine", "open", fine)
            write_run(out, "verify", "open", fine)  # a copy of fine, not the 1 mV points
            with self.assertRaisesRegex(ValueError, "verify stage incomplete"):
                main(out)
            self.assertEqual((out / "record.md").read_text(), "saved\n")

    def test_grader_rejects_a_self_consistent_stage_for_another_deck(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "record.md").write_text("saved\n")
            write_run(out, "open", "open", [corner("mos_ss", 0.55, 1.2)])
            write_run(out, "dll", "production", [corner("mos_ss", 0.55, 1.2)])
            (out / "dll.request.json").rename(out / "smoke.request.json")
            (out / "smoke.spice").write_bytes(b"* candidate\n")
            with self.assertRaisesRegex(ValueError, "not the candidate deck smoke.spice"):
                main(out)
            self.assertEqual((out / "record.md").read_text(), "saved\n")

    def test_report_requires_a_batch_job_for_each_stage_before_writing(self):
        corners = [corner(c, v, None, t4=0.3) for c in CORNERS for v in (0.5, 0.55, 1.2)]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_run(out, "open", "open", corners)
            (out / "record.md").write_text("saved\n")
            for remote in ({}, {"job_id": ""}, {"job_ids": []}, {"fleet": [None, {"job_id": None}]}):
                with self.subTest(remote=remote):
                    write_run(out, "fine", "open", corners, remote=remote)
                    with self.assertRaisesRegex(ValueError, "fine.*batch job"):
                        main(out)
                    self.assertEqual((out / "record.md").read_text(), "saved\n")

    def test_report_records_a_missed_crossing_that_needs_no_refinement(self):
        corners = [corner(c, v, None, t4=0.3) for c in CORNERS for v in (0.5, 0.55, 1.2)]
        ids = ["klt-sim-a", "klt-sim-b"]
        remote = {"job_ids": ids, "fleet": [{"job_id": ids[0]}, None, {"job_id": ids[1]}]}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_run(out, "open", "open", corners, remote=remote)
            run_cli("refine_one_stage.py", out)
            self.assertFalse((out / "fine.request.json").exists())
            stdout = run_cli("report_one_stage.py", out)
            record = (out / "record.md").read_text()
        self.assertIn("OPEN-LOOP #357 CHECKS: FAIL", record)
        self.assertEqual(stdout, record + "\n")
        self.assertEqual(batch_jobs(record)["open"]["job_ids"], ids)
        for job_id in ids:
            self.assertEqual(record.count(job_id), 1)

    def test_report_renders_an_absent_t4_edge_and_keeps_the_rest(self):
        corners = [corner(c, v, ns, t4=0.3) for c in CORNERS for v, ns in ((0.5, 1.0), (0.55, 0.9), (1.2, 0.5))]
        next(m for m in corners[5]["measurements"] if m["name"] == "fall_t4_sup")["value"] = None
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_run(out, "open", "open", corners)
            run_cli("refine_one_stage.py", out)
            fine = json.loads((out / "fine.request.json").read_text())["corners"]["units"]
            write_run(out, "fine", "open", [corner(u["process"]["name"], u["supply_v"]["Vc"], 1.0, t4=0.3) for u in fine],
                      remote={"fleet": [None, {"job_id": "test-fine"}]})
            run_cli("report_one_stage.py", out)
            record = (out / "record.md").read_text()
        jobs = batch_jobs(record)
        self.assertEqual(list(jobs), ["fine", "open"])
        self.assertEqual(jobs["fine"]["job_ids"], ["test-fine"])
        self.assertEqual(jobs["open"]["job_id"], "test-open")
        self.assertEqual(record.count("test-open"), 1)
        self.assertEqual(record.count("test-fine"), 1)
        self.assertIn("| mos_tt | 200.0 | none |", record)
        self.assertIn("| mos_ff | 200.0 | 200.0 |", record)

    def test_record_ignores_an_envelope_that_is_not_a_report_stage(self):
        corners = [corner(c, v, None, t4=0.3) for c in CORNERS for v in (0.5, 0.55, 1.2)]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_run(out, "open", "open", corners)
            run_cli("report_one_stage.py", out)
            record = (out / "record.md").read_text()
            write_run(out, "probe", "open", corners)  # carried over from a different run
            run_cli("report_one_stage.py", out)
            self.assertEqual((out / "record.md").read_text(), record)

    def test_grader_rejects_another_deck_in_the_closed_loop_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for name in ("open", "fine"):
                write_run(out, name, "open", [corner("mos_ss", 0.55, 1.0)])
            write_run(out, "dll", "smoke", [corner("mos_ss", 0.55, 1.0)])
            (out / "dll.request.json").rename(out / "smoke.request.json")
            (out / "smoke.spice").write_bytes(b"* another candidate\n")
            with self.assertRaisesRegex(ValueError, "candidate deck"):
                main(out)
            self.assertFalse((out / "record.md").exists())

    def test_verify_fills_a_bracket_when_another_corner_never_rose(self):
        coarse = [corner("mos_ss", 0.5, None), corner("mos_ss", 0.55, None),
                  corner("mos_ff", 0.5, 1.1), corner("mos_ff", 0.55, 0.9)]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_run(out, "open", "open", coarse)
            write_run(out, "fine", "open", [corner("mos_ff", 0.505, 1.05), corner("mos_ff", 0.510, 0.95)])
            verify(out)
            units = json.loads((out / "verify.request.json").read_text())["corners"]["units"]
        self.assertEqual({u["process"]["name"] for u in units}, {"mos_ff"})
        self.assertEqual([round(1000 * u["supply_v"]["Vc"]) for u in units], [506, 507, 508, 509])

    def test_a_bracket_ending_on_an_exact_margin_endpoint_is_verified_before_the_report(self):
        # A 1.2 V rail puts the margin endpoints at exactly 100 and 1100 mV. Each sweep is 1.10 ns
        # up to `lo` and 0.90 ns from `hi`, so the 5 mV fine grid leaves a bracket ending on one.
        for grid, (lo, hi) in (((100, 150), (100, 105)), ((1050, 1100), (1095, 1100))):
            def sample(process, mv):
                ns = 0.5 if mv == 1200 else 1.10 if mv <= lo else 0.90 if mv >= hi else 1.09 - 0.04 * (mv - lo)
                return corner(process, mv / 1000, ns, t4=0.3)

            def answer(out, name):
                """Return every unit the stage's request asks for; {process: [VCTRL mV]} of that request."""
                units = json.loads((out / f"{name}.request.json").read_text())["corners"]["units"]
                asked = [(u["process"]["name"], round(1000 * u["supply_v"]["Vc"])) for u in units]
                write_run(out, name, "open", [sample(*a) for a in asked], units)
                return {c: [mv for process, mv in asked if process == c] for c in CORNERS}

            with self.subTest(bracket=(lo, hi)), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                write_run(out, "open", "open", [sample(c, mv) for c in CORNERS for mv in (*grid, 1200)])
                refine(out)
                fine = answer(out, "fine")
                self.assertTrue(all({lo, hi} <= set(fine[c]) for c in CORNERS))
                (out / "record.md").write_text("saved\n")
                with self.assertRaisesRegex(ValueError, "verify stage pending: 12 units needed"):
                    main(out)  # the endpoint is one side of the bracket, and 1.10 / 0.90 ns are not within 2 %
                self.assertEqual((out / "record.md").read_text(), "saved\n")
                verify(out)
                self.assertEqual(answer(out, "verify"), {c: list(range(lo + 1, hi)) for c in CORNERS})
                run_cli("report_one_stage.py", out)
                record = (out / "record.md").read_text()
                self.assertIn("OPEN-LOOP #357 CHECKS: PASS", record)
                bracket = f"| {(lo + 2) / 1000:.3f}, {(lo + 3) / 1000:.3f} | pass |"
                self.assertEqual(record.count(bracket), len(CORNERS))


