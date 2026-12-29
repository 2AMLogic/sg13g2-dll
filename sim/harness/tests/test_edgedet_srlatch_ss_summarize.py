"""Fixture tests for sim/edgedet-srlatch-ss/summarize.py (stdlib unittest).

    python3 -I -m unittest discover -s sim/harness/tests

Exercises the shared option-(b) diagnostic screen and the bench-local
exemption for `CROSS_MEAS` `measurement` crossing cards on scratch copies of
the committed `20261121T010654Z` corpus (append-only evidence: the committed
tree is never written). Nothing here simulates.
"""
import json
import os
from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(os.path.dirname(HERE))
SUMMARIZE = os.path.join(SIM, "edgedet-srlatch-ss", "summarize.py")
CORPUS = os.path.join(SIM, "edgedet-srlatch-ss", "results", "20261121T010654Z")


def _gmin_warning():
    return {
        "severity": "warning",
        "code": "nonconvergence",
        "message": "Warning: Dynamic gmin stepping failed",
    }


def _info_recovery():
    return {
        "severity": "info",
        "code": "dc_homotopy_recovery",
        "message": "DC operating point recovered via source stepping",
        "recovered_via": "source_stepping",
    }


def _cross_meas_error(name="t_q_r"):
    return {
        "severity": "error",
        "code": "measurement",
        "message": f"measurement '{name}' produced no value -- ngspice reported: out of interval",
    }


def _unrelated_error():
    return {
        "severity": "error",
        "code": "model_load",
        "message": "model load failed",
    }


class EdgedetSrlatchSsSummarize(unittest.TestCase):
    def _run(self, edit=None, drop=False, raw=None):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        env_path = os.path.join(tmp, "esrl.envelope.json")
        if raw is not None:
            with open(env_path, "w", encoding="utf-8") as fh:
                fh.write(raw)
        elif not drop:
            shutil.copy(os.path.join(CORPUS, "esrl.envelope.json"), env_path)
            if edit is not None:
                with open(env_path, encoding="utf-8") as fh:
                    env = json.load(fh)
                edit(env)
                with open(env_path, "w", encoding="utf-8") as fh:
                    json.dump(env, fh)
        proc = subprocess.run(
            [sys.executable, "-I", SUMMARIZE, tmp],
            capture_output=True,
            text=True,
        )
        self.assertNotIn("Traceback", proc.stderr)
        rec_path = os.path.join(tmp, "record.md")
        record = None
        if os.path.exists(rec_path):
            with open(rec_path, encoding="utf-8") as fh:
                record = fh.read()
        return proc.returncode, record, proc.stderr

    def test_committed_corpus_reproduces_record_cleanly(self):
        rc, record, stderr = self._run()
        self.assertEqual((rc, stderr), (0, ""))
        with open(os.path.join(CORPUS, "record.md"), encoding="utf-8") as fh:
            self.assertEqual(record, fh.read())

    def test_warning_and_info_diagnostics_are_notices_not_faults(self):
        def add_notices(env):
            env["corners"][0]["diagnostics"] = [_gmin_warning(), _info_recovery()]

        rc, record, stderr = self._run(add_notices)
        self.assertEqual((rc, stderr), (0, ""))
        self.assertIn("## Simulator notices", record)
        self.assertIn("Warning: Dynamic gmin stepping failed", record)
        self.assertIn("(recovered via source_stepping)", record)
        self.assertNotIn("## Problems", record)
        self.assertIn("SETS AND HOLDS", record)

    def test_cross_meas_missing_crossing_is_tolerated_with_pass_or_error_status(self):
        for set_error_status in (False, True):
            with self.subTest(set_error_status=set_error_status):
                def edit(env, set_error_status=set_error_status):
                    ss = env["corners"][1]
                    ss["diagnostics"] = [_cross_meas_error("t_q_r"), _cross_meas_error("t_lock_r")]
                    for m in ss["measurements"]:
                        if m["name"] in ("t_q_r", "t_lock_r"):
                            m["value"] = None
                            m["status"] = "error"
                        elif m["name"] == "q_end":
                            m["value"] = 0.01
                        elif m["name"] == "qb_end":
                            m["value"] = 1.07
                    if set_error_status:
                        ss["status"] = "error"
                        env["status"] = "error"
                        env["passed"] = 1
                        env["errored"] = 1

                rc, record, stderr = self._run(edit)
                self.assertEqual((rc, stderr), (0, ""))
                self.assertNotIn("## Problems", record)
                self.assertIn("DOES NOT SET", record)

    def test_cross_meas_exception_still_records_warning_notices(self):
        def edit(env):
            env["corners"][1]["diagnostics"] = [_cross_meas_error("t_q_r"), _gmin_warning()]
            env["corners"][1]["status"] = "error"
            env["status"] = "error"

        rc, record, stderr = self._run(edit)
        self.assertEqual((rc, stderr), (0, ""))
        self.assertIn("## Simulator notices", record)
        self.assertIn("Warning: Dynamic gmin stepping failed", record)
        self.assertNotIn("## Problems", record)

    def test_unrelated_error_diagnostic_fails_even_alongside_cross_meas_card(self):
        cases = (
            ("different_crossing_name", _cross_meas_error("t_q_r_aux")),
            ("non_cross_measurement", {
                "severity": "error",
                "code": "measurement",
                "message": "measurement 'q_end' produced no value",
            }),
            ("model_load_error", _unrelated_error()),
            ("unlabelled_diagnostic", {"code": "mystery", "message": "no severity"}),
        )
        for label, bad_diag in cases:
            with self.subTest(case=label):
                def edit(env, bad_diag=bad_diag):
                    env["corners"][1]["diagnostics"] = [_cross_meas_error("t_q_r"), bad_diag]
                    env["corners"][1]["status"] = "error"
                    env["status"] = "error"

                rc, record, stderr = self._run(edit)
                self.assertEqual(rc, 1)
                self.assertIn("## Problems", record)
                self.assertIn(bad_diag["message"], record)
                self.assertIn("FAIL", stderr)

    def test_error_status_without_a_crossing_fault_still_fails(self):
        def edit(env):
            env["corners"][0]["status"] = "error"
            env["status"] = "error"
            env["passed"] = 1
            env["errored"] = 1

        for diagnostics in ([], [{**_cross_meas_error(), "severity": "warning"}]):
            with self.subTest(diagnostics=diagnostics):
                def add_diagnostics(env, diagnostics=diagnostics):
                    edit(env)
                    env["corners"][0]["diagnostics"] = diagnostics

                rc, record, stderr = self._run(add_diagnostics)
                self.assertEqual(rc, 1)
                self.assertIn("## Problems", record)
                self.assertIn("status=error", record)
                self.assertIn("FAIL", stderr)
                if diagnostics:
                    self.assertIn("## Simulator notices", record)

    def test_runner_accepts_only_the_expected_crossing_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = Path(SUMMARIZE).parent
            bench = root / "sim" / source.name
            bench.mkdir(parents=True)
            for name in ("run.sh", "summarize.py", "decks", "requests"):
                (bench / name).symlink_to(source / name)
            harness = bench.parent / "harness"
            harness.mkdir()
            for name in ("gridspec.py", "evidence.py"):
                (harness / name).symlink_to(Path(SIM) / "harness" / name)
            (bench.parent / "corners.json").symlink_to(Path(SIM) / "corners.json")
            design = root / "design"
            (design / "netlist").mkdir(parents=True)
            (design / "netlist" / "lock_detector.spice").touch()
            (design / "netlist.sh").symlink_to(shutil.which("true"))
            (harness / "preflight.sh").write_text("""\
sim_preflight() { :; }
sim_stage_inputs() {
    mkdir -p "$2/$3" "$2/decks"
    cp "$1/requests/esrl.base.request.json" "$2/$3/"
}
sim_submit() {
    if [[ -f "$ESRL_FIXTURE" ]]; then
        cp "$ESRL_FIXTURE" "$1/esrl.envelope.json"
    fi
    return "$ESRL_STUB_EXIT"
}
""")
            fixture = root / "envelope.json"
            passing = json.loads((Path(CORPUS) / "esrl.envelope.json").read_text())
            crossing = deepcopy(passing)
            corner = crossing["corners"][1]
            corner.update(status="error", diagnostics=[_cross_meas_error()])
            crossing.update(status="error", passed=1, errored=1)
            meas = next(m for m in corner["measurements"] if m["name"] == "t_q_r")
            meas.update(value=None, status="error")
            unrelated = {**crossing, "corners": [
                crossing["corners"][0], {**corner, "diagnostics": [_unrelated_error()]},
            ]}
            for name, env, submit_rc, expected_rc in (
                ("crossing", crossing, 4, 0),
                ("unexplained-code", passing, 4, 4),
                ("grading-failure", unrelated, 4, 1),
                ("submit-failure", None, 3, 3),
            ):
                with self.subTest(name=name):
                    fixture.unlink(missing_ok=True)
                    if env is not None:
                        fixture.write_text(json.dumps(env))
                    out = root / name
                    proc = subprocess.run(
                        ["bash", str(bench / "run.sh")], capture_output=True, text=True,
                        env={**os.environ, "ESRL_RESULTS_DIR": str(out),
                             "ESRL_FIXTURE": str(fixture), "ESRL_STUB_EXIT": str(submit_rc)},
                    )
                    self.assertEqual(proc.returncode, expected_rc, proc.stderr)
                    self.assertEqual("run.sh: PASS" in proc.stderr, expected_rc == 0)
                    if env is not None:
                        self.assertTrue((out / "record.md").is_file())

    def test_envelope_level_error_fails(self):
        def edit(env):
            env.clear()
            env["error"] = {"code": "batch_no_capacity", "message": "no capacity"}

        rc, record, stderr = self._run(edit)
        self.assertEqual(rc, 1)
        self.assertIn("## Problems", record)
        self.assertIn("batch_no_capacity", record)
        self.assertIn("FAIL", stderr)

    def test_missing_or_unreadable_envelope_fails(self):
        for label, kwargs in (("missing", {"drop": True}), ("corrupt", {"raw": "{not json"})):
            with self.subTest(case=label):
                rc, _, stderr = self._run(**kwargs)
                self.assertEqual(rc, 1)
                self.assertIn("FAIL", stderr)


if __name__ == "__main__":
    unittest.main()
