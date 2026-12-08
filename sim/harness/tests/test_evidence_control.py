"""`evidence.py --control` validates each control envelope before comparing them.

The CLI used to hand the control and its repeat straight to
`check_reproducible`, which keys samples by `corner_id` and measurements by
name. A pair truncated to the same few samples repeated "identically", a
conflicting duplicate row collapsed into the ID it repeated, a sample holding
two values for one measurement collapsed into the last, and a sample with no
ID raised before the report was written (issue #382). Each envelope now stands
on its own first -- the control also when no repeat is given: unique nonempty
sample IDs, one row per measurement name, and the sample count the envelope
itself declares. That count is `n` per PVT group, not per envelope: a control
crossed with two model sections runs n x 2 corners, so the literal "array
length equals monte_carlo.n" would fail the clean harness-example pair. An
array emptied outright with the rollups edited to agree (`corner_count: 0`) is
read against the declared n too: no group is short and the rollup reads 0 == 0
(issue #394).

These tests run the CLI on scratch copies of two committed control pairs
(append-only evidence: the committed tree is never written): the delay-sizing
pair the issue reproduced on (one PVT group, 32 samples) and the
harness-example pair `sim/harness-example/run.sh` grades (two PVT groups, 8
samples each). Nothing here simulates.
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

#: source -> (results dir, control tag, repeat tag, graded tags, extra CLI args, n per PVT group)
PAIRS = {
    "delay-sizing": (os.path.join(SIM, "delay-sizing", "results", "20261114T073524Z-mc"),
                     "a_ctl_ss_1GHz", "a_ctl_repeat_ss_1GHz", ["a_mc_ss_1GHz"], [], 32),
    "harness-example": (os.path.join(SIM, "harness-example", "results", "20261018T022831Z"),
                        "ctl", "ctl_repeat", ["pvt", "ic", "mc"], ["--expect-ic", "vic=v0"], 8),
}
SOURCES = tuple(PAIRS)
#: how a short first PVT group is named in a coverage line: a one-group envelope
#: carries no name, a two-group one carries `corners_of` text
FIRST_GROUP = {"delay-sizing": None, "harness-example": "mos_tt/27 C"}


def _envelope(source, tag):
    with open(os.path.join(PAIRS[source][0], tag + ".envelope.json"), encoding="utf-8") as fh:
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


def _duplicate_measurement(position, delta):
    """Repeat the first sample's first measurement, `delta` away from the original."""
    def edit(env):
        measurements = env["corners"][0]["measurements"]
        duplicate = dict(measurements[0])
        duplicate["value"] += delta
        measurements.insert(1 if position == "after" else 0, duplicate)
    return edit


def _drop_n(env):
    del env["environment"]["monte_carlo"]["n"]


def _declare_n(n):
    def edit(env):
        env["environment"]["monte_carlo"]["n"] = n
    return edit


def _declare_corner_count(k):
    def edit(env):
        env["corner_count"] = k
    return edit


def _both(*fns):
    def edit(env):
        for fn in fns:
            fn(env)
    return edit


class ControlPairCli(unittest.TestCase):
    def _grade(self, source, repeat=True, **edits):
        """Copy `source`'s envelopes to a scratch dir, apply `edits` {tag: function}
        and run the CLI there, as `run.sh` does, with or without the repeat.
        -> (exit, record text or None, stderr)"""
        src, ctl, rep, graded, extra, _ = PAIRS[source]
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        for tag in (ctl, rep, *graded):
            path = os.path.join(tmp, tag + ".envelope.json")
            shutil.copy(os.path.join(src, tag + ".envelope.json"), path)
            if tag in edits:
                with open(path, encoding="utf-8") as fh:
                    env = json.load(fh)
                edits[tag](env)
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(env, fh)
        repeat_args = ["--control-repeat", rep + ".envelope.json"] if repeat else []
        p = subprocess.run(
            [sys.executable, "-I", EVIDENCE, "--out", "record.md", *extra,
             "--control", ctl + ".envelope.json", *repeat_args,
             *(t + ".envelope.json" for t in graded)],
            cwd=tmp, capture_output=True, text=True,
        )
        self.assertNotIn("Traceback", p.stderr)
        out = os.path.join(tmp, "record.md")
        record = None
        if os.path.exists(out):
            with open(out, encoding="utf-8") as fh:
                record = fh.read()
        return p.returncode, record, p.stderr

    def _assert_fails(self, source, problems, repeat=True, **edits):
        rc, record, stderr = self._grade(source, repeat=repeat, **edits)
        self.assertIsNotNone(record, f"no report written; stderr: {stderr}")
        self.assertEqual(rc, 1, stderr)
        self.assertEqual(_problems(record), problems)
        for problem in problems:
            self.assertIn(f"evidence: {problem}", stderr)
        return record

    def test_clean_pairs_still_pass(self):
        for source in SOURCES:
            with self.subTest(source=source):
                rc, record, stderr = self._grade(source)
                self.assertEqual(rc, 0, stderr)
                self.assertEqual(_problems(record), [])
                self.assertIn("## Verdict: PASS", record)

    def test_lone_control_is_validated_too(self):
        """Without a repeat there is no comparison to hide behind: the control's own
        sample set is still read."""
        for source in SOURCES:
            _, ctl, _, _, _, n = PAIRS[source]
            with self.subTest(source=source):
                rc, record, stderr = self._grade(source, repeat=False)
                self.assertEqual(rc, 0, stderr)
                self.assertIn("## Verdict: PASS", record)
                self._assert_fails(source, [_coverage(ctl, n, 1)], repeat=False, **{ctl: _truncate(1)})
                self._assert_fails(source, [f"{ctl}.envelope.json: sample 0 has no corner_id",
                                            _coverage(ctl, n, n - 1, FIRST_GROUP[source])],
                                   repeat=False, **{ctl: _drop_first_id})

    def test_truncated_pair_fails_on_sample_coverage(self):
        """Issue #382 row 2: equally cut copies used to repeat "identically"."""
        for source in SOURCES:
            _, ctl, rep, _, _, n = PAIRS[source]
            with self.subTest(source=source):
                self._assert_fails(source, [_coverage(ctl, n, 1), _coverage(rep, n, 1)],
                                   **{ctl: _truncate(1), rep: _truncate(1)})

    def test_truncated_repeat_alone_fails_coverage_and_identity(self):
        for source in SOURCES:
            _, ctl, rep, _, _, n = PAIRS[source]
            with self.subTest(source=source):
                self._assert_fails(
                    source, [_coverage(rep, n, 1), f"{ctl}.envelope.json: repeat run has different corners"],
                    **{rep: _truncate(1)})

    def test_whole_group_cut_from_both_controls_fails_against_the_rollup(self):
        """Each remaining group is complete, so only the rolled-up count sees the cut."""
        _, ctl, rep, _, _, _ = PAIRS["harness-example"]
        self._assert_fails("harness-example", [_coverage(ctl, 16, 8), _coverage(rep, 16, 8)],
                           **{ctl: _drop_other_groups, rep: _drop_other_groups})

    def test_emptied_control_pair_fails_on_sample_coverage(self):
        """Issue #394: no PVT group to be short and a rollup of 0 == 0, so two
        emptied copies used to repeat "identically" and pass."""
        for source in SOURCES:
            _, ctl, rep, _, _, n = PAIRS[source]
            with self.subTest(source=source):
                self._assert_fails(source, [_coverage(ctl, n, 0), _coverage(rep, n, 0)],
                                   **{ctl: _empty_samples, rep: _empty_samples})

    def test_emptied_lone_control_is_diagnosed(self):
        """Without a repeat there is no comparison to hide behind either."""
        for source in SOURCES:
            _, ctl, _, _, _, n = PAIRS[source]
            with self.subTest(source=source):
                self._assert_fails(source, [_coverage(ctl, n, 0)], repeat=False, **{ctl: _empty_samples})

    def test_partly_cut_group_is_named(self):
        """Of two PVT groups the repeat's second is cut to 2 of its 8 samples: the
        complete first group is not reported, the cut one is."""
        _, ctl, rep, _, _, _ = PAIRS["harness-example"]
        self._assert_fails("harness-example", [_coverage(rep, 8, 2, "mos_ss/27 C"),
                                               f"{ctl}.envelope.json: repeat run has different corners"],
                           **{rep: _truncate(10)})

    def test_conflicting_duplicate_row_is_diagnosed_in_either_control(self):
        """Issue #382 row 3: the repeated ID collapsed to the row placed after it."""
        for source in SOURCES:
            _, ctl, rep, _, _, _ = PAIRS[source]
            first_id = _envelope(source, ctl)["corners"][0]["corner_id"]
            for tag in (ctl, rep):
                with self.subTest(source=source, tag=tag):
                    self._assert_fails(source, [f"{tag}.envelope.json: corner_id {first_id!r} appears 2 times"],
                                       **{tag: _prepend_conflicting_duplicate})

    def test_missing_corner_id_is_a_fail_report_not_a_crash(self):
        """Issue #382 row 4: `KeyError: 'corner_id'` aborted before the report."""
        for source in SOURCES:
            _, ctl, rep, _, _, n = PAIRS[source]
            group = FIRST_GROUP[source]
            for tag in (ctl, rep):
                with self.subTest(source=source, tag=tag):
                    self._assert_fails(source, [f"{tag}.envelope.json: sample 0 has no corner_id",
                                                _coverage(tag, n, n - 1, group)], **{tag: _drop_first_id})

    def test_duplicate_measurement_name_is_diagnosed_in_either_order(self):
        """One row per measurement name, conflicting or not (ruling on #382)."""
        for source in SOURCES:
            _, ctl, rep, _, _, _ = PAIRS[source]
            sample = _envelope(source, ctl)["corners"][0]
            line = f"{sample['corner_id']} duplicate measurement {sample['measurements'][0]['name']!r}"
            for tag in (ctl, rep):
                for position in ("before", "after"):
                    for delta in (1e-12, 0):
                        with self.subTest(source=source, tag=tag, position=position, delta=delta):
                            self._assert_fails(source, [f"{tag}.envelope.json: {line}"],
                                               **{tag: _duplicate_measurement(position, delta)})

    def test_each_control_is_checked_against_its_own_declared_n(self):
        """The control declares n=1, holds it and rolls it up, so it passes; the
        repeat still declares the 32 samples of the same request and is cut short."""
        _, ctl, rep, _, _, n = PAIRS["delay-sizing"]
        one_sample = _both(_truncate(1), _declare_n(1), _declare_corner_count(1))
        self._assert_fails("delay-sizing", [_coverage(rep, n, 1)], **{ctl: one_sample, rep: _truncate(1)})

    def test_cut_array_is_checked_against_the_rollup(self):
        """A control declaring n=1 and holding it is complete as a group; the
        `corner_count` it rolled up still names the 32 corners the run reported."""
        _, ctl, _, _, _, _ = PAIRS["delay-sizing"]
        self._assert_fails("delay-sizing", [_coverage(ctl, 32, 1), f"{ctl}.envelope.json: repeat run has different corners"],
                           **{ctl: _both(_truncate(1), _declare_n(1))})

    def test_repeat_without_a_recorded_n_is_not_skipped(self):
        _, _, rep, _, _, _ = PAIRS["delay-sizing"]
        self._assert_fails("delay-sizing", [f"{rep}.envelope.json: envelope does not record monte_carlo n"],
                           **{rep: _drop_n})


if __name__ == "__main__":
    unittest.main()
