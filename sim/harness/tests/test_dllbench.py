"""Unit tests for sim/harness/dllbench.py and the bench inventory (no simulator).

    python3 -I -m unittest discover -s sim/harness/tests
"""

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.dirname(HERE)
SIM = os.path.dirname(HARNESS)
ROOT = os.path.dirname(SIM)
sys.path.insert(0, HERE)
sys.path.insert(0, HARNESS)

import dllbench  # noqa: E402
import evidence  # noqa: E402
from test_lock_history import passing_artifact

BENCHES = ("phase", "lock-time", "false-lock", "power")
DUT = os.path.join(SIM, "standin", "dut.json")
# Lock times are seconds; the default 7-place tolerance would admit a whole 16 ns sample step.
TIME_DELTA = 1e-15


def probe_of(axis):
    """The read-back measurement name axis_problems() expects for an axis."""
    return "ic_seen" if axis == "vic" else f"{axis}_seen"


def ic_corner(corner_id, st, **over):
    """One passing corner of a start-state sweep: every swept source reads back
    its own value, the first input edge sits at the state's vtclk, and the
    row-8 predicate passes. `over` overrides measurement values."""
    ic = st["ic"]
    vals = {probe_of(a): ic[a] for a in dllbench.AXES}
    vals["tclk_edge"] = max(ic["vtclk"], 0.0) * 1e-9
    vals.update({"perr": 0.005, "vcpp": 1e-6, "d8_64": 1.005e-9,
                 "rail_hi": 0.3, "rail_lo": 0.4, "lock_end": 1.0, "sterr": 0.001,
                 **{f"sperr{k}": 0.001 for k in range(dllbench.TAPS - 1)}})
    vals.update(over)
    return {"corner_id": corner_id,
            "supply_v": dict(ic, Vdd=1.2),
            "measurements": [{"name": k, "value": v} for k, v in vals.items()]}


def ic_envelope(corners):
    """A synthetic all-pass envelope around `corners` (no simulator)."""
    return {"status": "pass", "corner_count": len(corners), "passed": len(corners),
            "failed": 0, "errored": 0,
            "environment": {"engine": "ngspice", "engine_version": "44",
                            "backend": {"resolved": "local"}},
            "corners": corners}


class Inventory(unittest.TestCase):
    def test_every_spec_row_is_mapped(self):
        rows = evidence.load(os.path.join(SIM, "bench-rows.json"))["rows"]
        self.assertEqual(sorted(int(k) for k in rows), dllbench.spec_rows())
        self.assertEqual(len(dllbench.spec_rows()), 12)

    def test_mapped_benches_exist_and_are_listed(self):
        inv = evidence.load(os.path.join(SIM, "inventory.json"))
        listed = set(inv["testbenches"])
        for row, ent in evidence.load(os.path.join(SIM, "bench-rows.json"))["rows"].items():
            if ent["status"] == "not-a-bench":
                continue
            self.assertTrue(os.path.isdir(os.path.join(ROOT, ent["bench"])), row)
            self.assertIn(f"{ent['bench']}/README.md", listed, row)
            self.assertIn(f"{ent['bench']}/run.sh", listed, row)

    def test_inventory_schema_and_files(self):
        inv = evidence.load(os.path.join(SIM, "inventory.json"))
        self.assertEqual(set(inv), {"schema_version", "kind", "t1_item", "description", "testbenches", "cold_start", "pins"})
        self.assertEqual((inv["schema_version"], inv["kind"], inv["t1_item"]), (1, "t1-attestation-inventory", 9))
        self.assertEqual(len(inv["testbenches"]), len(set(inv["testbenches"])))
        for f in inv["testbenches"]:
            self.assertFalse(".." in f.split("/"))
            self.assertTrue(os.path.isfile(os.path.join(ROOT, f)), f)
            self.assertFalse(os.path.islink(os.path.join(ROOT, f)), f)
        self.assertTrue(os.path.isfile(os.path.join(ROOT, *inv["cold_start"]["argv"][0].split("/"))))
        self.assertIn("revision", inv["pins"]["pdk"])

    def test_blocked_row_is_marked_not_attestable(self):
        row6 = evidence.load(os.path.join(SIM, "bench-rows.json"))["rows"]["6"]
        self.assertEqual(row6["status"], "blocked")

    def test_jitter_placeholder_refuses_and_names_the_missing_deck(self):
        """Row 6's placeholder states one reason: the DLL jitter deck is missing.

        Since 0014 the noise method is fixed, so the block must not claim a
        missing record (a reader who believes it would re-derive a method that
        already exists), and it must name the record the future deck implements.
        """
        p = subprocess.run(
            ["bash", os.path.join(SIM, "jitter", "run.sh")],
            capture_output=True, text=True,
        )
        self.assertEqual(p.returncode, 4)
        self.assertIn("BLOCKED -- row 6 has no DLL jitter deck", p.stderr)
        self.assertIn("0014-row-6-noise-method.md", p.stderr)
        self.assertNotIn("no decision record", p.stderr)

    def test_standin_is_flagged(self):
        dut = evidence.load(DUT)
        self.assertTrue(dut["stand_in"])
        self.assertFalse(dut["supply_current"])
        # Every descriptor key must drive behaviour; `attestable` drove none
        # (attestability of item 9 is sim/inventory.json + `klt signoff`).
        self.assertNotIn("attestable", dut)
        with open(os.path.join(SIM, "standin", dut["netlist"]), encoding="utf-8") as fh:
            self.assertIn("STAND-IN, not the item-1 netlist", fh.read())


class Structure(unittest.TestCase):
    def test_eight_output_taps_and_a_reference(self):
        ports = evidence.load(DUT)["ports"]
        taps = [p for p in ports if re.fullmatch(r"tap\d", p)]
        self.assertEqual(taps, [f"tap{k}" for k in range(9)])  # 8 outputs + reference tap8
        with open(os.path.join(SIM, "standin", "dll_standin.spice"), encoding="utf-8") as fh:
            subckt = next(l for l in fh if l.startswith(".subckt dll_standin"))
        self.assertEqual(subckt.split()[2:], ports)


class Loader(unittest.TestCase):
    def test_bench_json_reads_go_through_evidence_load(self):
        """dllbench keeps no private JSON loader, a byte-for-byte copy of
        evidence.load (issue #283): bench.json, the DUT descriptor, manifests,
        request files and envelopes all read through evidence.load. The Build,
        PowerVerdict and LockRows tests drive every one of those reads."""
        self.assertFalse(hasattr(dllbench, "load"))


def powered_dut(tmpdir, **over):
    """A copy of the stand-in descriptor with keys overridden, beside a copy of
    its netlist so build() can find it."""
    dut = evidence.load(DUT)
    dut.update(over)
    shutil.copy(os.path.join(SIM, "standin", dut["netlist"]), os.path.join(tmpdir, dut["netlist"]))
    path = os.path.join(tmpdir, "dut.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(dut, fh)
    return path


def scratch_dir(case):
    """A fresh directory removed when `case` finishes (issue #254). Every call
    is a new directory: build() refuses an output path that already exists,
    and several tests build more than once."""
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    return tmp.name


class Build(unittest.TestCase):
    def build(self, bench, **kw):
        d = scratch_dir(self)
        out = os.path.join(d, "o")
        dllbench.build(os.path.join(SIM, bench), out, kw.get("dut", DUT),
                       kw.get("f0", 1e9), kw.get("tol", 0.02), 5.0, kw.get("osdi_dir", "/osdi"))
        return out

    def pavg_limits(self, out, tag="f100"):
        req = evidence.load(os.path.join(out, "requests", f"{tag}.request.json"))
        return next(m for m in req["measurements"] if m["name"] == "pavg").get("limits")

    def test_power_limit_is_withheld_when_the_dut_draws_no_supply_current(self):
        out = self.build("power")  # the stand-in: supply_current false
        self.assertIsNone(self.pavg_limits(out))
        self.assertFalse(evidence.load(os.path.join(out, "manifest.json"))["supply_current"])

    def test_power_limit_is_attached_when_the_dut_draws_supply_current(self):
        d = scratch_dir(self)
        out = self.build("power", dut=powered_dut(d, supply_current=True))
        self.assertEqual(self.pavg_limits(out), {"max": 5.0})
        self.assertTrue(evidence.load(os.path.join(out, "manifest.json"))["supply_current"])

    def test_withholding_the_power_limit_keeps_the_structural_check_green(self):
        # check() requires every request to carry at least one limit; the
        # predicate limits (rows 2, 8, 12) are in every profile.
        self.assertEqual(dllbench.check(self.build("power")), 0)

    def test_every_bench_builds_and_checks(self):
        for b in BENCHES:
            out = self.build(b)
            self.assertEqual(dllbench.check(out), 0, b)

    def test_false_lock_grid_is_five_frequencies_nine_states_45_corners(self):
        out = self.build("false-lock")
        man = evidence.load(os.path.join(out, "manifest.json"))
        # state 5d starts the input clock late, so each frequency is two requests: the eight states whose clock
        # starts at 0, and 5d windowed on its own clock (c200: 200 ns)
        self.assertEqual([r["tag"] for r in man["requests"]],
                         [t for f in ("f080", "f090", "f100", "f110", "f120") for t in (f, f + "c200")])
        req = evidence.load(os.path.join(out, "requests", "f100.request.json"))
        late = evidence.load(os.path.join(out, "requests", "f100c200.request.json"))
        self.assertEqual(len(req["corners"]["supply_v"]["vic"]), 3 * 8)
        self.assertEqual(len(late["corners"]["supply_v"]["vic"]), 3)
        self.assertEqual(len(req["corners"]["process"]) * len(req["corners"]["temperature_c"]) * 24, 360)

    def test_rebuilding_the_grid_from_the_base_preserves_the_capture(self):
        out = self.build("false-lock")
        for tag in ("f100", "f100c200"):
            base = evidence.load(os.path.join(out, "base", f"{tag}.base.request.json"))
            original = evidence.load(os.path.join(out, "requests", f"{tag}.request.json"))
            rebuilt = dllbench.gridspec.build_request(base, original["corners"])
            self.assertEqual(rebuilt["options"], original["options"])
            self.assertTrue(rebuilt["options"]["waveforms"])
            cards = {m["name"]: m["spice"] for m in rebuilt["measurements"]}
            for name in ("vcmin", "vcmax", "rail_hi", "rail_lo"):
                self.assertIn("from=1.936e-06 to=2e-06", cards[name])
            self.assertIn("at=2e-06", cards["lock_end"])
            vectors = rebuilt["options"]["save_vectors"]
            self.assertTrue({"v(inn)", "v(enn)", "v(lockn)", "v(vc)", "v(vrh)", "v(icseen)",
                             *(f"v(tn{k})" for k in range(1, 9))}.issubset(vectors))

    def test_start_state_4_tracks_frequency(self):
        dut = evidence.load(DUT)
        a = dllbench.state_axes("s4b_one_and_half_T", 1e-9, dut)["vic"]
        b = dllbench.state_axes("s4b_one_and_half_T", 1 / 0.8e9, dut)["vic"]
        self.assertLess(a, b)
        self.assertAlmostEqual(a, (1.5e-9 - 4.96e-10) / 1.704e-9)

    def test_tolerance_and_period_reach_the_limits(self):
        out = self.build("phase", f0=5e8, tol=0.05)
        req = evidence.load(os.path.join(out, "requests", "f100.request.json"))
        lim = {m["name"]: m.get("limits") for m in req["measurements"]}
        self.assertEqual(lim["perr"], {"max": 0.05})
        self.assertEqual(lim["vcpp"], {"max": 5e-3})
        with open(os.path.join(out, "decks", "tb_f100.spice"), encoding="utf-8") as fh:
            self.assertIn("2 ", fh.read())  # period 2 ns

    def test_run_length_is_per_column(self):
        self.assertAlmostEqual(dllbench.run_length(1e9), 2e-6)
        self.assertAlmostEqual(dllbench.run_length(2e9), 2e-6)
        self.assertAlmostEqual(dllbench.run_length(5e8), 10e-6)
        with self.assertRaises(dllbench.BenchError):
            dllbench.run_length(7e8)

    def test_osdi_dir_is_serialized_by_json_not_a_post_write_rewrite(self):
        """osdi_dir goes into the request dict; json.dump() escapes it.

        build() used to write "@OSDI_DIR@" and then rewrite the serialized
        JSON files as raw text. That second pass mangled _comment's
        placeholder prose into "<path> is substituted by run.sh." and
        corrupted the file on disk for any osdi_dir needing a JSON escape
        (backslash, quote), so json.load() -- and dllbench.check() -- failed.
        """
        osdi = r'C:\pdk\osdi"quoted'
        out = self.build("phase", osdi_dir=osdi)
        models = ("psp103.osdi", "psp103_nqs.osdi", "r3_cmc.osdi", "mosvar.osdi")
        for rel in ("base/f100.base.request.json", "requests/f100.request.json"):
            req = evidence.load(os.path.join(out, rel))  # raises on invalid JSON
            self.assertEqual(req["options"]["osdi_preload"], [f"{osdi}/{m}" for m in models], rel)
            self.assertTrue(all(osdi not in c for c in req["_comment"]), rel)
            self.assertNotIn("is substituted by run.sh", " ".join(req["_comment"]), rel)

    def test_manifest_and_request_carry_the_column_run(self):
        for f0, run in ((5e8, 10e-6), (1e9, 2e-6)):
            out = self.build("lock-time", f0=f0)
            man = evidence.load(os.path.join(out, "manifest.json"))
            self.assertAlmostEqual(man["run_s"], run)
            for r in man["requests"]:  # every frequency of the sweep uses the column's run
                req = evidence.load(os.path.join(out, "requests", r["tag"] + ".request.json"))
                self.assertAlmostEqual(float(req["analysis"]["args"].split()[1]), run)
                self.assertEqual(r["window"]["j_end"], dllbench.window_end(r["period_s"], run, r["clock_start_s"]))
                self.assertLessEqual((r["window"]["j_end"] + 1) * r["period_s"], run)

    def test_unknown_column_is_refused_at_build(self):
        with self.assertRaises(dllbench.BenchError):
            self.build("power", f0=7e8)

    def test_existing_output_is_refused(self):
        out = self.build("power")
        with self.assertRaises(dllbench.BenchError):
            dllbench.build(os.path.join(SIM, "power"), out, DUT, 1e9, 0.02, 5.0, "/osdi")


class PowerVerdict(unittest.TestCase):
    """grade()'s row-10 verdict line and the exit status that goes with it, on a
    synthetic envelope (no simulator)."""

    def graded_record(self, env_over=None, envelope=True, full=False, **dut_over):
        """(verdict text, grade() exit status) for one power run. `env_over`
        overrides envelope-level keys; `envelope=False` writes no envelope at
        all, which is the harness-problem case. `full=True` returns the whole
        record.md text as a third element, for assertions that must hold
        beyond the verdict line."""
        d = scratch_dir(self)
        out = os.path.join(d, "o")
        dut = powered_dut(d, **dut_over) if dut_over else DUT
        dllbench.build(os.path.join(SIM, "power"), out, dut, 1e9, 0.02, 5.0, "/osdi")
        if envelope:
            man = evidence.load(os.path.join(out, "manifest.json"))
            req = man["requests"][0]
            st = req["states"][0]
            corner = dict(ic_corner("tt_27_1v20", st, perr=0.001, d8_64=req["period_s"], pavg=0.0),
                          status="pass")
            env = {"status": "pass", "passed": 1, "corner_count": 1, "failed": 0, "errored": 0,
                   "environment": {"engine": "ngspice", "engine_version": "44"},
                   "corners": [corner]}
            env.update(env_over or {})
            with open(os.path.join(out, f"{req['tag']}.envelope.json"), "w", encoding="utf-8") as fh:
                json.dump(env, fh)
        status = dllbench.grade(os.path.join(SIM, "power"), out)
        with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
            text = fh.read()
        m = re.search(r"^- rows 10 on this DUT: (.*)$", text, re.M)
        self.assertIsNotNone(m, text)
        return (m.group(1), status, text) if full else (m.group(1), status)

    def test_zero_power_reading_is_not_reported_as_a_pass(self):
        verdict, _ = self.graded_record()  # the stand-in: supply_current false
        self.assertIn("NOT GRADED", verdict)
        self.assertNotIn("corners pass", verdict)

    def test_a_dut_that_draws_supply_current_is_graded(self):
        verdict, _ = self.graded_record(supply_current=True)
        # a corner verdict either way, never the ungraded line
        self.assertRegex(verdict, r"^(all corners pass|NOT all corners pass)")

    def test_an_ungraded_row_does_not_exit_0(self):
        """0 is documented as "pass" at every bench; a row with no verdict must
        not claim it, even with a clean envelope."""
        verdict, status = self.graded_record()
        self.assertIn("NOT GRADED", verdict)
        self.assertEqual(status, 6)

    def test_an_ungraded_row_with_a_failed_corner_still_exits_6(self):
        # klt's real failed-corner shape: status "fail", failed >= 1, errored
        # == 0 -- a graded result, not a harness fault. The failed count is
        # what the row verdict reads, problems stays empty and the final
        # return of grade() -- not the harness-fault return -- decides 6.
        verdict, status = self.graded_record(env_over={"status": "fail", "failed": 1, "passed": 0})
        self.assertIn("NOT GRADED", verdict)
        self.assertEqual(status, 6)

    def test_a_graded_row_with_every_corner_passing_exits_0(self):
        verdict, status = self.graded_record(supply_current=True)
        self.assertEqual(verdict, "all corners pass")
        self.assertEqual(status, 0)

    def test_a_graded_row_with_a_failed_corner_exits_6(self):
        verdict, status = self.graded_record(env_over={"status": "fail", "failed": 1, "passed": 0},
                                             supply_current=True)
        self.assertIn("NOT all corners pass", verdict)
        self.assertEqual(status, 6)

    def test_a_harness_problem_exits_1(self):
        # no envelope at all: a harness fault outranks the row verdict
        _, status = self.graded_record(envelope=False)
        self.assertEqual(status, 1)

    def test_a_failed_corner_is_recorded_as_a_result_not_a_fault(self):
        """klt emits status "fail" (failed >= 1, errored == 0) when a corner
        misses its limit: a graded result. Exit 6, and record.md's verdict
        line says the same thing -- the two can never disagree silently
        (issue #111)."""
        verdict, status, text = self.graded_record(
            env_over={"status": "fail", "failed": 1, "passed": 0}, supply_current=True, full=True)
        self.assertEqual(status, 6)
        self.assertEqual(verdict, "NOT all corners pass (a result, not a harness fault)")
        self.assertIn("- harness: PASS", text)
        self.assertNotIn("harness: FAIL", text)

    def test_a_fail_token_with_zero_failed_count_is_a_result(self):
        """klt's Monte Carlo sigma-window failure: status "fail" with
        failed == 0 -- every individual sample passed but the mean +/- k*sigma
        window missed the limits. The token alone is authoritative: exit 6
        with "NOT all corners pass", never 0 "all corners pass"."""
        verdict, status, text = self.graded_record(
            env_over={"status": "fail", "failed": 0, "passed": 1}, supply_current=True, full=True)
        self.assertEqual(status, 6)
        self.assertEqual(verdict, "NOT all corners pass (a result, not a harness fault)")
        self.assertIn("- harness: PASS", text)
        self.assertNotIn("harness: FAIL", text)

    def test_an_errored_corner_exits_1_and_is_never_recorded_as_a_result(self):
        """status "error" / errored >= 1: the simulator could not run a corner,
        a harness fault. Exit 1, and record.md never describes the run as a
        result (issue #111's second, opposite mis-categorisation)."""
        verdict, status, text = self.graded_record(
            env_over={"status": "error", "errored": 1, "passed": 0}, supply_current=True, full=True)
        self.assertEqual(status, 1)
        self.assertIn("NO VERDICT", verdict)
        self.assertNotIn("a result, not a harness fault", text)
        self.assertIn("1 corner(s) errored", text)

    def test_an_envelope_error_key_exits_1_as_a_fault(self):
        """A top-level `error` key (klt failed before reporting) is a fault:
        exit 1 with the message, and no row-result wording in the record."""
        _, status, text = self.graded_record(
            env_over={"error": {"code": "batch_no_capacity", "message": "no capacity"}},
            supply_current=True, full=True)
        self.assertEqual(status, 1)
        self.assertIn("batch_no_capacity", text)
        self.assertNotIn("a result, not a harness fault", text)

    def test_unreadable_coverage_tokens_are_harness_faults(self):
        """not_checked / coverage_unknown / malformed_coverage: coverage that
        cannot be read is not a row verdict. All exit 1 (issue #111)."""
        for token in ("not_checked", "coverage_unknown", "malformed_coverage"):
            verdict, status = self.graded_record(env_over={"status": token}, supply_current=True)
            self.assertEqual(status, 1, token)
            self.assertIn("NO VERDICT", verdict, token)

    def test_inconclusive_and_pass_partial_exit_1_pending_issue_74(self):
        """klt grades these as results too, but this screen still faults them
        (today's behaviour, exit 1). #74 owns whether they become row
        results; this test only pins that the exit does not move."""
        for token in ("inconclusive", "pass_partial"):
            verdict, status = self.graded_record(env_over={"status": token}, supply_current=True)
            self.assertEqual(status, 1, token)
            self.assertIn("NO VERDICT", verdict, token)

    def test_an_errored_count_outranks_a_failed_count(self):
        """klt cannot emit this shape (its rollup makes errored win, so the
        status token would be "error"), but the counts are graded
        defensively: an errored corner is a fault and must win over the
        failed count -> exit 1, never the row-result exit."""
        _, status, text = self.graded_record(
            env_over={"status": "fail", "failed": 1, "errored": 1, "passed": 0},
            supply_current=True, full=True)
        self.assertEqual(status, 1)
        self.assertNotIn("a result, not a harness fault", text)

    def test_envelope_environment_is_recorded_through_environment_lines(self):
        """The envelope section is evidence.environment_lines' spelling (issue
        #283). The synthetic envelope records no backend, so the record says
        `unrecorded`, never the `None` the old inline formatter in
        evidence.render() wrote into this append-only file, and the table and
        the verdict are each separated from it by exactly one blank line."""
        _, _, text = self.graded_record(full=True)
        self.assertIn("| 1 | 0 | - | 0 |\n\nPer corner (SIMULATED;", text)
        self.assertIn("\n\n## f100.envelope.json (corners)\n"
                      "- status: pass; corners: 1/1 pass\n"
                      "- ngspice (as run): ngspice 44\n- backend: unrecorded\n\n## Verdict\n", text)
        self.assertNotIn("None", text)
        self.assertNotIn("- engine:", text)

    def test_recorded_host_and_batch_metadata_reach_the_record(self):
        remote = {"job_id": "klt-sim-1", "instance_type": "c7i.2xlarge", "ami_id": "ami-1234", "lifecycle": "spot"}
        _, _, text = self.graded_record(full=True, env_over={
            "environment": {"engine": "ngspice", "engine_version": "44", "engine_host": "worker",
                            "backend": {"resolved": "batch", "requested": "batch"}, "remote": remote}})
        self.assertIn("- ngspice (as run): ngspice 44; engine host: worker\n"
                      f"- backend: batch\n- batch jobs: {{\"f100\": {json.dumps(remote)}}}\n\n## Verdict\n", text)

    def test_no_envelope_leaves_one_blank_line_before_the_verdict(self):
        """With every envelope missing, grade() used to splice the empty body
        of a throwaway `# Envelope summary` render through a header slice and
        left three blank lines before `## Verdict` (issue #283). The table
        separator is now followed by exactly one."""
        _, status, text = self.graded_record(envelope=False, full=True)
        self.assertEqual(status, 1)
        self.assertNotIn("\n\n\n", text)
        self.assertIn("|---|---|---|---|---|---|---|---|---|---|\n\n## Verdict\n", text)
        self.assertNotIn("Envelope summary", text)


class DelayWindow(unittest.TestCase):
    """Every tap's delay cards come from dllbench.delay_window, so the feedback
    tap (predicate set) and the intermediate taps (phase set) are measured on
    the same cycles (issue #528)."""

    T = 1e-9
    CARD = re.compile(r"\.meas tran (d(\d)_(\d\d)) trig v\(inn\) val=0\.5 rise=(\d+) targ v\(tn(\d)\) val=0\.5 rise=(\d+)")

    def rises(self, cards, tap, j0):
        """Check one tap's window card by card; return its rise indices."""
        self.assertEqual(len(cards), dllbench.WINDOW)
        out = []
        for n, card in enumerate(cards, 1):
            self.assertEqual(set(card), {"name", "spice", "unit", "optional"}, card)
            self.assertEqual((card["name"], card["unit"], card["optional"]), (f"d{tap}_{n:02d}", "s", True))
            m = self.CARD.fullmatch(card["spice"])
            self.assertIsNotNone(m, card["spice"])
            name, k, nn, trig, targ_tap, targ = m.groups()
            self.assertEqual((name, int(k), int(nn), int(targ_tap)), (card["name"], tap, n, tap))
            self.assertEqual((int(trig), int(targ)), (j0 + n - 1, j0 + n - 1), card["spice"])
            out.append(int(trig))
        return out

    def test_a_window_is_one_tap_s_consecutive_cycles_from_j0(self):
        for j0 in (1, 17, 101):
            for tap in (0, 8):
                rises = self.rises(dllbench.delay_window(tap, j0), tap, j0)
                self.assertEqual(rises, list(range(j0, j0 + dllbench.WINDOW)))

    def test_the_predicate_and_phase_sets_measure_the_same_cycles(self):
        w = dllbench.WINDOW
        for j0 in (1, 17, 101):
            pred = dllbench.predicate_measurements(self.T, 0.05, (j0 - 1) * self.T, (j0 + w - 1) * self.T, j0)
            phase = dllbench.phase_measurements(self.T, 0.05, j0)
            feedback = self.rises(pred[:w], 8, j0)
            self.assertEqual(pred[w]["name"], "c_01")  # the window is the whole head of the set
            for tap in range(dllbench.TAPS - 1):
                self.assertEqual(self.rises(phase[tap * w:(tap + 1) * w], tap, j0), feedback, (j0, tap))
            self.assertEqual(phase[(dllbench.TAPS - 1) * w]["name"], "s0")  # taps 0-7 and nothing more

    def test_the_phase_profile_carries_each_delay_card_once(self):
        """Tap 8 comes from the predicate set alone: the phase set adding its
        own would give the deck two `.meas` cards of one name."""
        out = dllbench.measurements("phase", self.T, 0.05, 5.0, dllbench.run_length(1e9), True)
        names = [m["name"] for m in out]
        self.assertEqual(len(names), len(set(names)))
        delays = [n for n in names if re.fullmatch(r"d\d_\d\d", n)]
        want = [f"d{k}_{n:02d}" for k in (8, *range(dllbench.TAPS - 1)) for n in range(1, dllbench.WINDOW + 1)]
        self.assertEqual(delays, want)


class Grading(unittest.TestCase):
    T = 1e-9

    def vals(self, **kw):
        v = {"perr": 0.005, "vcpp": 1e-6, "d8_64": 1.005e-9, "rail_hi": 0.3, "rail_lo": 0.4, "lock_end": 1.0}
        v.update(kw)
        return v

    def st(self):
        return {"name": "s1_min_rail", "ic": {}, "ref_ns": 0.0}

    def samples(self, j_end, lock_at=0):
        """Sampled te_j / ds_j of a run whose delay settles at cycle `lock_at`
        (half a period before it), with the final window inside tolerance."""
        v = {"perr": 0.001}
        for j in range(16, j_end + 1, 16):
            v[f"te_{j}"] = j * self.T
            v[f"ds_{j}"] = self.T if j >= lock_at else 0.5 * self.T
        return v

    def test_one_period_lock_passes(self):
        f = dllbench.grade_corner("predicate", self.T, self.st(), self.vals(), 0.02)
        self.assertTrue(f["row8_pass"])
        self.assertTrue(f["lock_ok"])

    def test_two_period_lock_is_a_false_lock(self):
        f = dllbench.grade_corner("predicate", self.T, self.st(), self.vals(perr=0.0, d8_64=2.0e-9), 0.02)
        # the stand-in-style 2T lock: |d - T| is large, so the predicate itself fails
        self.assertFalse(f["row8_pass"])
        self.assertEqual(f["delay_periods"], 2)

    def test_lock_asserted_while_not_locked_is_inconsistent(self):
        f = dllbench.grade_corner("predicate", self.T, self.st(), self.vals(perr=0.5, lock_end=1.0), 0.02)
        self.assertFalse(f["lock_ok"])

    def test_a_missing_lock_end_is_no_lock_evidence(self):
        vals = self.vals()
        del vals["lock_end"]
        f = dllbench.grade_corner("predicate", self.T, self.st(), vals, 0.02)
        self.assertIsNone(f["lock_ok"])

    def test_rail_park_fails(self):
        f = dllbench.grade_corner("predicate", self.T, self.st(), self.vals(rail_hi=0.01), 0.02)
        self.assertTrue(f["on_rail"])
        self.assertFalse(f["row8_pass"])

    def test_row8_strict_boundaries_select_the_never_high_rule(self):
        for boundary in ({"vcpp": 0.005}, {"rail_lo": 0.050}, {"rail_hi": 0.050}):
            f = dllbench.grade_corner("predicate", self.T, self.st(), self.vals(**boundary), 0.02)
            self.assertFalse(f["row8_pass"], boundary)

    def test_lock_time_needs_settled_tail(self):
        j_end = dllbench.window_end(self.T, dllbench.run_length(1e9))
        vals = self.samples(j_end, lock_at=400)
        f = lambda v: dllbench.lock_time(self.T, {"ref_ns": 0.0}, v, 0.02, j_end)
        self.assertAlmostEqual(f(vals), 400 * self.T, delta=TIME_DELTA)
        vals[f"ds_{j_end - j_end % 16}"] = 0.5 * self.T  # a late slip: not settled
        self.assertIsNone(f(vals))

    def test_settled_delay_without_strict_ripple_has_no_lock_time(self):
        vals = self.samples(320) | self.vals(vcpp=0.005)
        facts = dllbench.grade_corner("samples", self.T, self.st(), vals, 0.02, 320)
        self.assertFalse(facts["lock_time_ok"])
        self.assertIsNone(facts["lock_time_s"])

    def test_lock_time_unaligned_last_cycle(self):
        j_end = 55
        f = lambda v: dllbench.lock_time(self.T, {"ref_ns": 0.0}, v, 0.02, j_end)
        vals = self.samples(j_end)
        self.assertEqual(f(vals), 16 * self.T)
        vals["ds_16"] = 0.5 * self.T
        self.assertEqual(f(vals), 32 * self.T)

    def test_lock_time_counts_from_a_reference_inside_the_settled_run(self):
        vals = self.samples(320)
        f = lambda ref_ns, v: dllbench.lock_time(self.T, {"ref_ns": ref_ns}, v, 0.02, 320)
        self.assertAlmostEqual(f(205.0, vals), (208 - 205.0) * self.T, delta=TIME_DELTA)
        self.assertAlmostEqual(f(205.0, dict(vals, ds_192=0.5 * self.T)), (208 - 205.0) * self.T, delta=TIME_DELTA)
        self.assertAlmostEqual(f(205.0, dict(vals, ds_208=0.5 * self.T)), (224 - 205.0) * self.T, delta=TIME_DELTA)
        self.assertEqual(f(208.0, vals), 0.0)

    def test_lock_time_missing_sample_breaks_the_settled_run(self):
        f = lambda v: dllbench.lock_time(self.T, {"ref_ns": 0.0}, v, 0.02, 48)
        vals = self.samples(48)
        for name in ("te_32", "ds_32"):
            v = dict(vals)
            del v[name]
            self.assertEqual(f(v), 48 * self.T, name)
        for name in ("te_48", "ds_48"):
            v = dict(vals)
            del v[name]
            self.assertIsNone(f(v), name)

    def test_nonfinite_samples_cannot_establish_lock_time(self):
        for name in ("te_48", "ds_48", "perr"):
            for value in (math.inf, -math.inf, math.nan):
                vals = self.samples(48) | {name: value}
                self.assertIsNone(dllbench.lock_time(self.T, self.st(), vals, 0.02, 48), (name, value))

    def test_lock_time_applies_its_tolerance_to_the_samples_and_the_final_window(self):
        f = lambda v, tol: dllbench.lock_time(self.T, {"ref_ns": 0.0}, v, tol, 48)
        vals = self.samples(48)
        vals.update({f"ds_{j}": 1.03 * self.T for j in (16, 32, 48)})
        self.assertEqual(f(vals, 0.05), 16 * self.T)
        self.assertEqual(f(dict(vals, perr=0.05), 0.05), 16 * self.T)
        self.assertIsNone(f(vals, 0.02))
        self.assertIsNone(f(dict(vals, perr=0.06), 0.05))
        v = dict(vals)
        del v["perr"]
        self.assertIsNone(f(v, 0.05))


class LockRows(unittest.TestCase):
    """Rows 7 and 12 reach the verdict and the exit code (issue #91)."""
    T = 1e-9
    END_OF_RUN = "- row 12 end-of-run LOCK on this DUT: "
    INCONSISTENT = "corner(s) with LOCK inconsistent with the row-8 result at the end of the run"
    ABSENT = "corner(s) with no lock_end measurement"

    def states_run(self, out):
        """The start-state runs of a saved build: every request's states, the
        ones the manifest kept after presets that coincide were run once."""
        man = evidence.load(os.path.join(out, "manifest.json"))
        return sum(len(r["states"]) for r in man["requests"])

    def corner_vals(self, req, lock_at, lock_rise, perr=0.001, d8=None, lock_end=1.0, drop_ls=False, lock_peak=None):
        """Sampled values: delay settles at cycle `lock_at`, LOCK rises at
        cycle `lock_rise` (None: never)."""
        j_end = req["window"]["j_end"]
        v = {"perr": perr, "vcpp": 1e-6, "d8_64": req["period_s"] if d8 is None else d8,
             "rail_hi": 0.3, "rail_lo": 0.4}
        if perr == 0.5 and lock_at is None:
            # A half-period delay leaves no T8 in the final window's tolerance band.
            v["d8_63"] = v["d8_64"] = 0.5 * req["period_s"]
        if lock_end is not None:
            v["lock_end"] = lock_end
        if lock_peak is not None:
            v["lock_peak"] = lock_peak
        first = req.get("clock_start_s", 0.0) + 50e-12
        for j in range(16, j_end + 1, 16):
            v[f"te_{j}"] = first + (j - 1) * req["period_s"]
            v[f"ds_{j}"] = req["period_s"] if lock_at is not None and j >= lock_at else 0.5 * req["period_s"]
            if not drop_ls:
                v[f"ls_{j}"] = 1.0 if lock_rise is not None and j >= lock_rise else 0.0
        return v

    def end_of_run_line(self, text):
        return next(l for l in text.splitlines() if l.startswith(self.END_OF_RUN))

    def saved_run(self, bench, per_corner=None, **kw):
        """Build `bench` into a fresh directory and write its synthetic
        envelopes; returns the output directory, ungraded."""
        d = scratch_dir(self)
        out = os.path.join(d, "o")
        dllbench.build(os.path.join(SIM, bench), out, DUT, 1e9, 0.02, 5.0, "/osdi")
        man = evidence.load(os.path.join(out, "manifest.json"))
        for req in man["requests"]:
            corners = []
            for i, st in enumerate(req["states"]):
                vals = self.corner_vals(req, **dict(kw, **(per_corner(i, st) if per_corner else {})))
                meas = [{"name": k, "value": v} for k, v in vals.items()]
                meas += [{"name": "ic_seen", "value": st["ic"]["vic"]},
                         {"name": "tclk_edge", "value": req["clock_start_s"] + 50e-12}]
                meas += [{"name": f"{a}_seen", "value": st["ic"][a]} for a in dllbench.AXES[1:]]
                corners.append({"corner_id": f"tt_27_1v20_{i}", "status": "pass",
                                "supply_v": dict(st["ic"], Vdd=1.2), "measurements": meas})
            env = {"status": "pass", "passed": len(corners), "corner_count": len(corners), "failed": 0, "errored": 0,
                   "environment": {"engine": "ngspice", "engine_version": "44"}, "corners": corners}
            with open(os.path.join(out, f"{req['tag']}.envelope.json"), "w", encoding="utf-8") as fh:
                json.dump(env, fh)
        return out

    def record(self, bench, per_corner=None, **kw):
        """(exit status, record.md, start-state runs) of one graded synthetic run."""
        out = self.saved_run(bench, per_corner, **kw)
        status = dllbench.grade(os.path.join(SIM, bench), out)
        with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
            return status, fh.read(), self.states_run(out)

    def test_a_prompt_lock_with_timely_lock_passes(self):
        status, text, _ = self.record("lock-time", lock_at=160, lock_rise=288)
        self.assertEqual(status, 0, text)
        self.assertIn("row 7 on this DUT", text)
        self.assertNotIn("NOT all corners pass", text)

    def regrade(self, edit, s1=None, **kw):
        """(exit status, record.md) after `edit(corner)` changes the `s1_min_rail` corner of a
        saved 1 GHz lock-time run, whose values there also follow `s1`. OVERFLOW becomes 1e400."""
        out = self.saved_run("lock-time", lambda i, st: (s1 or {}) if st["name"] == "s1_min_rail" else {},
                             lock_at=160, lock_rise=288, **kw)
        req = next(r for r in evidence.load(os.path.join(out, "manifest.json"))["requests"] if r["tag"] == "f100")
        path = os.path.join(out, "f100.envelope.json")
        env = evidence.load(path)
        edit(env["corners"][[st["name"] for st in req["states"]].index("s1_min_rail")])
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(env).replace(f'"{self.OVERFLOW}"', "1e400"))
        status = dllbench.grade(os.path.join(SIM, "lock-time"), out)
        with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
            return status, fh.read()

    OVERFLOW = "overflow"

    def test_a_broken_ref_train_cannot_move_the_due_sample_past_a_late_rise(self):
        late = {"lock_rise": 304}
        self.assertEqual(self.regrade(lambda corner: None, late)[0], 6)
        # Duplicating the preceding timestamp and moving it just one cycle
        # early both used to skip the low level at 288 for the high at 304.
        for name, shift in (("te_288", -16), ("te_288", -1), ("te_160", 1), ("te_16", -1), ("tclk_edge", 0.1)):
            def edit(corner):
                vals = {m["name"]: m for m in corner["measurements"]}
                if shift == -16:
                    vals[name]["value"] = vals["te_272"]["value"]
                else:
                    vals[name]["value"] += shift * self.T

            with self.subTest(name=name, shift=shift):
                status, text = self.regrade(edit, late)
                self.assertEqual(status, 1, text)
                self.assertIn(name, text)
                self.assertIn("NO VERDICT", text)
                self.assertNotIn("all corners pass", text)

    def test_six_digit_ref_times_do_not_skip_the_due_sample(self):
        # At 900 MHz, the printed time of edge 288 is just below te_160 + 128 T.
        period = 1 / 0.9e9
        first = 50e-12
        vals = self.corner_vals({"period_s": period, "window": {"j_end": 320}}, lock_at=160, lock_rise=304)
        for name in vals:
            if name.startswith("te_"):
                vals[name] = float(f"{vals[name]:.6g}")
        vals["tclk_edge"] = first
        self.assertLess(vals["te_288"], vals["te_160"] + 128 * period)
        self.assertIsNone(dllbench.normalize_sample_times(vals, period, 320, 0.0))
        facts = dllbench.grade_corner("samples", period, {"ref_ns": 0.0}, vals, 0.02, 320)
        self.assertIs(facts["lock_latency_ok"], False)

    def test_missing_observations_cannot_move_the_deadline_or_select_the_low_pin_rule(self):
        late, low = {"lock_rise": 304}, {"lock_rise": None, "lock_end": 0.0}
        for name, s1 in (("te_288", late), ("ds_288", late), ("rail_hi", low), ("rail_lo", low), ("d8_64", low)):
            for defect in ("null", "omitted", "absent"):
                def edit(corner):
                    m = next(m for m in corner["measurements"] if m["name"] == name)
                    if defect == "omitted":
                        corner["measurements"].remove(m)
                    else:
                        m.update(status="pass" if defect == "null" else "absent", value=None)

                with self.subTest(name=name, defect=defect):
                    status, text = self.regrade(edit, s1)
                    self.assertEqual(status, 1)
                    self.assertIn(name, text)
                    self.assertIn("NO VERDICT", text)
                    self.assertNotIn("all corners pass", text)

    def absent(self, *names):
        """An edit that reports no edge for each of `names`."""
        def edit(corner):
            for m in corner["measurements"]:
                if m["name"] in names:
                    m.update(status="absent", value=None)
        return edit

    def test_a_tap_that_stops_is_absent_to_the_end_and_has_no_lock_time(self):
        for first in (16, 1024):
            silent = [f"ds_{j}" for j in range(first, 1998, 16)] + ["d8_63", "d8_64", "perr"]
            status, text = self.regrade(self.absent(*silent))
            self.assertEqual(status, 6, text)
            self.assertIn("- harness: PASS", text)
            self.assertRegex(text, r"row 7 .*NOT all corners pass")

    def test_an_absent_delay_before_a_later_arrival_is_a_gap_and_cannot_move_the_deadline(self):
        """Delay settles at edge 160 and LOCK rises at 304, late for edge 288. Without ds_272 the settled
        run would start at 288 and the deadline would pass the rise."""
        late = {"lock_rise": 304}
        self.assertEqual(self.regrade(lambda corner: None, late)[0], 6)
        for names, later in ((["ds_272"], "ds_288"), (["ds_16"], "ds_32"), (["ds_1968", "ds_1984"], "d8_64")):
            with self.subTest(names=names):
                status, text = self.regrade(self.absent(*names), late)
                self.assertEqual(status, 1, text)
                self.assertIn(f"{names[-1]} has no delay, but {later} records a later edge", text)
                self.assertIn("NO VERDICT", text)

    def test_a_nonfinite_value_is_a_fault_whatever_the_rest_shows(self):
        """Read as absent, each value would hide the failure beside it: a later lock time moves the
        deadline past a late rise, and an unproven rail clearance credits a pin that stays low."""
        late, low = {"lock_rise": 304}, {"lock_rise": None, "lock_end": 0.0}
        for name, s1 in (("te_288", late), ("rail_hi", low), ("ds_1984", {}), ("lock_end", {})):
            def overflow(corner):
                next(m for m in corner["measurements"] if m["name"] == name)["value"] = self.OVERFLOW

            with self.subTest(name):
                if s1:
                    self.assertEqual(self.regrade(lambda corner: None, s1)[0], 6)
                status, text = self.regrade(overflow, s1)
                self.assertEqual(status, 1, text)
                self.assertRegex(text, rf"{name}=inf is not a finite number")
                self.assertNotIn("all corners pass", text)

    def test_an_engine_failure_is_a_fault_whatever_the_corner_reports(self):
        for fields, message in (({"engine_exit_code": 1}, "engine_exit_code=1"),
                                ({"engine_killed_by_signal": 9}, "killed by signal 9")):
            status, text = self.regrade(lambda corner: corner.update(fields))
            self.assertEqual(status, 1, text)
            self.assertIn(message, text)
        self.assertEqual(self.regrade(lambda corner: corner.update(engine_exit_code=0, engine_killed_by_signal=None))[0], 0)

    def test_a_slow_lock_fails_row_7(self):
        # lock settles at cycle 1200: 1.2 us at 1 GHz, over the 1 us limit
        status, text, _ = self.record("lock-time", lock_at=1200, lock_rise=1328)
        self.assertEqual(status, 6, text)
        self.assertRegex(text, r"row 7 .*NOT all corners pass")
        self.assertIn("- harness: PASS", text)

    def test_no_lock_time_fails_row_7(self):
        status, text, _ = self.record("lock-time", lock_at=None, lock_rise=None, perr=0.5, lock_end=0.0)
        self.assertEqual(status, 6, text)
        self.assertRegex(text, r"row 7 .*NOT all corners pass")

    def test_lock_stuck_low_in_a_passing_run_fails_row_12(self):
        status, text, _ = self.record("lock-time", lock_at=160, lock_rise=None, lock_end=0.0)
        self.assertEqual(status, 6, text)
        self.assertRegex(text, r"row 12 end-of-run LOCK .*NOT all corners pass")

    def test_lock_high_in_a_failing_run_fails_row_12(self):
        # delay locks at 2 T: row 8 fails, LOCK must stay low
        status, text, _ = self.record("lock-time", lock_at=160, lock_rise=160, d8=2 * self.T, perr=0.0)
        self.assertEqual(status, 6, text)
        self.assertRegex(text, r"row 12 end-of-run LOCK .*NOT all corners pass")
        self.assertRegex(text, r"row 12 128-cycle LOCK latency .*NOT all corners pass")

    def test_a_late_lock_rise_fails_the_latency(self):
        # lock at 160, LOCK only at 304 (> 160 + 128 cycles); end-of-run LOCK is high
        status, text, _ = self.record("lock-time", lock_at=160, lock_rise=304)
        self.assertEqual(status, 6, text)
        self.assertRegex(text, r"row 12 128-cycle LOCK latency .*NOT all corners pass")
        self.assertRegex(text, r"row 12 end-of-run LOCK on this DUT: all corners pass")

    LATENCY = "- row 12 128-cycle LOCK latency on this DUT"
    WRONG = "corner(s) with the wrong LOCK timing"
    NO_EVID = "corner(s) with insufficient LOCK evidence"

    def latency_line(self, text):
        return next(l for l in text.splitlines() if l.startswith(self.LATENCY))

    def test_missing_ls_samples_count_as_insufficient_evidence(self):
        status, text, n = self.record("lock-time", lock_at=160, lock_rise=288, drop_ls=True)
        self.assertEqual(status, 6, text)
        self.assertIn("- harness: PASS", text)
        line = self.latency_line(text)
        self.assertIn(f"{n} {self.NO_EVID}", line)
        self.assertNotIn(self.WRONG, line)
        self.assertRegex(text, r"row 7 on this DUT .*all corners pass")
        self.assertRegex(text, r"row 12 end-of-run LOCK on this DUT: all corners pass")

    def test_wrong_level_keeps_the_wrong_timing_reason_only(self):
        _, text, n = self.record("lock-time", lock_at=160, lock_rise=None, lock_end=0.0)
        line = self.latency_line(text)
        self.assertIn(f"{n} {self.WRONG}", line)
        self.assertNotIn(self.NO_EVID, line)

    def test_mixed_record_reports_each_count_once_per_corner(self):
        status, text, n = self.record(
            "lock-time", lock_at=160, lock_rise=288,
            per_corner=lambda i, st: {"drop_ls": True} if i % 2 == 0 else {"lock_rise": None})
        self.assertEqual(status, 6, text)
        line = self.latency_line(text)
        wrong = int(re.search(rf"(\d+) {re.escape(self.WRONG)}", line).group(1))
        absent = int(re.search(rf"(\d+) {re.escape(self.NO_EVID)}", line).group(1))
        self.assertEqual((wrong + absent, wrong > 0, absent > 0), (n, True, True), line)

    def test_latency_helper_row8_pass_branch(self):
        st = {"ref_ns": 0.0}
        v = self.corner_vals({"period_s": self.T, "window": {"j_end": 320}}, lock_at=160, lock_rise=288)
        f = lambda vals, lt=v["te_160"]: dllbench.lock_latency_ok(self.T, st, vals, 320, True, lt)
        self.assertTrue(f(v))
        self.assertTrue(f(dict(v, ls_304=0.0)))  # exact te == deadline
        self.assertIsNone(f(v, None))                      # no lock time
        w = dict(v)
        w.pop("ls_288")                                    # missing value at the deadline
        self.assertIsNone(f(w))
        self.assertIsNone(f(v, 1e-6))                      # deadline beyond the window
        self.assertFalse(f(dict(v, ls_288=0.0)))
        self.assertIsNone(f(dict(v, ls_288=math.inf)))

    def test_the_deadline_sample_allows_for_roundoff_only(self):
        T = self.T
        vals = {f"te_{j}": (j - 1) * T + 0.05 * T for j in range(16, 1999, 16)}
        vals.update({f"ls_{j}": float(j > 1104) for j in range(16, 1999, 16)})
        vals["te_1104"] = 1.10305e-6
        st = {"ref_ns": 900.0}
        deadline = dllbench.latency_deadline(T, st, 9.7505e-7 - 900e-9)
        self.assertGreater(deadline, vals["te_1104"])      # by one ulp: the two are the same time
        self.assertEqual(dllbench.deadline_sample(vals, 1998, deadline), (1104, 1.10305e-6, 0.0))
        self.assertIs(dllbench.lock_latency_ok(T, st, vals, 1998, True, 9.7505e-7 - 900e-9), False)
        # A sample 1 as early is before the deadline.
        self.assertEqual(dllbench.deadline_sample(vals, 1998, deadline + 1e-18)[0], 1120)

    def test_latency_helper_row8_fail_branch(self):
        st = {"ref_ns": 0.0}
        v = self.corner_vals({"period_s": self.T, "window": {"j_end": 320}}, lock_at=160, lock_rise=None)
        f = lambda vals: dllbench.lock_latency_ok(self.T, st, vals, 320, False, None)
        self.assertTrue(f(v))
        w = dict(v)
        w.pop("ls_32")
        self.assertIsNone(f(w))                            # a missing sample, no measured high
        self.assertFalse(f(dict(w, ls_64=1.0)))            # a measured high beats a missing sample
        self.assertIsNone(f(dict(v, ls_32=math.nan)))

    def test_false_lock_bench_requires_whole_run_evidence_as_well_as_lock_end(self):
        # 45 start-state runs over the five frequencies, less the two presets
        # that coincide with another state's on the stand-in (see
        # test_coinciding_presets_run_once_and_are_named): 43
        status, text, n = self.record("false-lock", lock_at=160, lock_rise=160, lock_end=0.0)
        self.assertEqual(status, 6, text)
        self.assertIn("- harness: PASS", text)
        self.assertRegex(text, r"row 12 whole-run LOCK history .*NOT all corners pass")
        self.assertIn("missing whole-run LOCK maximum", text)
        self.assertIn(f"{n} corner(s) without a proven row-8 result", self.end_of_run_line(text))

    def test_a_missing_lock_end_fails_row_12_as_absent_evidence(self):
        status, text, n = self.record("false-lock", lock_at=160, lock_rise=160, lock_end=None)
        self.assertEqual(status, 6, text)
        self.assertIn("- harness: PASS", text)
        line = self.end_of_run_line(text)
        self.assertEqual(line, f"{self.END_OF_RUN}NOT all corners pass ({n} {self.ABSENT}; a result, not a harness fault)")
        self.assertNotIn("inconsistent", line)

    def test_failing_row8_grades_whole_run_peak_even_if_every_sample_reads_low(self):
        for peak, expected in ((1.0, "NOT all corners pass"), (0.1, "all corners pass")):
            rc, text, _ = self.record("false-lock", lock_at=None, perr=0.5, lock_rise=None,
                                      lock_end=0.0, lock_peak=peak)
            self.assertEqual(rc, 6, text)
            self.assertIn(self.END_OF_RUN + "all corners pass", text)
            self.assertIn("128-cycle assertion deadline on this DUT: " + expected, text)

    def test_missing_and_inconsistent_lock_are_counted_apart(self):
        status, text, n = self.record("false-lock", lock_at=None, perr=0.5, lock_rise=160, lock_peak=1.0,
                                      per_corner=lambda i, st: {"lock_end": None if st["name"] == "s2_max_rail" else 1.0})
        self.assertEqual(status, 6, text)
        self.assertIn("- harness: PASS", text)
        self.assertEqual(self.end_of_run_line(text),
                         f"{self.END_OF_RUN}NOT all corners pass ({n - 5} {self.INCONSISTENT}, 5 {self.ABSENT}; a result, not a harness fault)")

    def test_the_graded_rows_come_from_the_saved_run_not_the_bench_directory(self):
        """One saved slow-lock run, graded with every bench directory (issue #252).

        grade() took the report heading and the graded rows from the live
        bench.json next to the saved manifest, so handed sim/power this run --
        lock-time samples and no power measurement -- reported "rows 10 ...
        all corners pass" and exited 0. The bench and the rows are the ones
        the manifest recorded; the record does not depend on the directory."""
        out = self.saved_run("lock-time", lock_at=1200, lock_rise=1328)
        records = set()
        for name in (*BENCHES, "no-such-bench"):
            status = dllbench.grade(os.path.join(SIM, name), out)
            with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
                text = fh.read()
            self.assertEqual(status, 6, name)
            self.assertIn("# lock-time bench record", text, name)
            self.assertIn("- spec rows: 7, 12; profile `samples`;", text, name)
            self.assertRegex(text, r"row 7 on this DUT .*NOT all corners pass", name)
            self.assertNotIn("rows 10 on this DUT", text, name)
            records.add(text)
        self.assertEqual(len(records), 1)

    def test_grade_cli_keeps_taking_the_bench_directory(self):
        """`dllbench.py grade BENCH_DIR OUT` is the call bench-run.sh makes: the
        first argument is still accepted, and -- as above -- not read."""
        out = self.saved_run("lock-time", lock_at=1200, lock_rise=1328)
        dllbench_py = os.path.join(HARNESS, "dllbench.py")
        p = subprocess.run([sys.executable, "-I", dllbench_py, "grade",
                            os.path.join(SIM, "power"), out],
                           capture_output=True, text=True, check=False)
        self.assertEqual(p.returncode, 6, p.stderr)
        with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
            self.assertIn("# lock-time bench record", fh.read())


class HarnessArity(unittest.TestCase):
    """The start-state arity leg expects the arity the manifest declares for each
    axis, not a hard 2 -- so a bench that deliberately sweeps one start state is
    not a harness fault (issue #92)."""

    def graded(self, bench, states=None, dut=DUT, **over):
        """Build `bench`, write one synthetic envelope per request (one corner per
        start state, `states` to restrict which), grade it, return (rc, record)."""
        out = os.path.join(scratch_dir(self), "o")
        bench_dir = os.path.join(SIM, bench)
        if bench == "false-lock":
            # The nominal frequency exercises all nine states and both clock
            # groups. Stage just these captures at 16 samples per period.
            cfg = evidence.load(os.path.join(bench_dir, "bench.json"))
            bench_dir = scratch_dir(self)
            with open(os.path.join(bench_dir, "bench.json"), "w", encoding="utf-8") as fh:
                json.dump(dict(cfg, freq_scales=[1.0]), fh)
            dut = powered_dut(bench_dir, tmax_s=62.5e-12)
        dllbench.build(bench_dir, out, dut, 1e9, 0.02, 5.0, "/osdi")
        man = evidence.load(os.path.join(out, "manifest.json"))
        ran = 0
        for req in man["requests"]:
            use = [st for st in req["states"] if states is None or st["name"] in states]
            if not use:
                continue  # a request none of the restricted states fall in
            ran += 1
            env = ic_envelope([ic_corner(f"tt_27_1v2_{st['name']}", st, **over) for st in use])
            if bench == "false-lock":
                for corner in env["corners"]:
                    passing_artifact(out, req, corner)
            with open(os.path.join(out, f"{req['tag']}.envelope.json"), "w", encoding="utf-8") as fh:
                json.dump(env, fh)
        self.assertTrue(ran, f"{bench} declares none of {states}")
        for req in man["requests"]:
            path = os.path.join(out, f"{req['tag']}.envelope.json")
            if not os.path.exists(path):  # the request has no state in `states`: nothing ran, nothing to grade
                man["requests"] = [r for r in man["requests"] if os.path.exists(os.path.join(out, f"{r['tag']}.envelope.json"))]
                with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as fh:
                    json.dump(man, fh)
                break
        rc = dllbench.grade(os.path.join(SIM, bench), out)
        with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
            return rc, fh.read()

    def test_single_start_state_bench_is_not_a_harness_fault(self):
        # 1 is the harness-fault code, and that is what this test is about. The
        # clean exit differs by bench: `phase` grades its rows on any DUT, so it
        # is 0; `power` on the stand-in cannot grade row 10, so it is 6 (issue
        # #94) -- a missing verdict, still not a harness fault.
        for bench, clean in (("phase", 0), ("power", 6)):
            rc, record = self.graded(bench)
            self.assertIn("- harness: PASS", record, bench)
            self.assertNotIn("distinct start states", record, bench)
            self.assertNotEqual(rc, 1, bench)
            self.assertEqual(rc, clean, bench)

    def test_phase_and_power_require_strict_ripple_even_when_klt_passes(self):
        dut = powered_dut(scratch_dir(self), supply_current=True)
        for bench, rows in (("phase", "3, 4, 5"), ("power", "10")):
            with self.subTest(bench=bench):
                rc, record = self.graded(bench, dut=dut, vcpp=0.005, pavg=1.0)
                self.assertEqual(rc, 6, record)
                self.assertIn(f"rows {rows} on this DUT: NOT all corners pass", record)
                self.assertIn("1 corner(s) not locked in the window", record)
                rc, record = self.graded(bench, dut=dut, vcpp=0.004999, pavg=1.0)
                self.assertEqual(rc, 0, record)

    def test_read_back_leg_still_bites_on_a_single_state_bench(self):
        # the one leg that actually proves the axis took effect: move the vic
        # read-back off its swept source value.
        rc, record = self.graded("power", ic_seen=0.9)
        self.assertIn("- harness: FAIL", record)
        self.assertIn("ic_seen=0.9 but vic=0.0", record)
        self.assertEqual(rc, 1)

    def test_nine_state_benches_keep_grading_clean(self):
        # the per-axis expectation must not turn the full nine-state grid red
        # (vic sweeps 6 distinct values at 1 GHz, the other axes 2).
        # lock-time's fixture carries no te_/ds_/ls_ samples, so rows 7 and 12
        # honestly have no lock time: a result (6), still not a harness fault.
        for bench, clean in (("false-lock", 0), ("lock-time", 6)):
            rc, record = self.graded(bench)
            self.assertIn("- harness: PASS", record, bench)
            self.assertNotIn("distinct start states", record, bench)
            self.assertEqual(rc, clean, bench)

    def test_multi_state_axis_short_of_its_declared_arity_is_a_problem(self):
        # s1_min_rail (vic 0.0) and s3_mid (vic 0.5) are 2 distinct vic values --
        # enough for the old hard floor of 2, short of the 6 the manifest declares.
        rc, record = self.graded("false-lock", states=("s1_min_rail", "s3_mid"))
        self.assertIn("- harness: FAIL", record)
        self.assertIn("vic: an initial-condition sweep needs >= 6 distinct start states, saw 2", record)
        self.assertEqual(rc, 1)

    def test_declared_arity_is_per_axis_not_the_state_count(self):
        out = os.path.join(scratch_dir(self), "o")
        dllbench.build(os.path.join(SIM, "false-lock"), out, DUT, 1e9, 0.02, 5.0, "/osdi")
        reqs = {r["tag"]: r for r in evidence.load(os.path.join(out, "manifest.json"))["requests"]}
        self.assertEqual(len(reqs["f100"]["states"]), 8)
        self.assertEqual(len(reqs["f100c200"]["states"]), 1)
        declared = {a: len({st["ic"][a] for st in reqs["f100"]["states"]}) for a in dllbench.AXES}
        self.assertEqual(declared, {"vic": 6, "vton": 2, "vtdis": 2, "vtre": 2, "vtclk": 1})
        self.assertEqual({a: len({st["ic"][a] for st in reqs["f100c200"]["states"]}) for a in dllbench.AXES},
                         {"vic": 1, "vton": 1, "vtdis": 1, "vtre": 1, "vtclk": 1})


class PicosecondCells(unittest.TestCase):
    """fmt_ps is the one rule for a picosecond cell, here and in the reports that import this harness (issue #540)."""

    def cells(self, v):
        head, _, row = dllbench.corner_table("phase", [("r", "cold", 1e-9, {}, v, {"on_rail": False, "lock_time_s": None})])
        return dict(zip((c.strip() for c in head.split("|")[1:-1]), (c.strip() for c in row.split("|")[1:-1])))

    def test_seconds_read_in_picoseconds_to_a_tenth_and_a_missing_value_reads_a_dash(self):
        for seconds, cell in ((None, "-"), (0.0, "0.0"), (125.06e-12, "125.1"), (125.04e-12, "125.0"),
                              (-3.2e-12, "-3.2"), (1e-9, "1000.0")):
            self.assertEqual(dllbench.fmt_ps(seconds), cell)

    def test_the_corner_table_renders_missing_zero_and_fractional_delays(self):
        cells = self.cells({"d8_64": 125.06e-12, "s1": 0.0, **{f"s{k}": 125.06e-12 for k in range(2, dllbench.TAPS)}})
        self.assertEqual(cells["delay (ps)"], "125.1")
        self.assertEqual(cells["tap delays s0..s8 (ps)"], " / ".join(["-", "0.0"] + ["125.1"] * (dllbench.TAPS - 2)))
        self.assertEqual(self.cells({})["delay (ps)"], "-")

    def test_every_picosecond_cell_of_the_corner_table_follows_fmt_ps(self):
        with mock.patch.object(dllbench, "fmt_ps", lambda x: "PS"):
            cells = self.cells({})
        self.assertEqual(cells["delay (ps)"], "PS")
        self.assertEqual(cells["tap delays s0..s8 (ps)"], " / ".join(["PS"] * dllbench.TAPS))


if __name__ == "__main__":
    unittest.main()
