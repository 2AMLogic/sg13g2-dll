"""Fixture tests for sim/edgedet-srlatch-ss/summarize.py (stdlib unittest).

    python3 -I -m unittest discover -s sim/harness/tests

Exercises the shared option-(b) diagnostic screen and the bench-local
exemption for `CROSS_MEAS` `measurement` crossing cards on scratch copies of
the committed `20261121T010654Z` corpus (append-only evidence: the committed
tree is never written). Nothing here simulates.
"""
import json
import os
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

    def test_error_status_without_cross_meas_card_still_fails(self):
        def edit(env):
            env["corners"][0]["status"] = "error"
            env["status"] = "error"
            env["passed"] = 1
            env["errored"] = 1

        rc, record, stderr = self._run(edit)
        self.assertEqual(rc, 1)
        self.assertIn("## Problems", record)
        self.assertIn("status=error", record)
        self.assertIn("FAIL", stderr)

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
