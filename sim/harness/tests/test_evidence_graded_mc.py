"""`evidence.py` reads a graded Monte Carlo envelope's samples, not only its rollups.

Issue #382 (PR #391) made `--control` read each control's `corners` array
against the sample count the envelope declares. A graded envelope reaching the
`kind(env, ic_source) == "mc"` branch of `main()` got only `check_mc_recorded`
(`environment.monte_carlo`) and `check_signal_present` (the sigma rollups), so
an array cut from 16 samples to 1 with `corner_count: 16` and `passed: 16`
left intact graded PASS: the same hole, on the graded path (issue #392). The
graded envelope now gets the control's reading -- unique nonempty sample IDs,
one row per measurement name, `n` distinct samples in every PVT group and the
groups together the rolled-up `corner_count` -- and a cut graded envelope is
the only one named: the control pair in the same run still passes. An array
emptied outright with the rollups edited to agree (`corner_count: 0`) leaves no
short group and a rollup of 0 == 0, so it is read against the declared `n` the
same way (issue #394).

These tests run the CLI on scratch copies of committed envelopes (append-only
evidence: the committed tree is never written): the harness-example set
`sim/harness-example/run.sh` grades (two PVT groups, 8 samples each) and the
delay-sizing set (one group, 32 samples). Nothing here simulates.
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

#: source -> the committed set its graded Monte Carlo envelope comes from:
#: results dir, the graded tags in grading order, the Monte Carlo tag among
#: them, the control pair, extra CLI args, `n` per PVT group, rolled-up count
SETS = {
    "harness-example": {
        "dir": os.path.join(SIM, "harness-example", "results", "20261018T022831Z"),
        "graded": ["pvt", "ic", "mc"], "mc": "mc", "control": ("ctl", "ctl_repeat"),
        "extra": ["--expect-ic", "vic=v0"], "n": 8, "corner_count": 16,
    },
    "delay-sizing": {
        "dir": os.path.join(SIM, "delay-sizing", "results", "20261114T073524Z-mc"),
        "graded": ["a_mc_ss_1GHz"], "mc": "a_mc_ss_1GHz",
        "control": ("a_ctl_ss_1GHz", "a_ctl_repeat_ss_1GHz"), "extra": [], "n": 32, "corner_count": 32,
    },
}
SOURCES = tuple(SETS)
#: how a short first PVT group is named in a coverage line: a one-group envelope
#: carries no name, a two-group one carries `corners_of` text
FIRST_GROUP = {"harness-example": "mos_tt_mismatch/27 C", "delay-sizing": None}


def _envelope(source, tag):
    with open(os.path.join(SETS[source]["dir"], tag + ".envelope.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _problems(record):
    """The bullet lines under the verdict; [] when the record says PASS."""
    verdict, _, tail = record.split("## Verdict: ", 1)[1].partition("\n")
    return re.findall(r"^- (.*)$", tail, re.M) if verdict.startswith("FAIL") else []


def _coverage(tag, n, got, group=None):
    where = f"{tag}.envelope.json" + (f" ({group})" if group else "")
    return f"{where}: expected {n} distinct Monte Carlo samples, got {got}"


def _truncate(k):
    """Keep the first `k` samples; the declared `n` and the rollups stay."""
    def edit(env):
        env["corners"] = env["corners"][:k]
    return edit


def _drop_other_groups(env):
    """Keep only the first sample's PVT group, whole; the rollups stay."""
    keep = env["corners"][0]["process"]
    env["corners"] = [c for c in env["corners"] if c.get("process") == keep]


def _empty_samples(env):
    """No sample at all, with the rollups edited to agree (`corner_count: 0`, `passed: 0`)."""
    env["corners"] = []
    env["corner_count"] = 0
    env["passed"] = 0


def _prepend_conflicting_duplicate(env):
    """An extra row repeating the first sample's ID, placed before it, with one value shifted."""
    dup = json.loads(json.dumps(env["corners"][0]))
    dup["measurements"][0]["value"] += 1e-12
    env["corners"].insert(0, dup)


def _drop_first_id(env):
    del env["corners"][0]["corner_id"]


def _duplicate_measurement(position):
    """Repeat the first sample's first measurement, 1e-12 away from the original."""
    def edit(env):
        measurements = env["corners"][0]["measurements"]
        duplicate = dict(measurements[0])
        duplicate["value"] += 1e-12
        measurements.insert(1 if position == "after" else 0, duplicate)
    return edit


def _drop_n(env):
    del env["environment"]["monte_carlo"]["n"]


def _both(*fns):
    def edit(env):
        for fn in fns:
            fn(env)
    return edit


class GradedMcCli(unittest.TestCase):
    def _grade(self, source, **edits):
        """Copy `source`'s envelopes to a scratch dir, apply `edits` {tag: function}
        and run the CLI there, as `run.sh` does. -> (exit, record text or None, stderr)"""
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
        ctl, rep = s["control"]
        p = subprocess.run(
            [sys.executable, "-I", EVIDENCE, "--out", "record.md", *s["extra"],
             "--control", ctl + ".envelope.json", "--control-repeat", rep + ".envelope.json",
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
        """The committed graded envelopes, control pair included, grade as before."""
        for source in SOURCES:
            with self.subTest(source=source):
                rc, record, stderr = self._grade(source)
                self.assertEqual(rc, 0, stderr)
                self.assertIn("## Verdict: PASS", record)
                self.assertEqual(_problems(record), [])

    def test_graded_envelope_cut_to_one_sample_fails(self):
        """Issue #392: 1 of n samples in the array, `corner_count`/`passed`/sigma
        rollups intact. Only the graded envelope is named; the control pair still
        passes in the same run."""
        for source in SOURCES:
            s, mc = SETS[source], SETS[source]["mc"]
            with self.subTest(source=source):
                self._assert_fails(source, [_coverage(mc, s["n"], 1)], **{mc: _truncate(1)})

    def test_graded_envelope_emptied_with_matching_rollups_fails(self):
        """Issue #394: no sample at all and the rollups edited to agree, so no
        PVT group is short and the rollup reads 0 == 0. The kind-independent
        zero-sample reading every graded envelope now gets names the emptied
        array first (issue #396); the declared `n` still reads it here. Only
        the graded envelope is named; the control pair still passes in the
        same run."""
        for source in SOURCES:
            s, mc = SETS[source], SETS[source]["mc"]
            with self.subTest(source=source):
                self._assert_fails(source, [f"{mc}.envelope.json: corners array holds no sample",
                                             _coverage(mc, s["n"], 0)], **{mc: _empty_samples})

    def test_whole_group_cut_from_a_graded_envelope_fails_against_the_rollup(self):
        """Each remaining group is complete, so only the rolled-up count sees the cut."""
        s, mc = SETS["harness-example"], SETS["harness-example"]["mc"]
        self._assert_fails("harness-example", [_coverage(mc, s["corner_count"], s["n"])], **{mc: _drop_other_groups})

    def test_graded_envelope_without_a_recorded_n_is_still_read_against_the_rollup(self):
        """`check_mc_recorded` names the missing fact; the cut array is still counted."""
        for source in SOURCES:
            s, mc = SETS[source], SETS[source]["mc"]
            with self.subTest(source=source):
                self._assert_fails(
                    source, [f"{mc}.envelope.json: envelope does not record monte_carlo n",
                             _coverage(mc, s["corner_count"], 1)],
                    **{mc: _both(_truncate(1), _drop_n)})

    def test_missing_corner_id_in_a_graded_envelope_is_a_fail_report_not_a_crash(self):
        for source in SOURCES:
            s, mc = SETS[source], SETS[source]["mc"]
            with self.subTest(source=source):
                self._assert_fails(
                    source, [f"{mc}.envelope.json: sample 0 has no corner_id",
                             _coverage(mc, s["n"], s["n"] - 1, FIRST_GROUP[source])],
                    **{mc: _drop_first_id})

    def test_conflicting_duplicate_row_in_a_graded_envelope_is_diagnosed(self):
        for source in SOURCES:
            mc = SETS[source]["mc"]
            first_id = _envelope(source, mc)["corners"][0]["corner_id"]
            with self.subTest(source=source):
                self._assert_fails(source, [f"{mc}.envelope.json: corner_id {first_id!r} appears 2 times"],
                                   **{mc: _prepend_conflicting_duplicate})

    def test_duplicate_measurement_name_in_a_graded_envelope_is_diagnosed(self):
        """One row per measurement name on a graded envelope too (the #382 ruling)."""
        for source in SOURCES:
            mc = SETS[source]["mc"]
            sample = _envelope(source, mc)["corners"][0]
            line = f"{mc}.envelope.json: {sample['corner_id']} duplicate measurement {sample['measurements'][0]['name']!r}"
            for position in ("before", "after"):
                with self.subTest(source=source, position=position):
                    self._assert_fails(source, [line], **{mc: _duplicate_measurement(position)})


if __name__ == "__main__":
    unittest.main()
