"""`evidence.py` reads a graded corner or start-state envelope's samples at all.

Issues #382/#392/#394 (PRs #391, #393, #395) made the sample count a reading
of the `corners` array, but only where a declared `monte_carlo.n` gives the
array a number to be read against: the Monte Carlo call paths. A graded
envelope of any other kind got `basic_problems` alone, which reads `status` and
each corner's diagnostics -- so a `corners`-kind or `ic`-kind envelope with its
array emptied and `corner_count`/`passed` zeroed kept `status` "pass", had no
corner left to carry a diagnostic, rendered an empty table and graded PASS
(issue #396, the non-Monte-Carlo half of #394). Every non-error graded envelope
now gets the kind-independent reading `check_samples_present` before the
kind-specific ones. It cannot go by `kind()`: an `ic` envelope is recognised by
`ic_source` in some corner's `supply_v`, so emptied it reads "corners" and
`check_ic_applied` -- per-row and `min_states` legs alike -- never runs.

These tests run the CLI on scratch copies of committed envelopes (append-only
evidence: the committed tree is never written): the harness-example set
`sim/harness-example/run.sh` grades (`--expect-ic`, no `--expect`) and the
pdk-smoke set `sim/pdk-smoke/run.sh` grades (`--expect inv_lv=3`). Nothing here
simulates.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(os.path.dirname(HERE))
EVIDENCE = os.path.join(SIM, "harness", "evidence.py")

#: source -> the committed set its graded corner / start-state envelopes come
#: from: results dir, the graded tags in grading order, the control pair (none
#: for pdk-smoke), extra CLI args
SETS = {
    "harness-example": {
        "dir": os.path.join(SIM, "harness-example", "results", "20261018T022831Z"),
        "graded": ["pvt", "ic", "mc"], "control": ("ctl", "ctl_repeat"),
        "extra": ["--expect-ic", "vic=v0"],
    },
    "pdk-smoke": {
        "dir": os.path.join(SIM, "pdk-smoke", "results", "20261113T232046Z"),
        "graded": ["inv_lv"], "control": (), "extra": ["--expect", "inv_lv=3"],
    },
}
SOURCES = tuple(SETS)


def _problems(record):
    """The bullet lines under the verdict; [] when the record says PASS."""
    verdict, _, tail = record.split("## Verdict: ", 1)[1].partition("\n")
    return re.findall(r"^- (.*)$", tail, re.M) if verdict.startswith("FAIL") else []


def _no_samples(tag):
    return f"{tag}.envelope.json: corners array holds no sample"


def _empty_samples(env):
    """No sample at all, with the rollups edited to agree (`corner_count: 0`, `passed: 0`); `status` stays "pass"."""
    env["corners"] = []
    env["corner_count"] = 0
    env["passed"] = 0


def _empty_array_only(env):
    """No sample at all; the rollups still claim the corners that ran, `status` "pass"."""
    env["corners"] = []


def _drop_corners_key(env):
    del env["corners"]


def _error_envelope(env):
    """What klt writes when it failed before reporting: `main()`'s error branch."""
    env.clear()
    env["error"] = {"code": "batch_no_capacity", "message": "no capacity"}


class GradedPvtCli(unittest.TestCase):
    def _grade(self, source, **edits):
        """Copy `source`'s envelopes to a scratch dir, apply `edits` {tag: function}
        and run the CLI there, as the set's `run.sh` does. -> (exit, record text or None, stderr)"""
        s = SETS[source]
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        for tag in (*s["graded"], *s["control"]):
            path = os.path.join(tmp, tag + ".envelope.json")
            shutil.copy(os.path.join(s["dir"], tag + ".envelope.json"), path)
            if tag in edits:
                with open(path, encoding="utf-8") as fh:
                    env = json.load(fh)
                edits[tag](env)
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(env, fh)
        control = []
        if s["control"]:
            ctl, rep = s["control"]
            control = ["--control", ctl + ".envelope.json", "--control-repeat", rep + ".envelope.json"]
        p = subprocess.run(
            [sys.executable, "-I", EVIDENCE, "--out", "record.md", *s["extra"], *control,
             *(t + ".envelope.json" for t in s["graded"])],
            cwd=tmp, capture_output=True, text=True,
        )
        self.assertNotIn("Traceback", p.stderr)
        out = os.path.join(tmp, "record.md")
        record = None
        if os.path.exists(out):
            with open(out, encoding="utf-8") as fh:
                record = fh.read()
        return p.returncode, record, p.stderr

    def _assert_fails(self, source, problems, **edits):
        rc, record, stderr = self._grade(source, **edits)
        self.assertIsNotNone(record, f"no report written; stderr: {stderr}")
        self.assertEqual(rc, 1, stderr)
        self.assertIn("## Verdict: FAIL", record)
        self.assertEqual(_problems(record), problems)
        for problem in problems:
            self.assertIn(f"evidence: {problem}", stderr)
        return record

    def test_clean_graded_sets_still_pass(self):
        """The committed corner, start-state and Monte Carlo envelopes, control pair included, grade as before."""
        for source in SOURCES:
            with self.subTest(source=source):
                rc, record, stderr = self._grade(source)
                self.assertEqual(rc, 0, stderr)
                self.assertIn("## Verdict: PASS", record)
                self.assertEqual(_problems(record), [])

    def test_emptied_pvt_envelope_fails(self):
        """Issue #396: a corner sweep with no sample, its rollups edited to agree and
        `status` "pass", used to render an empty table under PASS. Only it is named;
        the other envelopes still pass in the same run."""
        self._assert_fails("harness-example", [_no_samples("pvt")], pvt=_empty_samples)

    def test_emptied_ic_envelope_fails(self):
        """Issue #396: emptied, the start-state sweep reads "corners" -- `kind` finds
        `ic_source` in no corner -- so `check_ic_applied` never runs: the
        kind-independent reading is what names it, once."""
        record = self._assert_fails("harness-example", [_no_samples("ic")], ic=_empty_samples)
        self.assertIn("## ic.envelope.json (corners)\n", record)

    def test_emptied_pvt_and_ic_envelopes_are_each_named(self):
        self._assert_fails("harness-example", [_no_samples("pvt"), _no_samples("ic")],
                           pvt=_empty_samples, ic=_empty_samples)

    def test_emptied_array_is_read_however_the_rollups_read(self):
        """The rollups still claiming 3/3 and `status` "pass" leaves `basic_problems`
        silent: the array is what is read, not a count the envelope records."""
        self._assert_fails("harness-example", [_no_samples("pvt")], pvt=_empty_array_only)

    def test_envelope_without_a_corners_array_fails(self):
        self._assert_fails("harness-example", [_no_samples("ic")], ic=_drop_corners_key)

    def test_emptied_envelope_with_a_declared_expect_count_is_named_by_both_readings(self):
        """pdk-smoke declares `--expect inv_lv=3`: the declared count names the
        rollups, the kind-independent reading names the array."""
        self._assert_fails("pdk-smoke",
                           ["inv_lv.envelope.json: expected 3/3 pass, got passed=0/0", _no_samples("inv_lv")],
                           inv_lv=_empty_samples)

    def test_error_envelope_is_reported_once_by_its_error(self):
        """`basic_problems` names the error; the zero-sample reading is for an
        envelope that is not an error, and never repeats it."""
        self._assert_fails("harness-example", ["pvt.envelope.json: batch_no_capacity: no capacity"],
                           pvt=_error_envelope)


if __name__ == "__main__":
    unittest.main()
