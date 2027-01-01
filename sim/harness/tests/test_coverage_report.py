"""Unit tests for sim/harness/coverage_report.py (simulator-free).

python3 -I -m unittest discover -s sim/harness/tests -p 'test_coverage_report.py' -v
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.dirname(HERE)
SIM = os.path.dirname(HARNESS)
ROOT = os.path.dirname(SIM)
sys.path.insert(0, HARNESS)

import coverage_report
import dllbench
import gridspec

REPORT_CLI = os.path.join(HARNESS, "coverage_report.py")
AS_RUN_DLL_TOP_SHA = "21b15ab7f263664ab04c35428793ce488d81fe5e1493c09af718219375845b43"
AS_RUN_WRAPPER_SHA = "cac4d4e325090ebce93ab033e1f7b1ca48de32c995c84de4d65a6407c8d285e2"
SYNTH_DLL_SHA = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
SYNTH_WRAPPER_SHA = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
SYNTH_STAGED_SHA = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"


def scratch_dir(case):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    return tmp.name


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")


def dated_run_root(case):
    root = Path(scratch_dir(case))
    sim = root / "sim"
    sim.mkdir()
    for name in ("bench-rows.json", "corners.json"):
        shutil.copy2(Path(SIM) / name, sim / name)
    for bench in ("lock-time", "phase"):
        run = Path(bench) / "results" / "20261207T145221Z"
        shutil.copytree(Path(SIM) / run, sim / run)
    return root


def probe_name(axis):
    return "ic_seen" if axis == "vic" else f"{axis}_seen"


def make_state(
    name="s1_min_rail",
    vic=1.0,
    vton=-1.0,
    vtdis=100000.0,
    vtre=100000.0,
    vtclk=-1.0,
    ref_ns=0.0,
):
    return {
        "name": name,
        "ic": {"vic": vic, "vton": vton, "vtdis": vtdis, "vtre": vtre, "vtclk": vtclk},
        "ref_ns": ref_ns,
    }


def make_manifest(
    bench,
    profile,
    states,
    *,
    freq_hz=1e9,
    period_s=1e-9,
    tol=0.02,
    dut="dll_top",
    stand_in=False,
    reduced_set=False,
    j_end=1997,
    tag="f100",
    dll_sha=SYNTH_DLL_SHA,
    wrapper_sha=SYNTH_WRAPPER_SHA,
):
    rows = [7, 12] if profile == "samples" else [3, 4, 5]
    return {
        "bench": bench,
        "rows": rows,
        "profile": profile,
        "f0_hz": freq_hz,
        "run_s": 2e-6,
        "tol": tol,
        "dut": dut,
        "stand_in": stand_in,
        "supply_current": True,
        "corners_per_state": 1,
        "reduced_set": reduced_set,
        "dut_netlists": [
            {"file": "design/netlist/dll_top.spice", "sha256": dll_sha},
            {"file": "sim/dut/dll_top_bench.spice", "sha256": wrapper_sha},
        ],
        "requests": [
            {
                "tag": tag,
                "freq_hz": freq_hz,
                "period_s": period_s,
                "window": {"j_end": j_end, "samples": profile == "samples"},
                "states": states,
                "state_aliases": {},
            }
        ],
    }


def make_corner(
    process,
    vdd,
    temp_c,
    st,
    meas_dict,
    *,
    status="pass",
    diagnostics=None,
    engine_exit_code=0,
):
    ic = st["ic"]
    full_meas = {probe_name(a): ic[a] for a in dllbench.AXES}
    full_meas["tclk_edge"] = max(ic["vtclk"], 0.0) * 1e-9 + 5e-11
    full_meas.update(meas_dict)
    cid = f"{process}/Vdd={vdd:.3f}_{st['name']}/{temp_c:g}C"
    return {
        "corner_id": cid,
        "process": process,
        "supply_v": dict(ic, Vdd=vdd),
        "temperature_c": temp_c,
        "status": status,
        "engine_exit_code": engine_exit_code,
        "engine_killed_by_signal": None,
        "diagnostics": list(diagnostics or []),
        "measurements": [
            {"name": k, "value": v, "status": "pass" if v is not None else "absent"}
            for k, v in full_meas.items()
        ],
    }


def make_envelope(
    corners,
    *,
    bench="phase",
    tag="f100",
    status="pass",
    netlist_source="schematic",
    staged_sha=SYNTH_STAGED_SHA,
    errored=0,
):
    passed = sum(1 for c in corners if c.get("status") == "pass")
    failed = sum(1 for c in corners if c.get("status") == "fail")
    return {
        "schema_version": 3,
        "status": status,
        "corner_count": len(corners),
        "passed": passed,
        "failed": failed,
        "errored": errored,
        "inconclusive": 0,
        "environment": {
            "engine": "ngspice",
            "engine_version": "47",
            "netlist_source": netlist_source,
            "netlist_closure": [
                {
                    "path": f"sim/{bench}/results/20261213T000000Z/decks/tb_{tag}.spice",
                    "scope": "repo",
                    "sha256": "11" * 32,
                },
                {
                    "path": f"sim/{bench}/results/20261213T000000Z/decks/dut/dll_top.spice",
                    "scope": "repo",
                    "sha256": staged_sha,
                },
            ],
        },
        "corners": corners,
    }


def lock_sample_measurements(
    *,
    t_meas=1.01e-9,
    period_s=1e-9,
    j_end=1997,
    lock_at=160,
    lock_rise=288,
    perr=0.005,
    vcpp=1e-4,
    d8_64=None,
    rail_hi=0.3,
    rail_lo=0.4,
    lock_end=1.0,
    include_te=True,
    te_cycles=None,
):
    vals = {
        "perr": perr,
        "vcpp": vcpp,
        "d8_64": t_meas if d8_64 is None else d8_64,
        "rail_hi": rail_hi,
        "rail_lo": rail_lo,
        "lock_end": lock_end,
    }
    cycles = range(dllbench.SAMPLE_STEP, j_end + 1, dllbench.SAMPLE_STEP)
    te_set = None if te_cycles is None else set(te_cycles)
    for j in cycles:
        if include_te and (te_set is None or j in te_set):
            vals[f"te_{j}"] = 5e-11 + (j - 1) * t_meas
        vals[f"ds_{j}"] = (
            period_s if lock_at is not None and j >= lock_at else 0.5 * period_s
        )
        vals[f"ls_{j}"] = 1.0 if lock_rise is not None and j >= lock_rise else 0.0
    return vals


def phase_measurements(
    *,
    spacings=None,
    sperrs=None,
    perr=0.005,
    vcpp=1e-4,
    d8_64=1.01e-9,
    rail_hi=0.3,
    rail_lo=0.4,
    lock_end=1.0,
    drop_sp=(),
):
    sp_list = [125e-12] * 8 if spacings is None else list(spacings)
    sperr_list = [0.0] * 8 if sperrs is None else list(sperrs)
    vals = {
        "perr": perr,
        "vcpp": vcpp,
        "d8_64": d8_64,
        "rail_hi": rail_hi,
        "rail_lo": rail_lo,
        "lock_end": lock_end,
        "sterr": 0.005,
    }
    for k, sp in enumerate(sp_list):
        name = f"sp{k}"
        if name not in drop_sp:
            vals[name] = sp
    for k, se in enumerate(sperr_list):
        vals[f"sperr{k}"] = se
    return vals


def build_synthetic_repo(
    case,
    *,
    lock_corners,
    phase_corners,
    lock_states=None,
    phase_states=None,
    lock_manifest_kw=None,
    phase_manifest_kw=None,
    lock_env_kw=None,
    phase_env_kw=None,
    stamp="20261213T000000Z",
    write_lock=True,
    write_phase=True,
):
    root = scratch_dir(case)
    os.makedirs(os.path.join(root, "sim"), exist_ok=True)
    shutil.copy2(
        os.path.join(SIM, "bench-rows.json"),
        os.path.join(root, "sim", "bench-rows.json"),
    )
    shutil.copy2(
        os.path.join(SIM, "corners.json"), os.path.join(root, "sim", "corners.json")
    )
    if write_lock:
        l_states = [make_state()] if lock_states is None else lock_states
        l_man = make_manifest(
            "lock-time", "samples", l_states, **(lock_manifest_kw or {})
        )
        l_dir = os.path.join(root, "sim", "lock-time", "results", stamp)
        write_json(os.path.join(l_dir, "manifest.json"), l_man)
        l_tag = l_man["requests"][0]["tag"]
        l_env = make_envelope(
            lock_corners, bench="lock-time", tag=l_tag, **(lock_env_kw or {})
        )
        write_json(os.path.join(l_dir, f"{l_tag}.envelope.json"), l_env)
    if write_phase:
        p_states = [make_state()] if phase_states is None else phase_states
        p_man = make_manifest("phase", "phase", p_states, **(phase_manifest_kw or {}))
        p_dir = os.path.join(root, "sim", "phase", "results", stamp)
        write_json(os.path.join(p_dir, "manifest.json"), p_man)
        p_tag = p_man["requests"][0]["tag"]
        p_env = make_envelope(
            phase_corners, bench="phase", tag=p_tag, **(phase_env_kw or {})
        )
        write_json(os.path.join(p_dir, f"{p_tag}.envelope.json"), p_env)
    return root


class MeasuredPeriodAndSpacingMath(unittest.TestCase):
    def test_measured_period_uses_edge_timestamps(self):
        vals = {f"te_{j}": 5e-11 + (j - 1) * 1.01e-9 for j in (16, 32, 48, 1984)}
        self.assertAlmostEqual(
            coverage_report.measured_period(vals), 1.01e-9, delta=1e-18
        )

    def test_measured_period_rejects_fewer_than_two_or_non_monotonic_edges(self):
        self.assertIsNone(coverage_report.measured_period({}))
        self.assertIsNone(coverage_report.measured_period({"te_16": 1.505e-8}))
        self.assertIsNone(
            coverage_report.measured_period({"te_16": 2e-8, "te_32": 1e-8})
        )
        self.assertIsNone(
            coverage_report.measured_period({"te_16": 2e-8, "te_32": 2e-8})
        )
        self.assertIsNone(
            coverage_report.measured_period({"te_16": 1e-8, "te_32": float("nan")})
        )

    def test_spacing_error_fraction_uses_measured_period_and_requires_all_eight_taps(
        self,
    ):
        t_meas = 1.01e-9
        sp = [125e-12] * 8
        expected = abs(125e-12 - t_meas / 8.0) / t_meas
        self.assertAlmostEqual(
            coverage_report.spacing_error_fraction(sp, t_meas), expected, delta=1e-15
        )
        vals = {f"sp{k}": 125e-12 for k in range(8)}
        del vals["sp4"]
        got, missing = coverage_report.raw_spacings(vals)
        self.assertIsNone(got)
        self.assertEqual(missing, ["sp4"])
        self.assertIsNone(coverage_report.spacing_error_fraction(got, t_meas))


class CommittedRepositoryCoverage(unittest.TestCase):
    def test_clean_checkout_cli_reports_declared_grid_and_committed_no_lock_runs(self):
        md_proc = subprocess.run(
            [sys.executable, "-I", REPORT_CLI],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(md_proc.returncode, 0, md_proc.stderr)
        md = md_proc.stdout

        json_proc = subprocess.run(
            [sys.executable, "-I", REPORT_CLI, "--format", "json"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(json_proc.returncode, 0, json_proc.stderr)
        data = json.loads(json_proc.stdout)

        self.assertTrue(data["simulated_only"])
        self.assertTrue(data["provisional_thresholds"])
        self.assertEqual(len(data["frequencies"]), 1)
        freq = data["frequencies"][0]
        self.assertEqual(freq["freq_hz"], 1e9)
        self.assertEqual(freq["declared_corner_count"], 45)
        dated_corners = {
            (r["corner"]["process"], r["corner"]["Vdd"], r["corner"]["temperature_c"])
            for r in freq["rows"]
            if r["coverage_status"] == coverage_report.STATUS_NO_LOCK
            and r["lock_source"]
            == "sim/lock-time/results/20261207T145221Z/f100.envelope.json"
            and r["phase_source"]
            == "sim/phase/results/20261207T145221Z/f100.envelope.json"
        }
        self.assertEqual(
            dated_corners,
            {
                ("mos_tt", 1.2, 27),
                ("mos_ss", 1.08, 125),
                ("mos_ff", 1.32, -40),
            },
        )

        self.assertIn("SIMULATED", md)
        self.assertIn("provisional", md.lower())
        self.assertIn(AS_RUN_DLL_TOP_SHA, md)
        self.assertIn(AS_RUN_WRAPPER_SHA, md)
        self.assertIn("sim/lock-time/results/20261207T145221Z/f100.envelope.json", md)
        self.assertIn("sim/phase/results/20261207T145221Z/f100.envelope.json", md)
        self.assertIn("Remaining gaps before T1 item 8", md)

    def test_dated_reduced_set_has_three_failures_and_42_untested_corners(self):
        root = dated_run_root(self)
        netlist = root / "design/netlist/dll_top.spice"
        netlist.parent.mkdir(parents=True)
        netlist.write_text("* substituted checkout revision")
        data = coverage_report.build_coverage(root)
        self.assertTrue(
            any("Stale design revision" in gap for gap in data["remaining_gaps"])
        )
        freq = data["frequencies"][0]
        summary = freq["summary"]
        self.assertEqual(summary["declared_corners"], 45)
        self.assertEqual(summary["corners_with_any_record"], 3)
        self.assertEqual(summary["locked_with_spacing"], 0)
        self.assertEqual(summary["no_lock"], 3)
        self.assertEqual(summary["missing_lock_and_phase"], 42)
        self.assertEqual(summary["missing_lock_evidence"], 0)
        self.assertEqual(summary["harness_fault"], 0)
        self.assertEqual(data["inputs"]["input_problems"], [])

        no_lock_rows = [
            r
            for r in freq["rows"]
            if r["coverage_status"] == coverage_report.STATUS_NO_LOCK
        ]
        self.assertEqual(len(no_lock_rows), 3)
        seen_corners = {
            (r["corner"]["process"], r["corner"]["Vdd"], r["corner"]["temperature_c"])
            for r in no_lock_rows
        }
        self.assertEqual(
            seen_corners,
            {("mos_tt", 1.2, 27.0), ("mos_ss", 1.08, 125.0), ("mos_ff", 1.32, -40.0)},
        )
        for row in no_lock_rows:
            self.assertEqual(row["start_state"], "s5b_enable_while_running")
            self.assertEqual(row["lock_status"], "no_lock")
            self.assertEqual(row["phase_status"], "unlocked")
            self.assertIsNone(row["spacing_error_frac"])
            self.assertEqual(row["phase_raw_sp_count"], 8)
            self.assertAlmostEqual(row["measured_period_s"], 1e-9, delta=1e-15)
            self.assertEqual(
                row["lock_source"],
                "sim/lock-time/results/20261207T145221Z/f100.envelope.json",
            )
            self.assertEqual(
                row["phase_source"],
                "sim/phase/results/20261207T145221Z/f100.envelope.json",
            )
            digests = {n["file"]: n["sha256"] for n in row["as_run_netlists"]}
            self.assertEqual(
                digests["design/netlist/dll_top.spice"], AS_RUN_DLL_TOP_SHA
            )
            self.assertEqual(digests["sim/dut/dll_top_bench.spice"], AS_RUN_WRAPPER_SHA)

        self.assertTrue(any("42/45" in g for g in data["remaining_gaps"]))


class SyntheticLockedFixture(unittest.TestCase):
    def test_synthetic_locked_fixture_computes_spacing_error_from_measured_period(self):
        st = make_state("s1_min_rail")
        t_meas = 1.01e-9
        l_corner = make_corner(
            "mos_tt", 1.2, 27, st, lock_sample_measurements(t_meas=t_meas)
        )
        p_corner = make_corner(
            "mos_tt",
            1.2,
            27,
            st,
            phase_measurements(spacings=[125e-12] * 8, sperrs=[0.0] * 8, d8_64=t_meas),
        )
        root = build_synthetic_repo(
            self,
            lock_corners=[l_corner],
            phase_corners=[p_corner],
            lock_states=[st],
            phase_states=[st],
        )

        report = coverage_report.build_coverage(root)
        freq = report["frequencies"][0]
        self.assertEqual(freq["summary"]["locked_with_spacing"], 1)
        self.assertEqual(freq["summary"]["locked_spacing_pass_provisional"], 1)
        self.assertEqual(freq["summary"]["locked_spacing_fail_provisional"], 0)
        self.assertEqual(freq["summary"]["missing_lock_and_phase"], 44)

        row = next(
            r
            for r in freq["rows"]
            if r["coverage_status"] == coverage_report.STATUS_LOCKED_WITH_SPACING
        )
        expected_err = abs(125e-12 - t_meas / 8.0) / t_meas
        self.assertAlmostEqual(row["measured_period_s"], t_meas, delta=1e-18)
        self.assertAlmostEqual(row["spacing_error_frac"], expected_err, delta=1e-15)
        self.assertNotAlmostEqual(row["spacing_error_frac"], 0.0, places=5)
        self.assertTrue(row["provisional_spacing_pass"])

        md = coverage_report.render_markdown(report)
        self.assertIn("locked_with_spacing", md)
        self.assertIn("1010.00", md)
        self.assertIn(f"{100.0 * expected_err:.2f} %", md)
        self.assertIn("pass (provisional)", md)

    def test_synthetic_locked_fixture_grades_against_measured_period_not_stored_sperr(
        self,
    ):
        st = make_state("s1_min_rail")
        t_meas = 1.01e-9
        l_tt = make_corner(
            "mos_tt", 1.2, 27, st, lock_sample_measurements(t_meas=t_meas)
        )
        l_ss = make_corner(
            "mos_ss", 1.08, 125, st, lock_sample_measurements(t_meas=t_meas)
        )
        sp_pass = [146e-12] + [126.25e-12] * 7
        sp_fail = [150e-12] + [126.25e-12] * 7
        p_tt = make_corner(
            "mos_tt",
            1.2,
            27,
            st,
            phase_measurements(
                spacings=sp_pass, sperrs=[0.021] + [0.00125] * 7, d8_64=t_meas
            ),
        )
        p_ss = make_corner(
            "mos_ss",
            1.08,
            125,
            st,
            phase_measurements(spacings=sp_fail, sperrs=[0.015] * 8, d8_64=t_meas),
        )
        root = build_synthetic_repo(
            self,
            lock_corners=[l_tt, l_ss],
            phase_corners=[p_tt, p_ss],
            lock_states=[st],
            phase_states=[st],
        )

        report = coverage_report.build_coverage(root)
        freq = report["frequencies"][0]
        self.assertEqual(freq["summary"]["locked_with_spacing"], 2)
        self.assertEqual(freq["summary"]["locked_spacing_pass_provisional"], 1)
        self.assertEqual(freq["summary"]["locked_spacing_fail_provisional"], 1)

        by_proc = {
            r["corner"]["process"]: r
            for r in freq["rows"]
            if r["coverage_status"] == coverage_report.STATUS_LOCKED_WITH_SPACING
        }
        self.assertTrue(by_proc["mos_tt"]["provisional_spacing_pass"])
        self.assertAlmostEqual(
            by_proc["mos_tt"]["spacing_error_frac"],
            abs(146e-12 - t_meas / 8.0) / t_meas,
            delta=1e-15,
        )
        self.assertFalse(by_proc["mos_ss"]["provisional_spacing_pass"])
        self.assertAlmostEqual(
            by_proc["mos_ss"]["spacing_error_frac"],
            abs(150e-12 - t_meas / 8.0) / t_meas,
            delta=1e-15,
        )


class SyntheticNoLockAndFailureCases(unittest.TestCase):
    def test_sample_and_rail_limits_match_the_bench(self):
        st = make_state()
        window = {"samples": True, "j_end": 16}
        for delay, settled in ((980e-12, True), (980e-12 - 1e-18, False)):
            vals = {"te_16": 16e-9, "ds_16": delay, "perr": 0}
            self.assertIs(dllbench.lock_time(1e-9, st, vals, 0.02, 16) is not None, settled)
            self.assertEqual(
                coverage_report._lock_sample_evidence(vals, st, 1e-9, 0.02, window),
                ([], not settled),
            )
        vals = phase_measurements(rail_lo=1.15, rail_hi=1.2 - 1.15)
        facts = dllbench.grade_corner("phase", 1e-9, st, vals, 0.02)
        self.assertFalse(facts["row8_pass"])
        self.assertEqual(coverage_report._lock_predicate_failures(facts, vals, 0.02), ["on_rail"])

    def test_failed_acquisition_cannot_appear_as_zero_spacing_error(self):
        st = make_state("s1_min_rail")
        cases = [
            (
                "window_perr_high",
                lock_sample_measurements(
                    t_meas=1e-9, perr=0.25, lock_at=None, lock_rise=None, lock_end=0.0
                ),
                {},
            ),
            (
                "false_lock_2T",
                lock_sample_measurements(
                    t_meas=1e-9, perr=0.0, d8_64=2.0e-9, lock_end=0.0
                ),
                {"d8_64": 2.0e-9},
            ),
            (
                "parked_on_rail",
                lock_sample_measurements(
                    t_meas=1e-9, perr=0.001, rail_hi=0.01, lock_end=0.0
                ),
                {"rail_hi": 0.01},
            ),
            (
                "phase_run_unlocked",
                lock_sample_measurements(t_meas=1e-9),
                {"perr": 0.25, "lock_end": 0.0},
            ),
        ]
        for label, lock_vals, phase_over in cases:
            with self.subTest(label=label):
                l_stat = "pass" if label == "phase_run_unlocked" else "fail"
                p_stat = "fail" if label == "phase_run_unlocked" else "pass"
                l_corner = make_corner("mos_tt", 1.2, 27, st, lock_vals, status=l_stat)
                p_kw = {"spacings": [125e-12] * 8, "sperrs": [0.0] * 8, "d8_64": 1e-9}
                p_kw.update(phase_over)
                p_vals = phase_measurements(**p_kw)
                p_corner = make_corner("mos_tt", 1.2, 27, st, p_vals, status=p_stat)
                root = build_synthetic_repo(
                    self,
                    lock_corners=[l_corner],
                    phase_corners=[p_corner],
                    lock_states=[st],
                    phase_states=[st],
                    lock_env_kw={"status": l_stat},
                    phase_env_kw={"status": p_stat},
                )
                report = coverage_report.build_coverage(root)
                freq = report["frequencies"][0]
                self.assertEqual(freq["summary"]["locked_with_spacing"], 0)
                self.assertEqual(freq["summary"]["no_lock"], 1)
                row = next(
                    r
                    for r in freq["rows"]
                    if r["corner"]["process"] == "mos_tt"
                    and r["corner"]["Vdd"] == 1.2
                    and r["corner"]["temperature_c"] == 27.0
                )
                self.assertEqual(row["coverage_status"], coverage_report.STATUS_NO_LOCK)
                self.assertIsNone(row["spacing_error_frac"])
                md = coverage_report.render_markdown(report)
                tt_line = next(
                    line for line in md.splitlines() if "mos_tt / 1.2 V / 27 C" in line
                )
                cells = [c.strip() for c in tt_line.strip("|").split("|")]
                self.assertEqual(cells[9], "-")
                self.assertNotIn("0.00 %", cells[9])

    def test_late_lock_retains_spacing_and_reports_missed_deadline(self):
        st = make_state()
        lock = make_corner(
            "mos_tt",
            1.2,
            27,
            st,
            lock_sample_measurements(t_meas=1e-9, lock_at=1200, lock_rise=1328),
            status="fail",
        )
        phase = make_corner("mos_tt", 1.2, 27, st, phase_measurements())
        root = build_synthetic_repo(
            self,
            lock_corners=[lock],
            phase_corners=[phase],
            lock_env_kw={"status": "fail"},
        )
        report = coverage_report.build_coverage(root)
        freq = report["frequencies"][0]
        self.assertEqual(freq["summary"]["no_lock"], 0)
        self.assertEqual(freq["summary"]["lock_deadline_missed"], 1)
        self.assertEqual(freq["summary"]["locked_with_spacing"], 1)
        row = next(r for r in freq["rows"] if r["lock_source"])
        self.assertEqual(row["lock_status"], "locked")
        self.assertEqual(row["lock_deadline_status"], "missed")
        self.assertAlmostEqual(row["lock_time_s"], 1.19905e-6, delta=1e-15)
        self.assertAlmostEqual(row["spacing_error_frac"], 0.0, places=12)
        self.assertTrue(row["provisional_spacing_pass"])
        self.assertIn("Row 7 deadline misses", coverage_report.render_markdown(report))


class InputRemovalAndSubstitution(unittest.TestCase):
    def _locked_fixture(self):
        st = make_state("s1_min_rail")
        l_corner = make_corner(
            "mos_tt", 1.2, 27, st, lock_sample_measurements(t_meas=1.01e-9)
        )
        p_corner = make_corner(
            "mos_tt",
            1.2,
            27,
            st,
            phase_measurements(spacings=[125e-12] * 8, d8_64=1.01e-9),
        )
        return build_synthetic_repo(
            self,
            lock_corners=[l_corner],
            phase_corners=[p_corner],
            lock_states=[st],
            phase_states=[st],
        )

    def test_removing_phase_envelope_exposes_locked_missing_phase(self):
        root = self._locked_fixture()
        os.remove(
            os.path.join(
                root,
                "sim",
                "phase",
                "results",
                "20261213T000000Z",
                "f100.envelope.json",
            )
        )
        report = coverage_report.build_coverage(root)
        freq = report["frequencies"][0]
        self.assertEqual(freq["summary"]["locked_with_spacing"], 0)
        self.assertEqual(freq["summary"]["locked_missing_phase"], 1)
        self.assertTrue(
            any("f100.envelope.json" in p for p in report["inputs"]["input_problems"])
        )
        row = next(
            r
            for r in freq["rows"]
            if r["coverage_status"] == coverage_report.STATUS_LOCKED_MISSING_PHASE
        )
        self.assertEqual(row["lock_status"], "locked")
        self.assertEqual(row["phase_status"], "missing")
        self.assertIsNone(row["spacing_error_frac"])

    def test_removing_lock_time_envelope_prevents_phase_only_lock_credit(self):
        root = self._locked_fixture()
        os.remove(
            os.path.join(
                root,
                "sim",
                "lock-time",
                "results",
                "20261213T000000Z",
                "f100.envelope.json",
            )
        )
        report = coverage_report.build_coverage(root)
        freq = report["frequencies"][0]
        self.assertEqual(freq["summary"]["locked_with_spacing"], 0)
        self.assertEqual(freq["summary"]["missing_lock_evidence"], 1)
        self.assertTrue(
            any("lock-time" in p for p in report["inputs"]["input_problems"])
        )
        row = next(
            r
            for r in freq["rows"]
            if r["coverage_status"] == coverage_report.STATUS_MISSING_LOCK
        )
        self.assertEqual(row["lock_status"], "missing")
        self.assertIsNone(row["spacing_error_frac"])

    def test_removing_single_raw_sp_measurement_stays_distinct_from_no_lock(self):
        st = make_state("s1_min_rail")
        l_corner = make_corner(
            "mos_tt", 1.2, 27, st, lock_sample_measurements(t_meas=1.01e-9)
        )
        p_corner = make_corner(
            "mos_tt",
            1.2,
            27,
            st,
            phase_measurements(spacings=[125e-12] * 8, d8_64=1.01e-9, drop_sp=("sp4",)),
        )
        root = build_synthetic_repo(
            self,
            lock_corners=[l_corner],
            phase_corners=[p_corner],
            lock_states=[st],
            phase_states=[st],
        )

        report = coverage_report.build_coverage(root)
        freq = report["frequencies"][0]
        self.assertEqual(freq["summary"]["locked_with_spacing"], 0)
        self.assertEqual(freq["summary"]["locked_missing_phase_measurements"], 1)
        self.assertEqual(freq["summary"]["no_lock"], 0)
        row = next(
            r
            for r in freq["rows"]
            if r["coverage_status"] == coverage_report.STATUS_LOCKED_MISSING_PHASE_MEAS
        )
        self.assertEqual(row["missing_sp"], ["sp4"])
        self.assertIsNone(row["spacing_error_frac"])

    def test_single_te_timestamp_withholds_spacing_error_without_configured_period_fallback(
        self,
    ):
        st = make_state("s1_min_rail")
        l_vals = lock_sample_measurements(
            t_meas=1.01e-9, j_end=496, lock_at=496, lock_rise=None, te_cycles=(496,)
        )
        l_corner = make_corner("mos_tt", 1.2, 27, st, l_vals)
        p_corner = make_corner(
            "mos_tt",
            1.2,
            27,
            st,
            phase_measurements(spacings=[125e-12] * 8, sperrs=[0.0] * 8, d8_64=1.01e-9),
        )
        root = build_synthetic_repo(
            self,
            lock_corners=[l_corner],
            phase_corners=[p_corner],
            lock_states=[st],
            phase_states=[st],
            lock_manifest_kw={"j_end": 496},
            phase_manifest_kw={"j_end": 496},
        )

        report = coverage_report.build_coverage(root)
        freq = report["frequencies"][0]
        self.assertEqual(freq["summary"]["locked_with_spacing"], 0)
        self.assertEqual(freq["summary"]["locked_missing_measured_period"], 1)
        row = next(
            r
            for r in freq["rows"]
            if r["coverage_status"] == coverage_report.STATUS_LOCKED_MISSING_PERIOD
        )
        self.assertIsNone(row["measured_period_s"])
        self.assertIsNone(row["spacing_error_frac"])

    def test_substituting_phase_netlist_digest_prevents_combining(self):
        st = make_state("s1_min_rail")
        l_corner = make_corner(
            "mos_tt", 1.2, 27, st, lock_sample_measurements(t_meas=1.01e-9)
        )
        p_corner = make_corner(
            "mos_tt",
            1.2,
            27,
            st,
            phase_measurements(spacings=[125e-12] * 8, d8_64=1.01e-9),
        )
        root = build_synthetic_repo(
            self,
            lock_corners=[l_corner],
            phase_corners=[p_corner],
            lock_states=[st],
            phase_states=[st],
            phase_manifest_kw={"dll_sha": "d" * 64},
        )

        report = coverage_report.build_coverage(root)
        freq = report["frequencies"][0]
        self.assertEqual(freq["summary"]["locked_with_spacing"], 0)
        self.assertEqual(freq["summary"]["locked_missing_phase"], 1)
        self.assertEqual(freq["summary"]["missing_lock_evidence"], 1)
        self.assertTrue(freq["compatibility_mismatches"])

    def test_substituting_phase_envelope_staged_netlist_prevents_combining(self):
        st = make_state("s1_min_rail")
        l_corner = make_corner(
            "mos_tt", 1.2, 27, st, lock_sample_measurements(t_meas=1.01e-9)
        )
        p_corner = make_corner(
            "mos_tt",
            1.2,
            27,
            st,
            phase_measurements(spacings=[125e-12] * 8, d8_64=1.01e-9),
        )
        root = build_synthetic_repo(
            self,
            lock_corners=[l_corner],
            phase_corners=[p_corner],
            lock_states=[st],
            phase_states=[st],
            phase_env_kw={"staged_sha": "e" * 64},
        )

        report = coverage_report.build_coverage(root)
        freq = report["frequencies"][0]
        self.assertEqual(freq["summary"]["locked_with_spacing"], 0)
        self.assertEqual(freq["summary"]["locked_missing_phase"], 1)
        self.assertEqual(freq["summary"]["missing_lock_evidence"], 1)

    def test_retries_preserve_each_outcome_and_source(self):
        for bench in ("lock-time", "phase"):
            with self.subTest(bench=bench):
                root = self._locked_fixture()
                first = os.path.join(root, "sim", bench, "results", "20261213T000000Z")
                later_stamp = "20261213T010000Z"
                shutil.copytree(
                    first, os.path.join(os.path.dirname(first), later_stamp)
                )
                first_env_path = os.path.join(first, "f100.envelope.json")
                with open(first_env_path, encoding="utf-8") as fh:
                    env = json.load(fh)
                next(
                    m for m in env["corners"][0]["measurements"] if m["name"] == "perr"
                )["value"] = 0.25
                write_json(first_env_path, env)
                report = coverage_report.build_coverage(root)
                freq = report["frequencies"][0]
                self.assertEqual(freq["summary"]["no_lock"], 1)
                self.assertEqual(freq["summary"]["locked_with_spacing"], 0)
                source_key = "lock_source" if bench == "lock-time" else "phase_source"
                rows = [r for r in freq["rows"] if r[source_key]]
                self.assertEqual(len(rows), 2)
                self.assertEqual(rows[0]["coverage_status"], "no_lock")
                self.assertIn("20261213T000000Z", rows[0][source_key])
                self.assertIn(later_stamp, rows[1][source_key])
                self.assertIsNone(rows[1]["spacing_error_frac"])

                other_bench = "phase" if bench == "lock-time" else "lock-time"
                other_results = os.path.join(root, "sim", other_bench, "results")
                shutil.copytree(
                    os.path.join(other_results, "20261213T000000Z"),
                    os.path.join(other_results, later_stamp),
                )
                freq = coverage_report.build_coverage(root)["frequencies"][0]
                self.assertEqual(freq["summary"]["no_lock"], 1)
                self.assertEqual(freq["summary"]["locked_with_spacing"], 1)
                passed = next(r for r in freq["rows"] if r["provisional_spacing_pass"])
                self.assertIn(later_stamp, passed["lock_source"])
                self.assertIn(later_stamp, passed["phase_source"])

    def test_partial_dut_identity_cannot_earn_spacing_credit(self):
        for missing in (
            "source digest",
            "source entry",
            "staged closure",
            "staged digest",
        ):
            with self.subTest(missing=missing):
                root = self._locked_fixture()
                for bench in ("lock-time", "phase"):
                    run = os.path.join(
                        root, "sim", bench, "results", "20261213T000000Z"
                    )
                    manifest_path = os.path.join(run, "manifest.json")
                    env_path = os.path.join(run, "f100.envelope.json")
                    with open(manifest_path, encoding="utf-8") as fh:
                        manifest = json.load(fh)
                    with open(env_path, encoding="utf-8") as fh:
                        env = json.load(fh)
                    if missing == "source digest":
                        del manifest["dut_netlists"][1]["sha256"]
                    elif missing == "source entry":
                        manifest["dut_netlists"].pop()
                    elif missing == "staged closure":
                        del env["environment"]["netlist_closure"]
                    else:
                        del env["environment"]["netlist_closure"][-1]["sha256"]
                    write_json(manifest_path, manifest)
                    write_json(env_path, env)
                report = coverage_report.build_coverage(root)
                freq = report["frequencies"][0]
                self.assertEqual(freq["summary"]["locked_with_spacing"], 0)
                self.assertFalse(
                    any(r["provisional_spacing_pass"] for r in freq["rows"])
                )
                self.assertTrue(
                    any("DUT identity" in p for p in report["inputs"]["input_problems"])
                )

    def test_missing_lock_inputs_are_incomplete_evidence(self):
        for bench, prefix, status in (
            ("lock-time", "te_", "incomplete_lock_evidence"),
            ("lock-time", "ds_1984", "incomplete_lock_evidence"),
            ("lock-time", "ds_1008", "incomplete_lock_evidence"),
            ("lock-time", "vcpp", "incomplete_lock_evidence"),
            ("phase", "vcpp", "locked_missing_phase_measurements"),
            ("phase", "rail_hi", "locked_missing_phase_measurements"),
        ):
            with self.subTest(bench=bench, missing=prefix):
                root = self._locked_fixture()
                path = os.path.join(
                    root,
                    "sim",
                    bench,
                    "results",
                    "20261213T000000Z",
                    "f100.envelope.json",
                )
                with open(path, encoding="utf-8") as fh:
                    env = json.load(fh)
                measurements = env["corners"][0]["measurements"]
                env["corners"][0]["measurements"] = [
                    m for m in measurements if not m["name"].startswith(prefix)
                ]
                write_json(path, env)
                report = coverage_report.build_coverage(root)
                freq = report["frequencies"][0]
                self.assertEqual(freq["summary"]["no_lock"], 0)
                self.assertEqual(freq["summary"][status], 1)
                row = next(r for r in freq["rows"] if r["coverage_status"] == status)
                self.assertIsNone(row["spacing_error_frac"])
                self.assertIsNone(row["provisional_spacing_pass"])
                self.assertEqual(freq["summary"]["lock_deadline_missed"], 0)
                self.assertTrue(
                    any(
                        prefix in p and bench in p
                        for p in report["inputs"]["input_problems"]
                    )
                )

    def test_measured_failure_survives_a_missing_predicate_reading(self):
        st = make_state()
        cases = (
            ("lock-time", "perr", 0.25, "d8_64", "perr="),
            ("phase", "perr", 0.25, "d8_64", "perr="),
            ("lock-time", "vcpp", 0.1, "perr", "vcpp="),
            ("phase", "d8_64", 2e-9, "vcpp", "delay="),
            ("phase", "rail_hi", 0.01, "rail_lo", "on_rail"),
            ("lock-time", "ds_1984", 0.5e-9, "vcpp", "no_lock_time"),
        )
        for bench, failed, value, missing, reason in cases:
            with self.subTest(bench=bench, failed=failed, missing=missing):
                lock = lock_sample_measurements()
                phase = phase_measurements()
                affected = lock if bench == "lock-time" else phase
                affected[failed] = value
                del affected[missing]
                report = coverage_report.build_coverage(
                    build_synthetic_repo(
                        self,
                        lock_corners=[make_corner("mos_tt", 1.2, 27, st, lock)],
                        phase_corners=[make_corner("mos_tt", 1.2, 27, st, phase)],
                    )
                )
                freq = report["frequencies"][0]
                self.assertEqual(freq["summary"]["no_lock"], 1)
                row = next(r for r in freq["rows"] if r["lock_source"])
                if bench == "lock-time":
                    self.assertEqual(row["lock_status"], "no_lock")
                    self.assertIn(missing, row["missing_lock_inputs"])
                else:
                    self.assertEqual(row["phase_status"], "unlocked")
                    self.assertIn(missing, row["missing_phase_lock_inputs"])
                self.assertTrue(any(reason in r for r in row["lock_failure_reasons"]))
                self.assertTrue(
                    any(
                        f"/{bench}/" in p and f"measurements: {missing}" in p
                        for p in report["inputs"]["input_problems"]
                    )
                )
                self.assertIsNone(row["spacing_error_frac"])
                self.assertIsNone(row["provisional_spacing_pass"])

    def test_substituting_start_state_prevents_combining(self):
        st_lock = make_state("s1_min_rail", vic=1.0)
        st_phase = make_state(
            "s5b_enable_while_running", vic=-1.0, vton=200.0, ref_ns=200.0
        )
        l_corner = make_corner(
            "mos_tt", 1.2, 27, st_lock, lock_sample_measurements(t_meas=1.01e-9)
        )
        p_corner = make_corner(
            "mos_tt",
            1.2,
            27,
            st_phase,
            phase_measurements(spacings=[125e-12] * 8, d8_64=1.01e-9),
        )
        root = build_synthetic_repo(
            self,
            lock_corners=[l_corner],
            phase_corners=[p_corner],
            lock_states=[st_lock],
            phase_states=[st_phase],
        )

        report = coverage_report.build_coverage(root)
        freq = report["frequencies"][0]
        self.assertEqual(freq["summary"]["locked_with_spacing"], 0)
        self.assertEqual(freq["summary"]["locked_missing_phase"], 1)
        self.assertEqual(freq["summary"]["missing_lock_evidence"], 1)
        self.assertTrue(freq["compatibility_mismatches"])

    def test_substituting_frequency_prevents_matching_intended_frequency(self):
        st = make_state("s1_min_rail")
        l_corner = make_corner(
            "mos_tt", 1.2, 27, st, lock_sample_measurements(t_meas=1.01e-9)
        )
        p_corner = make_corner(
            "mos_tt",
            1.2,
            27,
            st,
            phase_measurements(spacings=[250e-12] * 8, d8_64=2e-9),
        )
        root = build_synthetic_repo(
            self,
            lock_corners=[l_corner],
            phase_corners=[p_corner],
            lock_states=[st],
            phase_states=[st],
            phase_manifest_kw={"freq_hz": 5e8, "period_s": 2e-9},
        )

        report = coverage_report.build_coverage(root, freqs_hz=[1e9])
        freq = report["frequencies"][0]
        self.assertEqual(freq["summary"]["locked_with_spacing"], 0)
        self.assertEqual(freq["summary"]["locked_missing_phase"], 1)

    def test_relabelled_archived_stimulus_cannot_count_at_500_mhz(self):
        root = dated_run_root(self)
        for path in (root / "sim").glob("*/results/*/manifest.json"):
            manifest = json.loads(path.read_text())
            manifest["f0_hz"] = 5e8
            manifest["requests"][0].update(freq_hz=5e8, period_s=2e-9)
            write_json(path, manifest)

        report = coverage_report.build_coverage(root, freqs_hz=[5e8])
        summary = report["frequencies"][0]["summary"]
        self.assertEqual(summary["corners_with_any_record"], 0)
        self.assertEqual(summary["no_lock"], 0)
        for bench in ("phase", "lock-time"):
            self.assertTrue(
                any(
                    f"/{bench}/" in p and "stimulus" in p and "1 ns" in p
                    for p in report["inputs"]["input_problems"]
                )
            )

    def test_archived_request_rejects_relabeled_pvt_in_either_bench(self):
        for bench in ("phase", "lock-time"):
            for field, value in (
                ("process", "mos_sf"),
                ("Vdd", 1.32),
                ("temperature_c", -40),
            ):
                with self.subTest(bench=bench, field=field):
                    root = dated_run_root(self)
                    path = (
                        root
                        / "sim"
                        / bench
                        / "results/20261207T145221Z/f100.envelope.json"
                    )
                    env = json.loads(path.read_text())
                    corner = env["corners"][0]
                    target = corner["supply_v"] if field == "Vdd" else corner
                    target[field] = value
                    write_json(path, env)

                    report = coverage_report.build_coverage(root)
                    freq = report["frequencies"][0]
                    self.assertEqual(freq["summary"]["corners_with_any_record"], 3)
                    source = "phase_source" if bench == "phase" else "lock_source"
                    self.assertEqual(
                        {r["corner"]["process"] for r in freq["rows"] if r[source]},
                        {"mos_ss", "mos_ff"},
                    )
                    self.assertTrue(
                        any(
                            corner["corner_id"] in problem
                            and f"/{bench}/" in problem
                            and "f100.request.json" in problem
                            for problem in report["inputs"]["input_problems"]
                        )
                    )

    def test_archived_grid_crosses_process_and_temperature_with_zipped_supply_rows(
        self,
    ):
        root = Path(self._locked_fixture())
        run = next((root / "sim/phase/results").iterdir())
        grid = {
            "process": ["mos_ss", "mos_tt"],
            "temperature_c": [-40, 27],
            "supply_v": {"Vdd": [1.08, 1.2], "vic": [0.0, 1.0]},
        }
        path = run / "requests/f100.request.json"
        write_json(path, {"corners": grid})
        self.assertEqual(
            coverage_report.build_coverage(root)["frequencies"][0]["summary"][
                "locked_with_spacing"
            ],
            1,
        )
        # The requested Vdd and initial condition now appear only on different rows.
        grid["supply_v"]["vic"].reverse()
        write_json(path, {"corners": grid})
        report = coverage_report.build_coverage(root)
        self.assertEqual(report["frequencies"][0]["summary"]["locked_missing_phase"], 1)
        self.assertTrue(
            any("f100.request.json" in p for p in report["inputs"]["input_problems"])
        )

    def test_archived_process_sections_gate_pairing_in_both_request_forms(self):
        st = make_state()
        points = [
            ("mos_tt", 1.2, 27),
            ("mos_ss", 1.2, 27),
        ]
        for form in ("units", "process"):
            root = Path(
                build_synthetic_repo(
                    self,
                    lock_corners=[
                        make_corner(*point, st, lock_sample_measurements())
                        for point in points
                    ],
                    phase_corners=[
                        make_corner(*point, st, phase_measurements())
                        for point in points
                    ],
                )
            )
            paths = {}
            for bench in ("lock-time", "phase"):
                run = root / "sim" / bench / "results/20261213T000000Z"
                manifest_path = run / "manifest.json"
                manifest = json.loads(manifest_path.read_text())
                manifest.update(sections=gridspec.PASSIVES, corners_per_state=2)
                write_json(manifest_path, manifest)
                paths[bench] = run / "requests/f100.request.json"

            tt, ss = (
                gridspec.process_bundle(process, gridspec.PASSIVES)
                for process, _, _ in points
            )
            supply = dict(st["ic"], Vdd=1.2)
            if form == "units":
                grid = {
                    "units": [
                        {"process": process, "supply_v": supply, "temperature_c": 27}
                        for process in (tt, ss)
                    ]
                }
            else:
                grid = {
                    "process": [tt, ss],
                    "temperature_c": [27],
                    "supply_v": {axis: [value] for axis, value in supply.items()},
                }
            request = {"corners": grid}
            for path in paths.values():
                write_json(path, request)
            report = coverage_report.build_coverage(root)
            self.assertEqual(report["inputs"]["input_problems"], [])
            self.assertEqual(
                report["frequencies"][0]["summary"]["locked_with_spacing"], 2
            )

            valid_sections = tt["sections"]
            for bench, path in paths.items():
                for sections in (
                    ["mos_ss", *valid_sections[1:]],
                    valid_sections[:-1],
                    None,
                ):
                    with self.subTest(form=form, bench=bench, sections=sections):
                        tt["sections"] = sections
                        write_json(path, request)
                        report = coverage_report.build_coverage(root)
                        freq = report["frequencies"][0]
                        self.assertEqual(freq["summary"]["locked_with_spacing"], 1)
                        rows = {
                            row["corner"]["process"]: row
                            for row in freq["rows"]
                            if row["lock_source"] or row["phase_source"]
                        }
                        source = (
                            "lock_source" if bench == "lock-time" else "phase_source"
                        )
                        self.assertIsNone(rows["mos_tt"][source])
                        self.assertIsNone(rows["mos_tt"]["provisional_spacing_pass"])
                        self.assertTrue(rows["mos_ss"]["provisional_spacing_pass"])
                        self.assertTrue(
                            any(
                                str(path.relative_to(root)) in problem
                                and "mos_tt/Vdd=1.200" in problem
                                and "sections" in problem
                                for problem in report["inputs"]["input_problems"]
                            )
                        )
                tt["sections"] = valid_sections
                write_json(path, request)

    def test_measured_clock_contradiction_excludes_only_the_affected_sample(self):
        st = make_state()
        root = build_synthetic_repo(
            self,
            lock_corners=[
                make_corner(
                    "mos_tt", 1.2, 27, st, lock_sample_measurements(t_meas=2e-9)
                ),
                make_corner(
                    "mos_ss", 1.2, 27, st, lock_sample_measurements(t_meas=1.01e-9)
                ),
            ],
            phase_corners=[],
            write_phase=False,
        )
        report = coverage_report.build_coverage(root, tol_override=2.0)
        summary = report["frequencies"][0]["summary"]
        self.assertEqual(summary["corners_with_any_record"], 1)
        self.assertEqual(summary["locked_missing_phase"], 1)
        self.assertTrue(
            any(
                "mos_tt" in p and "measured" in p and "2 ns" in p
                for p in report["inputs"]["input_problems"]
            )
        )

    def test_aliases_cover_only_recorded_canonical_stimuli(self):
        root = Path(scratch_dir(self))
        sim = root / "sim"
        sim.mkdir()
        for name in ("bench-rows.json", "corners.json"):
            shutil.copy2(Path(SIM) / name, sim / name)
        run = sim / "lock-time/results/synthetic"
        subprocess.run(
            [
                sys.executable,
                "-I",
                os.path.join(HARNESS, "dllbench.py"),
                "build",
                os.path.join(SIM, "lock-time"),
                str(run),
                "--dut",
                os.path.join(SIM, "dut", "dll_top.json"),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        for req in json.loads((run / "manifest.json").read_text())["requests"]:
            corners = [
                make_corner("mos_tt", 1.2, 27, st, lock_sample_measurements())
                for st in req["states"]
            ]
            env = make_envelope(corners, bench="lock-time")
            for entry in env["environment"]["netlist_closure"]:
                path = run / "decks" / entry["path"].split("/decks/")[1]
                entry.update(
                    path=str(path.relative_to(root)),
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                )
            write_json(run / f"{req['tag']}.envelope.json", env)
        report = coverage_report.build_coverage(root)
        freq = report["frequencies"][0]
        attempts = [r for r in freq["rows"] if r["lock_source"]]
        self.assertEqual(len(attempts), 7)
        self.assertEqual(set(freq["covered_start_states"]), set(dllbench.STATES))
        aliases = {
            a: r["start_state"] for r in attempts for a in r["start_state_aliases"]
        }
        self.assertEqual(
            aliases, {"s4a_half_T": "s1_min_rail", "s4b_one_and_half_T": "s3_mid"}
        )
        self.assertFalse(
            any("Start-state coverage gap" in g for g in report["remaining_gaps"])
        )
        markdown = coverage_report.render_markdown(report)
        for alias in aliases:
            self.assertIn(alias, markdown)

        # The late-clock request also declares both aliases, but neither
        # canonical stimulus ran in that request.
        (run / "f100.envelope.json").unlink()
        report = coverage_report.build_coverage(root)
        self.assertEqual(
            report["frequencies"][0]["covered_start_states"], ["s5d_clock_late"]
        )

    def test_substituting_standin_or_errored_corner_cannot_earn_credit(self):
        st = make_state("s1_min_rail")
        l_corner = make_corner(
            "mos_tt", 1.2, 27, st, lock_sample_measurements(t_meas=1.01e-9)
        )
        p_corner = make_corner(
            "mos_tt",
            1.2,
            27,
            st,
            phase_measurements(spacings=[125e-12] * 8, d8_64=1.01e-9),
        )
        root_standin = build_synthetic_repo(
            self,
            lock_corners=[l_corner],
            phase_corners=[p_corner],
            lock_states=[st],
            phase_states=[st],
            lock_manifest_kw={"stand_in": True},
            phase_manifest_kw={"stand_in": True},
        )
        rep_si = coverage_report.build_coverage(root_standin)
        self.assertEqual(rep_si["frequencies"][0]["summary"]["locked_with_spacing"], 0)
        self.assertEqual(
            rep_si["frequencies"][0]["summary"]["missing_lock_and_phase"], 45
        )
        self.assertTrue(rep_si["inputs"]["skipped_runs"])

        err_corner = make_corner(
            "mos_tt",
            1.2,
            27,
            st,
            lock_sample_measurements(t_meas=1.01e-9),
            status="error",
            diagnostics=[
                {"severity": "error", "code": "sim_abort", "message": "aborted"}
            ],
            engine_exit_code=1,
        )
        root_err = build_synthetic_repo(
            self,
            lock_corners=[err_corner],
            phase_corners=[p_corner],
            lock_states=[st],
            phase_states=[st],
            lock_env_kw={"status": "error", "errored": 1},
        )
        rep_err = coverage_report.build_coverage(root_err)
        self.assertEqual(rep_err["frequencies"][0]["summary"]["locked_with_spacing"], 0)
        self.assertEqual(rep_err["frequencies"][0]["summary"]["harness_fault"], 1)

    def test_corner_faults_leave_other_corners_gradable(self):
        st = make_state()
        for bench in ("lock-time", "phase"):
            for fault in ("engine error", "duplicate measurement"):
                with self.subTest(bench=bench, fault=fault):
                    lock = [
                        make_corner(process, vdd, temp, st, lock_sample_measurements())
                        for process, vdd, temp in (
                            ("mos_tt", 1.2, 27),
                            ("mos_ss", 1.08, 125),
                        )
                    ]
                    phase = [
                        make_corner(process, vdd, temp, st, phase_measurements())
                        for process, vdd, temp in (
                            ("mos_tt", 1.2, 27),
                            ("mos_ss", 1.08, 125),
                        )
                    ]
                    bad = (lock if bench == "lock-time" else phase)[1]
                    overrides = {}
                    if fault == "engine error":
                        bad.update(status="error", engine_exit_code=1, measurements=[])
                        env_kw = {"status": "error", "errored": 1}
                        overrides[
                            "lock_env_kw" if bench == "lock-time" else "phase_env_kw"
                        ] = env_kw
                        diagnostic = "status=error passed=1/2"
                    else:
                        duplicate = next(
                            m for m in bad["measurements"] if m["name"] == "vcpp"
                        )
                        bad["measurements"].append(duplicate)
                        diagnostic = "duplicate measurement 'vcpp'"
                    report = coverage_report.build_coverage(
                        build_synthetic_repo(
                            self, lock_corners=lock, phase_corners=phase, **overrides
                        )
                    )
                    freq = report["frequencies"][0]
                    self.assertEqual(freq["summary"]["harness_fault"], 1)
                    self.assertEqual(freq["summary"]["locked_with_spacing"], 1)
                    rows = {
                        r["corner"]["process"]: r
                        for r in freq["rows"]
                        if r["lock_source"]
                    }
                    self.assertEqual(rows["mos_ss"]["coverage_status"], "harness_fault")
                    self.assertIsNone(rows["mos_ss"]["spacing_error_frac"])
                    self.assertEqual(rows["mos_tt"]["faults"], [])
                    self.assertTrue(rows["mos_tt"]["provisional_spacing_pass"])
                    self.assertTrue(
                        any(diagnostic in p for p in report["inputs"]["input_problems"])
                    )

    def test_acquisition_failure_and_companion_fault_both_count(self):
        for bench in ("phase", "lock-time"):
            with self.subTest(faulted=bench):
                root = dated_run_root(self)
                path = (
                    root / "sim" / bench / "results/20261207T145221Z/f100.envelope.json"
                )
                env = json.loads(path.read_text())
                bad = next(c for c in env["corners"] if c["process"] == "mos_ss")
                bad.update(status="error", engine_exit_code=1, measurements=[])
                env.update(status="error", errored=1, failed=env["failed"] - 1)
                write_json(path, env)

                report = coverage_report.build_coverage(root)
                freq = report["frequencies"][0]
                self.assertEqual(freq["summary"]["no_lock"], 3)
                self.assertEqual(freq["summary"]["harness_fault"], 1)
                row = next(
                    r for r in freq["rows"] if r["coverage_status"] == "harness_fault"
                )
                self.assertEqual(
                    (row["lock_status"], row["phase_status"]),
                    ("no_lock", "harness_fault")
                    if bench == "phase"
                    else ("harness_fault", "unlocked"),
                )
                self.assertIsNone(row["spacing_error_frac"])
                self.assertTrue(
                    any(
                        "3 attempt(s) failed lock" in g
                        for g in report["remaining_gaps"]
                    )
                )
                self.assertTrue(
                    any(
                        "1 row(s) had simulator/harness faults" in g
                        for g in report["remaining_gaps"]
                    )
                )

    def test_request_fault_counts_without_inventing_corner_records(self):
        for bench in ("lock-time", "phase"):
            with self.subTest(bench=bench):
                root = dated_run_root(self)
                path = (
                    root / "sim" / bench / "results/20261207T145221Z/f100.envelope.json"
                )
                write_json(
                    path,
                    {"error": {"code": "batch_no_capacity", "message": "no capacity"}},
                )

                report = coverage_report.build_coverage(root, freqs_hz=[1e9, 5e8])
                freq, other = report["frequencies"]
                self.assertEqual(freq["summary"]["request_faults"], 1)
                self.assertEqual(other["summary"]["request_faults"], 0)
                self.assertEqual(freq["summary"]["harness_fault"], 0)
                self.assertEqual(freq["summary"]["no_lock"], 3)
                self.assertEqual(freq["summary"]["corners_with_any_record"], 3)
                source = "lock_source" if bench == "lock-time" else "phase_source"
                self.assertTrue(all(row[source] is None for row in freq["rows"]))
                self.assertTrue(
                    any(
                        str(path.relative_to(root)) in p and "batch_no_capacity" in p
                        for p in report["inputs"]["input_problems"]
                    )
                )
                self.assertIn(
                    "| Request-level simulator fault (`request_faults`) | 1 |",
                    coverage_report.render_markdown(report),
                )

    def test_conflicting_extracted_retries_keep_the_per_design_gap(self):
        root = Path(self._locked_fixture())
        write_json(
            root / "sim/corners.json",
            {
                "schema": 1,
                "process": ["mos_tt"],
                "temperature_c": [27],
                "supply_v": {"Vdd": [1.2]},
            },
        )
        for bench in ("lock-time", "phase"):
            results = root / "sim" / bench / "results"
            run = next(results.iterdir())
            path = run / "f100.envelope.json"
            env = json.loads(path.read_text())
            env["environment"]["netlist_source"] = "extracted"
            write_json(path, env)
            shutil.copytree(run, results / "retry")
            # Another design can cover the grid without resolving these retries.
            other = results / "other-design"
            shutil.copytree(run, other)
            manifest_path = other / "manifest.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["dut_extracted_from"] = {"gds_sha256": "dd" * 32}
            write_json(manifest_path, manifest)

        for first_sp, retry_sp, expected in (
            (125e-12, 160e-12, 0),
            (160e-12, 125e-12, 0),
            (125e-12, 125e-12, 1),
        ):
            with self.subTest(first_sp=first_sp, retry_sp=retry_sp):
                for stamp, sp in (("20261213T000000Z", first_sp), ("retry", retry_sp)):
                    path = root / "sim/phase/results" / stamp / "f100.envelope.json"
                    env = json.loads(path.read_text())
                    next(
                        m
                        for m in env["corners"][0]["measurements"]
                        if m["name"] == "sp0"
                    )["value"] = sp
                    write_json(path, env)
                report = coverage_report.build_coverage(root)
                freq = report["frequencies"][0]
                self.assertEqual(freq["summary"]["locked_with_spacing"], 3)
                designs = {
                    d["identity"]["gds_sha256"]: d
                    for d in freq["extracted_spacing_by_design"]
                }
                self.assertEqual(designs["dd" * 32]["passing_corners"], 1)
                design = designs[None]
                self.assertEqual(
                    (design["measured_corners"], design["passing_corners"]),
                    (1, expected),
                )
                gaps = [
                    g
                    for g in report["remaining_gaps"]
                    if g.startswith("Post-layout verification gap")
                ]
                if expected:
                    self.assertEqual(gaps, [])
                else:
                    self.assertEqual(len(gaps), 1)
                    self.assertIn("0/1 pass", gaps[0])

    def test_post_layout_gap_counts_only_qualifying_extracted_corners_per_frequency(
        self,
    ):
        root = self._locked_fixture()
        freq_hz = [1e9, 5e8]
        for bench in ("lock-time", "phase"):
            results = os.path.join(root, "sim", bench, "results")
            extracted = os.path.join(results, "20261213T010000Z")
            os.makedirs(extracted)
            src = os.path.join(results, "20261213T000000Z")
            with open(os.path.join(src, "manifest.json"), encoding="utf-8") as fh:
                manifest = json.load(fh)
            manifest["dut_netlists"][0]["sha256"] = "dd" * 32
            write_json(os.path.join(extracted, "manifest.json"), manifest)
            with open(os.path.join(src, "f100.envelope.json"), encoding="utf-8") as fh:
                env = json.load(fh)
            env["environment"]["netlist_source"] = "extracted"
            env["environment"]["netlist_closure"][1]["sha256"] = "ee" * 32
            if bench == "lock-time":
                write_json(os.path.join(extracted, "f100.envelope.json"), env)

        report = coverage_report.build_coverage(root, freqs_hz=freq_hz)
        gaps = [
            g
            for g in report["remaining_gaps"]
            if g.startswith("Post-layout verification gap")
        ]
        self.assertEqual(len(gaps), 2)
        self.assertIn("at 1 GHz: 0/45", gaps[0])
        self.assertIn("at 0.5 GHz: 0/45", gaps[1])
        phase_path = os.path.join(extracted, "f100.envelope.json")
        write_json(phase_path, env)

        report = coverage_report.build_coverage(root, freqs_hz=freq_hz)
        gaps = [
            g
            for g in report["remaining_gaps"]
            if g.startswith("Post-layout verification gap")
        ]
        self.assertEqual(len(gaps), 2)
        self.assertIn("at 1 GHz: 1/45", gaps[0])
        self.assertIn("at 0.5 GHz: 0/45", gaps[1])
        self.assertIn("1/45 pass the provisional limit", gaps[0])

        next(m for m in env["corners"][0]["measurements"] if m["name"] == "sp0")[
            "value"
        ] = 160e-12
        write_json(phase_path, env)
        report = coverage_report.build_coverage(root)
        gap = next(
            g
            for g in report["remaining_gaps"]
            if g.startswith("Post-layout verification gap")
        )
        self.assertIn("at 1 GHz: 1/45", gap)
        self.assertIn("0/45 pass the provisional limit", gap)

    def test_post_layout_grid_must_pass_on_one_as_run_design(self):
        root = Path(self._locked_fixture())
        write_json(
            root / "sim/corners.json",
            {
                "schema": 1,
                "process": ["mos_tt", "mos_ss"],
                "temperature_c": [27],
                "supply_v": {"Vdd": [1.2]},
            },
        )
        for bench in ("lock-time", "phase"):
            results = root / "sim" / bench / "results"
            src = results / "20261213T000000Z"
            manifest = json.loads((src / "manifest.json").read_text())
            env = json.loads((src / "f100.envelope.json").read_text())
            env["environment"]["netlist_source"] = "extracted"
            for stamp, process, gds in (
                (src.name, "mos_tt", "aa"),
                ("retry", "mos_ss", "bb"),
            ):
                manifest["dut_extracted_from"] = {"gds_sha256": gds * 32}
                env["corners"][0]["process"] = process
                env["corners"][0]["corner_id"] = env["corners"][0]["corner_id"].replace(
                    "mos_tt", process
                )
                write_json(results / stamp / "manifest.json", manifest)
                write_json(results / stamp / "f100.envelope.json", env)

        def post_layout_gaps():
            return [
                g
                for g in coverage_report.build_coverage(root)["remaining_gaps"]
                if g.startswith("Post-layout verification gap")
            ]

        gaps = post_layout_gaps()
        self.assertTrue(gaps)
        self.assertTrue(all("1/2 pass" in g for g in gaps))
        for path in root.glob("sim/*/results/retry/manifest.json"):
            manifest = json.loads(path.read_text())
            manifest["dut_extracted_from"]["gds_sha256"] = "AA" * 32
            write_json(path, manifest)
        self.assertEqual(post_layout_gaps(), [])

    def test_removing_committed_phase_envelope_keeps_no_lock_distinct_from_missing_phase(
        self,
    ):
        root = dated_run_root(self)
        (root / "sim/phase/results/20261207T145221Z/f100.envelope.json").unlink()

        proc = subprocess.run(
            [sys.executable, "-I", REPORT_CLI, "--root", root, "--format", "json"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        freq = data["frequencies"][0]
        self.assertEqual(freq["summary"]["no_lock"], 3)
        self.assertEqual(freq["summary"]["missing_lock_and_phase"], 42)
        no_lock_rows = [
            r
            for r in freq["rows"]
            if r["coverage_status"] == coverage_report.STATUS_NO_LOCK
        ]
        for row in no_lock_rows:
            self.assertEqual(row["lock_status"], "no_lock")
            self.assertEqual(row["phase_status"], "missing")
            self.assertIsNone(row["spacing_error_frac"])
        self.assertTrue(
            any(
                "sim/phase/results/20261207T145221Z/f100.envelope.json" in p
                for p in data["inputs"]["input_problems"]
            )
        )

    def test_substituting_bench_rows_and_corners_grid_drives_discovery(self):
        root = self._locked_fixture()
        shutil.move(
            os.path.join(root, "sim", "phase"), os.path.join(root, "sim", "phase_alt")
        )
        br_path = os.path.join(root, "sim", "bench-rows.json")
        with open(br_path, encoding="utf-8") as fh:
            br = json.load(fh)
        br["rows"]["4"]["bench"] = "sim/phase_alt"
        write_json(br_path, br)
        write_json(
            os.path.join(root, "sim", "corners.json"),
            {
                "schema": 1,
                "status": "proposed-pending-human-merge",
                "ratified_by": "spec/decisions/0001-spec-ratification.md",
                "process": ["mos_tt", "mos_ss"],
                "temperature_c": [27],
                "supply_v": {"Vdd": [1.2]},
            },
        )
        report = coverage_report.build_coverage(root)
        freq = report["frequencies"][0]
        self.assertEqual(freq["declared_corner_count"], 2)
        self.assertEqual(freq["summary"]["locked_with_spacing"], 1)
        self.assertEqual(freq["summary"]["missing_lock_and_phase"], 1)
        row = next(
            r
            for r in freq["rows"]
            if r["coverage_status"] == coverage_report.STATUS_LOCKED_WITH_SPACING
        )
        self.assertEqual(
            row["phase_source"],
            "sim/phase_alt/results/20261213T000000Z/f100.envelope.json",
        )

    def test_axis_readback_mismatch_is_harness_fault_not_locked(self):
        st = make_state("s1_min_rail", vic=1.0)
        l_vals = lock_sample_measurements(t_meas=1.01e-9)
        l_vals["ic_seen"] = 0.0
        l_corner = make_corner("mos_tt", 1.2, 27, st, l_vals)
        p_corner = make_corner(
            "mos_tt",
            1.2,
            27,
            st,
            phase_measurements(spacings=[125e-12] * 8, d8_64=1.01e-9),
        )
        root = build_synthetic_repo(
            self,
            lock_corners=[l_corner],
            phase_corners=[p_corner],
            lock_states=[st],
            phase_states=[st],
        )

        report = coverage_report.build_coverage(root)
        freq = report["frequencies"][0]
        self.assertEqual(freq["summary"]["locked_with_spacing"], 0)
        self.assertEqual(freq["summary"]["harness_fault"], 1)
        row = next(
            r
            for r in freq["rows"]
            if r["coverage_status"] == coverage_report.STATUS_HARNESS_FAULT
        )
        self.assertIsNone(row["spacing_error_frac"])
        self.assertTrue(any("ic_seen" in f for f in row["faults"]))

    def test_uses_evidence_load_without_private_json_loader(self):
        self.assertFalse(hasattr(coverage_report, "load"))


class MultiFrequencyAndCli(unittest.TestCase):
    def test_cli_supports_multiple_frequencies_and_output_file(self):
        out_path = os.path.join(scratch_dir(self), "coverage.md")
        proc = subprocess.run(
            [
                sys.executable,
                "-I",
                REPORT_CLI,
                "--freq-hz",
                "1e9",
                "--freq-hz",
                "5e8",
                "--out",
                out_path,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with open(out_path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("1 GHz", text)
        self.assertIn("0.5 GHz", text)
        self.assertIn("5000 ns", text)
        self.assertIn("5 %", text)

    def test_missing_corners_file_exits_2(self):
        proc = subprocess.run(
            [
                sys.executable,
                "-I",
                REPORT_CLI,
                "--corners",
                os.path.join(scratch_dir(self), "missing.json"),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("coverage_report: FAIL", proc.stderr)


if __name__ == "__main__":
    unittest.main()
