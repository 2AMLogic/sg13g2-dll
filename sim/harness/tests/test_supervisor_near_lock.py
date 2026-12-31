"""near_lock.py and checks.py (#478): the phase grid, the 1 GHz tt body and the
band reader. Nothing here simulates."""
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BENCH = Path(__file__).resolve().parents[2] / "supervisor-smoke"
RESULTS = BENCH / "results/20261227T161521Z-near-lock-f0"


def load(name):
    spec = importlib.util.spec_from_file_location(name, BENCH / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


near_lock = load("near_lock")
checks = load("checks")
report = load("near_lock_report")


class DecisionRecord(unittest.TestCase):
    def test_timeout_edge_table_follows_the_simulated_clock_and_output(self):
        record = (RESULTS / "record.md").read_text().splitlines()
        for mhz in (800, 1000, 1200):
            stem = f"checks-f{mhz:04d}"
            deck = (RESULTS / "decks" / f"{stem}.spice").read_text()
            clock = re.search(
                r"^Vck ck 0 PULSE\(0 1 ([\d.]+)n ([\d.]+)p \S+ \S+ ([\d.]+)n\)$", deck, re.M
            )
            self.assertIsNotNone(clock)
            delay_ns, rise_ps, period_ns = map(float, clock.groups())
            # Half rail is halfway up the linear ramp. Use the period as printed
            # in the simulated deck, including its rounding at 1.2 GHz.
            ref_ns = [delay_ns + rise_ps / 2000 + k * period_ns for k in range(100)]
            env = json.loads((RESULTS / f"{stem}.envelope.json").read_text())
            self.assertCountEqual([c["process"] for c in env["corners"]], ["ss", "tt", "ff"])
            for corner in env["corners"]:
                with self.subTest(mhz=mhz, corner=corner["corner_id"]):
                    self.assertEqual(corner["status"], "pass")
                    rises = checks.series(corner, "rst_rise")
                    falls = checks.series(corner, "rst_fall")
                    to = checks.series(corner, "to_rise")
                    _, release, flags = checks.timeout_sequence(period_ns, rises, falls, to)
                    self.assertEqual(flags, {})
                    release_ns = release * 1e9
                    first, second = [t for t in ref_ns if t > release_ns][:2]
                    refm_ns = [t * 1e9 for t in checks.series(corner, "refm_rise")]
                    output = [t for t in refm_ns if release_ns < t < second]
                    self.assertTrue(any(t > first for t in output))
                    cells = [
                        f"{mhz / 1000:.1f}",
                        corner["process"],
                        f"{release_ns:.5f}",
                        f"{first:.5f}",
                        ", ".join(f"{t:.5f}" for t in output),
                        f"{second:.5f}",
                    ]
                    self.assertIn("| " + " | ".join(cells) + " |", record)

    def test_decision_0027_identifies_the_supervisor_bound(self):
        spec = BENCH.parents[1] / "spec"
        record = spec / "decisions/0027-supervisor-near-lock-across-row-2.md"
        self.assertEqual(list(record.parent.glob("0027-*.md")), [record])
        self.assertRegex(record.read_text(), r"^# 0027\b")
        self.assertIn(f"](decisions/{record.name})", (spec / "README.md").read_text())
        self.assertIn(f"](../../spec/decisions/{record.name})", (BENCH / "README.md").read_text())

    def test_release_gaps_and_width_ratios_follow_the_recorded_bands(self):
        bands = json.loads((RESULTS / "bands.json").read_text())
        decision = BENCH.parents[1] / "spec/decisions/0027-supervisor-near-lock-across-row-2.md"
        for mhz in (800, 1000, 1200):
            corners = [bands[f"{mhz:04d}-{p}"] for p in ("ss", "tt", "ff")]
            gaps = []
            for band in corners:
                low, high = band["release"]
                gaps.append(f"[{1 - high:.3f}, {1 - low:.3f})")
            ss, tt, ff = (c["width_T"] for c in corners)
            expected = [f"{mhz / 1000:.1f}", *gaps, f"{ss / tt:.2f}", f"{ss / ff:.2f}"]
            for path in (decision, RESULTS / "record.md"):
                with self.subTest(mhz=mhz, document=path.name):
                    rows = [
                        [cell.strip() for cell in line.strip("|").split("|")]
                        for line in path.read_text().splitlines() if line.startswith("|")
                    ]
                    self.assertIn(expected, rows)


class Grid(unittest.TestCase):
    def test_both_requests_follow_the_configured_reduced_set(self):
        grid = json.loads((BENCH.parent / "corners.json").read_text())
        ss = next(c for c in grid["reduced_set"]["corners"] if c["process"] == "mos_ss")
        ss.update(process="mos_sf", Vdd=1.2, temperature_c=85)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            (out / "corners.json").write_text(json.dumps(grid))
            with patch.object(near_lock.supervisor_grid, "SIM", out):
                near_lock.stage(out, out / "osdi", 1.0)
                checks.stage(out, out / "osdi", 1.0)
            for bench in ("sweep", "checks"):
                request = json.loads((out / f"requests/{bench}-f1000.request.json").read_text())
                units = request["corners"]["units"]
                self.assertEqual(len(units), 3)
                self.assertEqual({u["process"]["name"] for u in units}, {"sf", "tt", "ff"})
                sf = next(u for u in units if u["process"]["name"] == "sf")
                self.assertEqual(sf["process"]["sections"][0], "mos_sf")
                self.assertEqual(sf["temperature_c"], 85)
                self.assertEqual(sf["supply_v"], {"Vdd": 1.2})
            self.assertIn("sf / 1.200 V / 85 C", (out / "requests/sweep-f1000.request.json").read_text())

    def test_documented_single_corner_and_explicit_three_corner_commands(self):
        archive = BENCH / "results/20261210T201000Z-near-lock"
        with tempfile.TemporaryDirectory() as directory:
            osdi = Path(directory) / "osdi"
            out = Path(directory) / "sweep"
            command = [sys.executable, "-I", BENCH / "near_lock.py", out, osdi]
            subprocess.run(command, check=True)
            request_path = out / "requests/sweep.json"
            request = json.loads(request_path.read_text())
            expected = json.loads((archive / "requests/sweep.json").read_text())
            expected["options"]["osdi_preload"] = [
                str(osdi.resolve() / Path(path).name) for path in expected["options"]["osdi_preload"]
            ]
            self.assertEqual(request, expected)
            deck = (request_path.parent / request["netlist"]).read_text()
            # The 0.955 T plateau starts at cycle 250. Keep the corrected
            # half-picosecond TAPH delay when regenerating the ss deck.
            self.assertIn("+ 250977.5p 0 251007.5p 1.08", deck)
            self.assertFalse((out / "requests/sweep-f1000.request.json").exists())

            subprocess.run([*command, "--f0-ghz", "1"], check=True, capture_output=True)
            multi = json.loads((out / "requests/sweep-f1000.request.json").read_text())
            processes = [unit["process"]["name"] for unit in multi["corners"]["units"]]
            self.assertEqual(processes, ["ss", "tt", "ff"])
            self.assertTrue((out / "requests" / multi["netlist"]).is_file())

    def test_grid_is_ordered_fine_and_holds_the_control(self):
        phases = near_lock.phases()
        self.assertEqual(phases[0], 0.752)
        self.assertEqual(phases[-1], 1.8)
        self.assertIn(0.8, phases)
        self.assertIn(1.0, phases)
        steps = {round(b - a, 6) for a, b in zip(phases[:-2], phases[1:-1])}
        self.assertEqual(steps, {0.004})

    def test_every_taph_breakpoint_is_half_the_tapn_delay(self):
        for f0 in (0.8, 1.0, 1.2):
            period = near_lock.period_ps(f0)
            tapn = near_lock.unit_pwl("tapn_u", 1, f0).splitlines()[1:]
            taph = near_lock.unit_pwl("taph_u", 2, f0).splitlines()[1:]
            self.assertEqual(len(tapn), len(taph))
            for cycle, (a, b) in enumerate(zip(tapn, taph)):
                base = period / 2 + cycle * period
                ta, tb = float(a.split()[1][:-1]), float(b.split()[1][:-1])
                self.assertAlmostEqual(2 * (tb - base), ta - base, places=2)

    def test_windows_sit_inside_their_plateaus(self):
        for f0 in (0.8, 1.0, 1.2):
            table, total = near_lock.windows(f0)
            period = near_lock.period_ps(f0)
            self.assertEqual(table[0][1], 11 * period)
            self.assertEqual(table[1][1], 21 * period)
            self.assertLess(table[-1][2], total)
            self.assertEqual(len(table), 64)


class Checks(unittest.TestCase):
    def setUp(self):
        self.filename = "checks-f1000.envelope.json"
        self.env = json.loads((RESULTS / self.filename).read_text())
        self.tt = next(c for c in self.env["corners"] if c["process"] == "tt")
        self.measurements = {m["name"]: m for m in self.tt["measurements"]}

    def run_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / self.filename).write_text(json.dumps(self.env))
            command = [sys.executable, "-I", BENCH / "checks.py"]
            markdown = subprocess.check_output([*command, "report", directory], text=True)
            facts = json.loads(subprocess.check_output([*command, "facts", directory]))
        tt = next(f for f in facts["1000"] if f["corner_id"] == self.tt["corner_id"])
        rows = markdown.split(f"**corner {self.tt['corner_id']}")[1].split("**corner ")[0]
        return rows, tt

    def test_solver_error_with_complete_crossings_is_ungraded(self):
        self.tt["status"] = "error"
        rows, facts = self.run_reports()
        self.assertEqual(rows.count("| ungraded |"), 6)
        self.assertIsNone(facts["derived_s"])
        self.assertEqual(facts["gate_status"], dict.fromkeys(checks.GATES, "ungraded"))

    def test_invalid_measurements_are_ungraded(self):
        measurement = self.measurements["rst_rise"]
        invalid = [
            {"status": "error"},
            {"crossings": {**measurement["crossings"], "truncated": True}},
            {"crossings": None},
            {"crossings": {"times": None}},
            {"crossings": {"times": [2e-9, 1e-9]}},
        ]
        for change in invalid:
            with self.subTest(change=change):
                with patch.dict(measurement, change):
                    _, rows, facts = checks.corner_report(self.tt, 1.0)
                    self.assertTrue(all(row.endswith("| ungraded |") for row in rows))
                    self.assertIsNone(facts["derived_s"])

    def test_completed_trace_without_timeout_fails_the_required_gates(self):
        for name, count in (("rst_rise", 1), ("rst_fall", 2), ("to_rise", 0)):
            measurement = self.measurements[name]
            measurement["value"] = count
            crossings = measurement["crossings"]
            crossings["times"] = crossings["times"][:count]
            crossings["edges"] = crossings["edges"][:count]
        rows, facts = self.run_reports()
        self.assertIn("| t_timeout | 66–90 | [66.0000, 90.0000] | missing: no TO rise after 50 T | fail |", rows)
        self.assertEqual(rows.count("| pass |"), 4)
        self.assertEqual(rows.count("| fail |"), 2)
        for gate in ("t_timeout", "d_mask_timeout"):
            self.assertIsNone(facts["derived_s"][gate])
            self.assertEqual(facts["gate_status"][gate], "fail")

    def test_1ghz_body_is_the_committed_bench(self):
        committed = (BENCH / "decks/sup_body.spice").read_text().splitlines()
        start = committed.index("Vdd vdd 0 1.2")
        expected = [l.replace("Ven enr", "Ven_u enr") for l in committed[start:] if l.strip()]
        self.assertEqual(checks.body(1.0)[2:], expected)

    def test_gates_are_restated_in_units_of_t(self):
        rows = checks.grade(1.25, {"t_timeout": 99.7635e-9, "d_mask0": 0.1e-9})
        self.assertEqual([r[0] for r in rows], ["t_timeout", "d_mask0"])
        self.assertAlmostEqual(rows[0][2], 82.5e-9)
        self.assertAlmostEqual(rows[0][3], 112.5e-9)
        self.assertEqual(rows[0][4], "pass")
        self.assertEqual(rows[1][4], "fail")

    def test_derive_reads_the_committed_tt_record(self):
        markdown, facts = checks.report(RESULTS, 1.0)
        tt = next(f for f in facts if f["corner_id"] == "tt/1.200V/27C")
        derived = tt["derived_s"]
        self.assertEqual(set(derived), set(tt["gates_s"]))
        self.assertEqual(len(derived), 6)
        self.assertAlmostEqual(derived["d_mask0"] * 1e9, 1.026, places=3)
        self.assertAlmostEqual(derived["d_mask_timeout"] * 1e9, 0.95084, places=5)
        self.assertIn("| d_mask_timeout | 0.3–2 | [0.3000, 2.0000] | 0.9508 | pass |", markdown)

    def test_timeout_mask_uses_first_refm_rise_after_the_timeout_release(self):
        rises = [30e-9, 76e-9]
        falls = [3e-9, 52e-9, 78e-9]
        refm = [4e-9, 77e-9, 78.02e-9, 79e-9]
        derived, flags = checks.derive(1.0, rises, falls, refm, [75e-9])
        self.assertEqual(derived["t_timeout"], 76e-9)
        self.assertAlmostEqual(derived["d_mask_timeout"] * 1e9, 0.02)
        self.assertEqual(flags, {})
        cases = [
            ("no TO rise", rises, falls, refm, [40e-9]),
            ("2 TO rises", rises, falls, refm, [60e-9, 75e-9]),
            ("RST not low", rises, falls[:1], refm, [75e-9]),
            ("no RST rise", rises[:1], falls, refm, [75e-9]),
            ("2 RST rises", [*rises, 90e-9], falls, refm, [75e-9]),
            ("no RST fall", rises, falls[:2], refm, [75e-9]),
            ("no REFM rise", rises, falls, refm[:2], [75e-9]),
        ]
        for reason, r, f, m, to in cases:
            with self.subTest(reason=reason):
                derived, flags = checks.derive(1.0, r, f, m, to)
                self.assertIsNone(derived["d_mask_timeout"])
                self.assertIn(reason, flags["d_mask_timeout"])

    def test_earlier_rst_pulse_cannot_pass_the_timeout_mask(self):
        env = json.loads((RESULTS / "checks-f0800.envelope.json").read_text())
        tt = next(c for c in env["corners"] if c["process"] == "tt")
        _, rows, before = checks.corner_report(tt, 0.8)
        measurements = {m["name"]: m for m in tt["measurements"]}
        for name, t in (("rst_rise", 11e-9), ("rst_fall", 11.08e-9)):
            crossings = measurements[name]["crossings"]
            crossings["times"] = sorted([*crossings["times"], t])
        _, rows_after, after = checks.corner_report(tt, 0.8)
        for gate in ("t_timeout", "d_mask_timeout"):
            self.assertEqual(after["derived_s"][gate], before["derived_s"][gate])
        self.assertAlmostEqual(after["derived_s"]["d_mask_timeout"] * 1e9, 0.1998, places=4)
        self.assertTrue(rows[-1].endswith("| fail |"))
        self.assertEqual(rows_after[-1], rows[-1])

    def test_missing_to_event_fails_the_timeout_gates(self):
        crossings = self.measurements["to_rise"]["crossings"]
        crossings["times"], crossings["edges"] = [], []
        rows, facts = self.run_reports()
        self.assertEqual(rows.count("| pass |"), 4)
        self.assertEqual(rows.count("| missing: no TO rise after 50 T | fail |"), 2)
        self.assertEqual(facts["gate_status"]["t_timeout"], "fail")

    def test_ambiguous_to_event_is_flagged_not_graded(self):
        crossings = self.measurements["to_rise"]["crossings"]
        crossings["times"] = [60e-9, *crossings["times"]]
        rows, facts = self.run_reports()
        self.assertEqual(rows.count("| ambiguous: 2 TO rises after 50 T | ambiguous |"), 2)
        self.assertEqual(facts["gate_status"]["d_mask_timeout"], "ambiguous")

    def test_facts_collects_every_frequency_present(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "checks-f0900.envelope.json").write_text(json.dumps(self.env))
            command = [sys.executable, "-I", BENCH / "checks.py", "facts", directory]
            self.assertEqual(list(json.loads(subprocess.check_output(command))), ["0900"])


class Band(unittest.TestCase):
    def test_reader_keeps_two_units_of_one_process(self):
        filename = "sweep-f1000.envelope.json"
        env = json.loads((RESULTS / filename).read_text())
        ss = next(c for c in env["corners"] if c["process"] == "ss")
        other = json.loads(json.dumps(ss))
        other["supply_v"]["Vdd"] = 1.2
        other["corner_id"] = "ss/1.200V/125C"
        env["corners"].append(other)
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / filename).write_text(json.dumps(env))
            command = [sys.executable, "-I", BENCH / "near_lock_report.py", directory]
            table = subprocess.check_output(command, text=True)
            bands = json.loads(subprocess.check_output([*command, "--json"]))
        for corner in (ss, other):
            self.assertIn(f"1000-ss ({corner['corner_id']})", bands)
            self.assertIn(f"({corner['corner_id']})", table)

    def test_recorded_supply_sets_threshold_and_label(self):
        filename = "sweep-f1000.envelope.json"
        env = json.loads((RESULTS / filename).read_text())
        ss = next(c for c in env["corners"] if c["process"] == "ss")
        ss["supply_v"]["Vdd"] = 1.2
        ss["corner_id"] = "ss/1.200V/125C"
        measurements = {m["name"]: m for m in ss["measurements"]}
        measurements["rst_848_min"]["value"] = 0.56
        measurements["rst_848_max"]["value"] = 0.58
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / filename).write_text(json.dumps(env))
            command = [sys.executable, "-I", BENCH / "near_lock_report.py", directory]
            table = subprocess.check_output(command, text=True)
            bands = json.loads(subprocess.check_output([*command, "--json"]))
        self.assertIn("## 1 GHz, ss / 1.2 V (ss/1.200V/125C)", table)
        self.assertIn("minimum exceeds 0.6 V", table)
        self.assertIn("| L | 0.56000 | 0.58000 |", table)
        self.assertEqual(bands["1000-ss"]["entry"], [0.848, 0.852])

    def test_brackets_from_an_increasing_sweep(self):
        env = json.loads((RESULTS / "sweep-f0800.envelope.json").read_text())
        ss = next(c for c in env["corners"] if c["process"] == "ss")
        band = report.band_facts(0.8, report.rows_for(0.8, ss), ss["status"])
        self.assertEqual(band["band_status"], "bounded")
        self.assertEqual(band["entry"], [0.872, 0.876])
        self.assertEqual(band["release"], [0.96, 0.964])
        self.assertEqual(band["width_T"], 0.088)

    def test_no_assertion_needs_all_low_in_range_and_a_high_control(self):
        rows = [(p, {"rst": "L"}, 0, 0) for p in near_lock.phases()[:-1]]
        for control, status in [("H", "no assertion"), ("L", "indeterminate")]:
            with self.subTest(control=control):
                band = report.band_facts(1.0, [*rows, (1.8, {"rst": control}, 0, 1)], "pass")
                self.assertEqual(band["band_status"], status)
                self.assertIsNone(band["entry"])
                self.assertIsNone(band["width_T"])

    def test_reader_withholds_brackets_for_ambiguous_and_errored_corners(self):
        filename = "sweep-f1200.envelope.json"
        env = json.loads((RESULTS / filename).read_text())
        corners = {c["process"]: c for c in env["corners"]}
        # In tt, RST crosses half rail inside the high interval. In ff, a
        # settled low hole splits the interval into two. Neither has one band.
        tt = {m["name"]: m for m in corners["tt"]["measurements"]}
        tt["rst_900_min"]["value"] = 0.1
        ff = {m["name"]: m for m in corners["ff"]["measurements"]}
        ff["rst_940_min"]["value"] = 0.1
        ff["rst_940_max"]["value"] = 0.2
        # A partial error can retain all the samples around both true edges.
        ss = corners["ss"]
        ss["status"] = "error"
        ss["measurements"] = [m for m in ss["measurements"] if m["name"] != "rst_900_max"]
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / filename).write_text(json.dumps(env))
            command = [sys.executable, "-I", BENCH / "near_lock_report.py", directory]
            bands = json.loads(subprocess.check_output([*command, "--json"]))
            table = subprocess.check_output(command, text=True)
        for corner, status in [("tt", "indeterminate"), ("ff", "indeterminate"), ("ss", "ungraded")]:
            with self.subTest(corner=corner):
                band = bands[f"1200-{corner}"]
                self.assertEqual(band["band_status"], status)
                for key in ("entry", "release", "width_T", "entry_taph_lead_ps", "release_tapn_lead_ps"):
                    self.assertIsNone(band[key])
                self.assertIn(f"Band {status}.", table)

    def test_reader_preserves_missing_phases_as_unknown(self):
        env = json.loads((RESULTS / "sweep-f1200.envelope.json").read_text())
        tt = next(c for c in env["corners"] if c["process"] == "tt")
        tt["measurements"] = [m for m in tt["measurements"] if m["name"] != "rst_900_min"]
        rows = report.rows_for(1.2, tt)
        self.assertEqual(next(states["rst"] for p, states, *_ in rows if p == 0.9), "?")
        self.assertEqual(report.band_facts(1.2, rows, "pass")["band_status"], "indeterminate")


if __name__ == "__main__":
    unittest.main()
