"""noise-method provenance is read from the envelope, not the host disk.

`sim/noise-method/summarize.py` records its OSDI and PDK provenance lines the
way every other `sim/` summarizer does (#99, #119, #125): the OSDI hashes come
from `environment.osdi_preload` of the envelope the run wrote, and the PDK tag
from `sim/pdk.json` -- never from re-hashing `$SG13G2_OSDI_DIR` on the
summarizing host. The old disk re-hash recorded host state, not what the
simulation loaded: without `SG13G2_OSDI_DIR` set it silently emitted an empty
OSDI line, and with a different on-disk tree it stamped the wrong hashes onto
an old run's record.

These tests re-run `summarize` on a scratch copy of the committed
`20261115T041503Z` corpus (append-only evidence: the committed tree itself is
never written) with `SG13G2_OSDI_DIR` scrubbed from the environment, and pin:

- the scratch record reproduces the committed `record.md` line-for-line, with
  three exceptions only: the UTC stamp line, which carries the wall clock of the
  re-run; the PDK line, which carries the live `sim/pdk.json` pin rather than the
  pin of the run that was committed; and -- the one approved wording change
  (#250) -- the Method section's `Equivalent` paragraph, whose archived text
  says one refinement run where the record's own Injection calibration reports
  the mean of two. The expectation carries exactly that paragraph replaced;
- the calibration paragraph on replay reports the mean of the two refinement
  probes at the staged amplitudes, and the graded failure is still the pooled
  sigma_t one;
- the final amplitude in the scratch record matches the staged calibration
  commands when rounding the first amplitude affects the second;
- a mutated `osdi_preload` sha256 in the envelope moves the OSDI line, the
  mutation control proving the line follows the envelope and not disk;
- a scratch `sim/` tree whose `pdk.json` pins `vX` renders its PDK line with
  `vX`, proving the line follows `pdk.json` and not a tag hardcoded in
  `summarize.py`;
- a bare `summarize.py` exits 2 with the `Usage:` text and no traceback, and
  the usage documents the real argument lists of `calibrate`/`calibrate2`.

The committed corpus is a graded FAIL (pooled sigma_t outside the 0014
tolerance), so a successful summarize of it exits 1 deterministically; the
record is still written.

Nothing here simulates.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(os.path.dirname(HERE))
NOISE_METHOD = os.path.join(SIM, "noise-method")
RESULTS = os.path.join(NOISE_METHOD, "results", "20261115T041503Z")
STAMP_LINE = 7  # 0-based index of "- Stamp: ... (UTC ...)", line 8: the re-run's wall clock
PDK_LINE = 10  # 0-based index of "- PDK: ... (sim/pdk.json)", line 11: the live sim/pdk.json pin
# #250: the Method section's `Equivalent` paragraph as the archived record
# carries it, and as the generator writes it after the approved shortening. The
# archived text describes a procedure (one refinement run) that its own
# Injection calibration section contradicts (the mean of two); the evidence is
# append-only, so the replay expectation is the archived text with exactly this
# paragraph replaced.
EQUIVALENT_ARCHIVED = (
    "- Equivalent: ONE shunt `trnoise` current source at the stage output node",
    "  (`Ieq out 0 dc=0 trnoise(IA 1p)`), sized by per-deck calibration: a probe run at",
    "  IA = 1e-09 A measures the delivered output rms, and one refinement run at the",
    "  scaled amplitude corrects the residual non-linearity of the scaling; IA scales",
    "  linearly (LTI network) to reproduce sigma_v. The sizing is measured on the same",
    "  deck that the seeded runs use, so no transfer-function model of the injection",
    "  path is needed.",
)
EQUIVALENT_APPROVED = (
    "- Equivalent: ONE shunt `trnoise` current source at the stage output node",
    "  (`Ieq out 0 dc=0 trnoise(IA 1p)`), sized by per-deck calibration: IA scales",
    "  linearly (LTI network) to reproduce sigma_v, and the sizing is measured on the",
    "  same deck that the seeded runs use, so no transfer-function model of the",
    "  injection path is needed. The procedure, the readings it averages and the IA",
    "  it applies are in Injection calibration below.",
)


def run_summarize(*args, script=None):
    """Run summarize.py isolated, with SG13G2_OSDI_DIR scrubbed from the env."""
    env = {k: v for k, v in os.environ.items() if k != "SG13G2_OSDI_DIR"}
    script = script or os.path.join(NOISE_METHOD, "summarize.py")
    return subprocess.run(
        [sys.executable, "-I", script, *args],
        capture_output=True,
        text=True,
        env=env,
    )


def scratch_copy(parent=None):
    """Temp copy of the committed corpus under its own basename (the Stamp line
    names the directory); the committed tree is never written. `parent` places
    it under that directory instead of its own temp root."""
    root = parent or tempfile.mkdtemp()
    scratch = os.path.join(root, os.path.basename(RESULTS))
    shutil.copytree(RESULTS, scratch)
    return root, scratch


def pinned_tree(tag):
    """Temp `sim/` tree whose `pdk.json` pins `tag`, around a scratch copy of
    the corpus: a copy of `summarize.py` (it reads `pdk.json` from next to its
    own directory) and a symlink to `harness` (it imports `../harness/evidence`)."""
    root = tempfile.mkdtemp()
    sim = os.path.join(root, "sim")
    noise_method = os.path.join(sim, "noise-method")
    results = os.path.join(noise_method, "results")
    os.makedirs(results)
    script = os.path.join(noise_method, "summarize.py")
    shutil.copy(os.path.join(NOISE_METHOD, "summarize.py"), script)
    os.symlink(os.path.join(SIM, "harness"), os.path.join(sim, "harness"))
    with open(os.path.join(sim, "pdk.json"), "w", encoding="utf-8") as fh:
        json.dump({"release_tag": tag}, fh)
    _, scratch = scratch_copy(results)
    return root, script, scratch


def record_lines(out_dir):
    with open(os.path.join(out_dir, "record.md"), encoding="utf-8") as fh:
        return fh.read().splitlines()


def vmrms_of(out_dir, tag):
    """The monitor-node rms a run's envelope recorded."""
    with open(os.path.join(out_dir, f"{tag}.envelope.json"), encoding="utf-8") as fh:
        corner = json.load(fh)["corners"][0]
    return next(r["value"] for r in corner["measurements"] if r["name"] == "vmrms")


def staged_amplitudes(out_dir):
    """The `trnoise` amplitude literal of each staged deck: the current its runs applied."""
    amps = []
    for deck in ("nm_sigma.spice", "nm_edge.spice"):
        with open(os.path.join(out_dir, "decks", deck), encoding="utf-8") as fh:
            amps += re.findall(r"trnoise\((\S+) 1p\)", fh.read())
    return amps


class RecordReproduction(unittest.TestCase):
    def approved_expectation(self):
        """The committed record with its `Equivalent` paragraph replaced by the
        approved one (#250). The archived paragraph must be there exactly once:
        the exception is pinned to that text and to nothing else."""
        committed = record_lines(RESULTS)
        old = list(EQUIVALENT_ARCHIVED)
        starts = [
            i
            for i in range(len(committed) - len(old) + 1)
            if committed[i : i + len(old)] == old
        ]
        self.assertEqual(
            len(starts), 1, "archived `Equivalent` paragraph not found exactly once"
        )
        start = starts[0]
        return (
            committed[:start]
            + list(EQUIVALENT_APPROVED)
            + committed[start + len(old) :]
        )

    def test_summarize_reproduces_committed_record_without_osdi_dir(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)
        proc = run_summarize("summarize", scratch)
        self.assertEqual(proc.returncode, 1, proc.stderr)  # the corpus is a graded FAIL
        committed = self.approved_expectation()
        produced = record_lines(scratch)
        self.assertEqual(len(produced), len(committed))
        self.assertTrue(
            committed[STAMP_LINE].startswith("- Stamp: 20261115T041503Z (UTC "),
            f"line {STAMP_LINE + 1} of the committed record is not the stamp: {committed[STAMP_LINE]!r}",
        )
        self.assertRegex(
            committed[PDK_LINE],
            r"^- PDK: IHP-Open-PDK \S+ \(sim/pdk\.json\)$",
            f"line {PDK_LINE + 1} of the committed record is not the PDK line: {committed[PDK_LINE]!r}",
        )
        for i, (want, got) in enumerate(zip(committed, produced)):
            if i in (STAMP_LINE, PDK_LINE):
                continue
            self.assertEqual(got, want, f"record.md line {i + 1} differs")

    def test_replay_keeps_the_two_probe_calibration_and_the_pooled_jitter_failure(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)
        proc = run_summarize("summarize", scratch)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        lines = record_lines(scratch)

        # run.sh stages the refinement runs at the `calibrate` output of the probe run.
        staged = run_summarize("calibrate", scratch, "sigma-probe", "1e-9")
        self.assertEqual(staged.returncode, 0, staged.stderr)
        readings = [
            vmrms_of(scratch, tag) for tag in ("sigma-refine1", "sigma-refine2")
        ]
        refinement = next(
            l for l in lines if l.startswith("- Two refinement runs at IA_1 = ")
        )
        self.assertTrue(
            refinement.startswith(
                f"- Two refinement runs at IA_1 = {staged.stdout.strip()} A deliver"
                f" {sum(readings) / len(readings):.6e} V mean"
            ),
            refinement,
        )

        # The seeded decks carry the final amplitude the record states.
        final = next(l for l in lines if l.startswith("- Final amplitude:"))
        applied = final.rsplit(" = ", 1)[-1]
        self.assertEqual(
            [f"{amp} A" for amp in staged_amplitudes(RESULTS)], [applied, applied]
        )

        # The graded failure is the archived pooled sigma_t one, and only it.
        self.assertEqual(
            [l for l in lines if l.startswith("- FAIL: ")],
            [
                (
                    "- FAIL: pooled sigma_t 1.328167e-13 s outside ±25 % (fixed in 0014"
                    " before the run) of 2.211482e-13 s"
                )
            ],
        )

    def test_final_amplitude_matches_staged_deck_calibration(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)
        probe_path = os.path.join(scratch, "sigma-probe.envelope.json")
        with open(probe_path, encoding="utf-8") as fh:
            probe = json.load(fh)
        readings = probe["corners"][0]["measurements"]
        vmrms = next(reading for reading in readings if reading["name"] == "vmrms")
        vmrms["value"] = 6.78455e-6
        with open(probe_path, "w", encoding="utf-8") as fh:
            json.dump(probe, fh)

        first = run_summarize("calibrate", scratch, "sigma-probe", "1e-9")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stdout.strip(), "1.015447e-06")
        final = run_summarize("calibrate2", scratch, first.stdout.strip())
        self.assertEqual(final.returncode, 0, final.stderr)
        self.assertEqual(final.stdout.strip(), "1.046149e-06")

        report = run_summarize("summarize", scratch)
        self.assertEqual(report.returncode, 1, report.stderr)  # graded jitter failure
        line = next(
            line
            for line in record_lines(scratch)
            if line.startswith("- Final amplitude:")
        )
        self.assertEqual(line.rsplit(" = ", 1)[-1], f"{final.stdout.strip()} A")


class EnvelopeProvenance(unittest.TestCase):
    def test_osdi_line_follows_the_envelope_not_disk(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)
        env_path = os.path.join(scratch, "sigma-s1.envelope.json")
        with open(env_path, encoding="utf-8") as fh:
            env = json.load(fh)
        for entry in env["environment"]["osdi_preload"]:
            entry["sha256"] = "0123456789abcdef" + "0" * 48
        with open(env_path, "w", encoding="utf-8") as fh:
            json.dump(env, fh)
        proc = run_summarize("summarize", scratch)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        osdi_lines = [l for l in record_lines(scratch) if l.startswith("- OSDI")]
        self.assertEqual(len(osdi_lines), 1)
        self.assertIn("0123456789abcdef", osdi_lines[0])


class PdkProvenance(unittest.TestCase):
    def test_pdk_line_follows_pdk_json_not_a_hardcoded_tag(self):
        root, script, scratch = pinned_tree("vX")
        self.addCleanup(shutil.rmtree, root, True)
        proc = run_summarize("summarize", scratch, script=script)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        pdk_lines = [l for l in record_lines(scratch) if l.startswith("- PDK")]
        self.assertEqual(pdk_lines, ["- PDK: IHP-Open-PDK vX (sim/pdk.json)"])


class CliGuard(unittest.TestCase):
    def test_no_arguments_exits_2_with_usage_and_no_traceback(self):
        proc = run_summarize()
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("Usage:", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_usage_documents_the_real_argument_lists(self):
        proc = run_summarize()
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("calibrate OUT TAG IA", proc.stderr)
        self.assertIn("calibrate2 OUT IA_1", proc.stderr)


class EnvelopeScreening(unittest.TestCase):
    WARN = {
        "severity": "warning",
        "code": "nonconvergence",
        "message": "Warning: Dynamic gmin stepping failed",
    }
    ERR = {
        "severity": "error",
        "code": "model_load",
        "message": "model load failed",
    }

    def _edit(self, scratch, tag, fn):
        path = os.path.join(scratch, f"{tag}.envelope.json")
        with open(path, encoding="utf-8") as fh:
            env = json.load(fh)
        fn(env)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(env, fh)

    def test_warning_on_measurement_input_is_recorded_without_new_failure(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)
        self._edit(scratch, "sigma-s1", lambda e: e["corners"][0]["diagnostics"].append(self.WARN))
        proc = run_summarize("summarize", scratch)
        self.assertEqual(proc.returncode, 1)
        lines = record_lines(scratch)
        self.assertIn("## Simulator notices", lines)
        self.assertTrue(any("sigma-s1" in l and "Dynamic gmin stepping failed" in l for l in lines))
        self.assertEqual(len([l for l in lines if l.startswith("- FAIL: ")]), 1)

    def test_warning_on_abort_probe_is_recorded_without_failing_probe(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)
        self._edit(scratch, "abort", lambda e: e["corners"][0]["diagnostics"].append(self.WARN))
        proc = run_summarize("summarize", scratch)
        self.assertEqual(proc.returncode, 1)
        lines = record_lines(scratch)
        self.assertIn("## Simulator notices", lines)
        self.assertTrue(any("abort" in l and "Dynamic gmin stepping failed" in l for l in lines))
        self.assertEqual(len([l for l in lines if l.startswith("- FAIL: ")]), 1)

    def test_error_diagnostic_on_measurement_input_fails_summarize(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)
        self._edit(scratch, "sigma-s1", lambda e: e["corners"][0]["diagnostics"].append(self.ERR))
        proc = run_summarize("summarize", scratch)
        self.assertEqual(proc.returncode, 1)
        lines = record_lines(scratch)
        fails = [l for l in lines if l.startswith("- FAIL: ")]
        self.assertTrue(any("sigma-s1" in l and "model load failed" in l for l in fails), fails)

    def test_envelope_level_error_on_measurement_input_fails_cleanly(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)

        def to_error(env):
            env.clear()
            env["error"] = {"code": "batch_no_capacity", "message": "no capacity"}

        self._edit(scratch, "sigma-s1", to_error)
        proc = run_summarize("summarize", scratch)
        self.assertEqual(proc.returncode, 1)
        self.assertNotIn("Traceback", proc.stderr)
        lines = record_lines(scratch)
        self.assertTrue(any("batch_no_capacity" in l for l in lines), lines)

    def test_faulted_calibration_inputs_write_a_record_before_reduction(self):
        def fault(env):
            corner = env["corners"][0]
            corner["diagnostics"].extend((self.ERR, self.WARN))
            vmrms = next(m for m in corner["measurements"] if m["name"] == "vmrms")
            vmrms.update(value=None, status="error")

        for tag in ("sigma-probe", "sigma-refine2"):
            with self.subTest(tag=tag):
                root, scratch = scratch_copy()
                self.addCleanup(shutil.rmtree, root, True)
                os.unlink(os.path.join(scratch, "record.md"))
                self._edit(scratch, tag, fault)
                proc = run_summarize("summarize", scratch)
                self.assertEqual(proc.returncode, 1)
                lines = record_lines(scratch)
                self.assertTrue(any(tag in line and self.ERR["message"] in line for line in lines))
                self.assertTrue(any(tag in line and self.WARN["message"] in line for line in lines))

    def test_unrelated_error_on_abort_probe_still_fails(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)
        self._edit(scratch, "abort", lambda e: e["corners"][0]["diagnostics"].append(self.ERR))
        proc = run_summarize("summarize", scratch)
        self.assertEqual(proc.returncode, 1)
        lines = record_lines(scratch)
        fails = [l for l in lines if l.startswith("- FAIL: ")]
        self.assertTrue(any("abort" in l and "model load failed" in l for l in fails), fails)

    def test_abort_probe_rejects_a_measurement_with_a_similar_name(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)
        diag = {"severity": "error", "code": "measurement", "message": "measurement 't65_20' produced no value"}
        self._edit(scratch, "abort", lambda e: e["corners"][0]["diagnostics"].append(diag))
        proc = run_summarize("summarize", scratch)
        self.assertEqual(proc.returncode, 1)
        self.assertTrue(any(line.startswith("- FAIL: abort") and diag["message"] in line
                            for line in record_lines(scratch)))

    def test_abort_probe_without_timestep_too_small_fails(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)

        def clear_abort(env):
            env["status"] = "pass"
            env["passed"] = 1
            env["errored"] = 0
            env["corners"][0]["status"] = "pass"
            env["corners"][0]["diagnostics"] = []

        self._edit(scratch, "abort", clear_abort)
        proc = run_summarize("summarize", scratch)
        self.assertEqual(proc.returncode, 1)
        lines = record_lines(scratch)
        self.assertTrue(any("abort probe did not produce timestep_too_small" in l for l in lines))

    def test_recovered_timestep_warning_cannot_certify_an_abort(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)

        def recover(env):
            env.update(status="pass", passed=1, errored=0)
            corner = env["corners"][0]
            corner.update(status="pass", diagnostics=[
                {"code": "timestep_too_small", "severity": "warning", "message": "retried timestep"}
            ])
            corner["measurements"][0].update(status="pass", value=2e-9)

        self._edit(scratch, "abort", recover)
        proc = run_summarize("summarize", scratch)
        self.assertEqual(proc.returncode, 1)
        record = "\n".join(record_lines(scratch))
        self.assertIn("abort probe did not produce timestep_too_small", record)
        self.assertIn("[timestep_too_small] retried timestep", record)
        self.assertNotIn("aborts the transient at the first input edge", record)

        # Even an errored run cannot use a warning to excuse an unrelated abort.
        def other_failure(env):
            env.update(status="error", passed=0, errored=1)
            corner = env["corners"][0]
            corner["status"] = "error"
            corner["diagnostics"].append(
                {"code": "analysis_aborted", "severity": "error", "message": "transient interrupted"}
            )

        self._edit(scratch, "abort", other_failure)
        proc = run_summarize("summarize", scratch)
        self.assertEqual(proc.returncode, 1)
        record = "\n".join(record_lines(scratch))
        self.assertIn("abort probe did not produce timestep_too_small", record)
        self.assertIn("[analysis_aborted] transient interrupted", record)
        self.assertIn("[timestep_too_small] retried timestep", record)

    def test_calibration_reduction_failure_keeps_notices(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)
        self._edit(scratch, "noise", lambda e: e["corners"][0]["diagnostics"].append(self.WARN))

        def null_rms(env):
            rms = next(m for m in env["corners"][0]["measurements"] if m["name"] == "vmrms")
            rms["value"] = None

        for stage, tag, args in (("calibrate", "sigma-probe", ("sigma-probe", "1e-9")),
                                 ("calibrate2", "sigma-refine2", ("1e-9",))):
            with self.subTest(stage=stage):
                Path(scratch, "record.md").unlink(missing_ok=True)
                self._edit(scratch, tag, null_rms)
                proc = run_summarize(stage, scratch, *args)
                self.assertEqual(proc.returncode, 1)
                record = "\n".join(record_lines(scratch))
                self.assertIn(f"{tag} measured no noise", record)
                self.assertIn(self.WARN["message"], record)

    def test_derive_and_calibrate_allow_warnings_and_reject_errors(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)
        self._edit(scratch, "noise", lambda e: e["corners"][0]["diagnostics"].append(self.WARN))
        self.assertEqual(run_summarize("derive", scratch).returncode, 0)
        cal = run_summarize("calibrate", scratch, "sigma-probe", "1e-9")
        self.assertEqual(cal.returncode, 0, cal.stderr)
        cal2 = run_summarize("calibrate2", scratch, cal.stdout.strip())
        self.assertEqual(cal2.returncode, 0, cal2.stderr)

        self._edit(scratch, "noise", lambda e: e["corners"][0]["diagnostics"].append(self.ERR))
        for args in (("derive", scratch), ("calibrate", scratch, "sigma-probe", "1e-9"),
                     ("calibrate2", scratch, cal.stdout.strip())):
            with self.subTest(stage=args[0]):
                Path(scratch, "record.md").unlink(missing_ok=True)
                proc = run_summarize(*args)
                self.assertEqual(proc.returncode, 1)
                self.assertEqual(proc.stdout, "")
                lines = record_lines(scratch)
                self.assertTrue(any(line.startswith("- FAIL: noise ") and self.ERR["message"] in line for line in lines))
                self.assertTrue(any(line.startswith("- noise ") and self.WARN["message"] in line for line in lines))

    def test_failed_calibration_keeps_notices_from_earlier_stages(self):
        root, scratch = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)
        Path(scratch, "record.md").unlink()
        for tag in ("vth", "abort"):
            warning = {**self.WARN, "message": f"{tag} gmin warning"}
            self._edit(scratch, tag, lambda env, warning=warning: env["corners"][0]["diagnostics"].append(warning))
        self._edit(scratch, "sigma-probe", lambda env: env["corners"][0]["diagnostics"].append(self.ERR))
        self.assertEqual(run_summarize("derive", scratch).returncode, 0)

        proc = run_summarize("calibrate", scratch, "sigma-probe", "1e-9")
        self.assertEqual(proc.returncode, 1, proc.stderr)
        lines = record_lines(scratch)
        self.assertTrue(any(line.startswith("- FAIL: sigma-probe ") and self.ERR["message"] in line for line in lines))
        for tag in ("vth", "abort"):
            self.assertTrue(any(line.startswith(f"- {tag} ") and f"{tag} gmin warning" in line for line in lines))
        self.assertFalse(any(line.startswith("- FAIL: abort ") for line in lines))

    def test_runner_records_available_diagnostics_and_preserves_submit_exit(self):
        root, fixtures = scratch_copy()
        self.addCleanup(shutil.rmtree, root, True)
        source = Path(NOISE_METHOD)
        bench = Path(root) / "sim" / source.name
        bench.mkdir(parents=True)
        for name in ("run.sh", "summarize.py", "requests", "decks"):
            (bench / name).symlink_to(source / name)
        harness = bench.parent / "harness"
        harness.mkdir()
        (harness / "evidence.py").symlink_to(Path(SIM) / "harness" / "evidence.py")
        (harness / "preflight.sh").write_text("""\
sim_preflight() { :; }
sim_stage_inputs() {
    mkdir -p "$2"
    cp -rL "$1/requests" "$1/decks" "$2/"
}
sim_submit() {
    if [[ "$2" == "$FAIL_TAG" ]]; then
        if [[ -f "$FAIL_ENVELOPE" ]]; then
            cp "$FAIL_ENVELOPE" "$1/$2.envelope.json"
        fi
        return "$FAIL_RC"
    fi
    cp "$FIXTURES/$2.envelope.json" "$1/"
    if [[ "$2" == abort ]]; then return 4; fi
}
""")
        self._edit(fixtures, "vth", lambda env: env["corners"][0]["diagnostics"].append(self.WARN))
        for tag, rc, payload in (("noise", 4, "fault"), ("abort", 5, "fault"),
                                 ("sigma-probe", 4, "fault"), ("sigma-refine2", 4, "fault"),
                                 ("sigma-s1", 3, "missing"), ("edge-s1", 4, "fault")):
            with self.subTest(tag=tag):
                fixture = Path(root) / f"{tag}.envelope.json"
                if payload == "fault":
                    fixture.write_text(json.dumps({
                        "status": "error", "corner_count": 1, "passed": 0, "corners": [{
                            "status": "error", "diagnostics": [
                                {"severity": "error", "code": "analysis_aborted", "message": "transient interrupted"},
                                {**self.WARN, "message": "failed submission gmin warning"},
                            ],
                        }],
                    }))
                out = Path(root) / tag
                proc = subprocess.run(
                    ["bash", str(bench / "run.sh")], check=False, capture_output=True, text=True,
                    env={**os.environ, "NOISE_METHOD_RESULTS_DIR": str(out), "FIXTURES": fixtures,
                         "FAIL_TAG": tag, "FAIL_RC": str(rc), "FAIL_ENVELOPE": str(fixture)},
                )
                self.assertEqual(proc.returncode, rc, proc.stderr)
                self.assertTrue((out / "record.md").is_file(), proc.stderr)
                record = (out / "record.md").read_text()
                self.assertIn("Verdict: **FAIL**", record)
                self.assertIn(f"{tag}: simulator submission exited {rc}", record)
                self.assertIn(self.WARN["message"], record)
                self.assertNotIn("unreadable envelope", record)
                if payload == "fault":
                    self.assertIn("[analysis_aborted] transient interrupted", record)
                    self.assertIn("failed submission gmin warning", record)


if __name__ == "__main__":
    unittest.main()
