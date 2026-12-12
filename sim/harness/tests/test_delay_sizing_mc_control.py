"""delay-sizing Monte Carlo controls grade through the shared evidence checks.

`sim/delay-sizing/summarize.py mc` reports whether each candidate's negative
control (mismatch off, same seed/n) spread across its samples and whether its
repeat run was identical. It used to compare delay values by position with the
corner IDs and the measurement names dropped, so a reordered measurement array
failed the grader while a renamed corner passed it, a changed `iavg` passed it,
and two equally truncated controls repeated "identically" (issue #240). The
repeat verdict is now the shared `evidence.check_reproducible` (every named
measurement by corner ID, `iavg` included: operator ruling on #240, option a),
each control must hold the `n` distinct samples its request asked for, and the
zero-spread criterion compares the named tap delays.

These tests run the summarizer's MC entry point on scratch copies of the
committed envelopes (append-only evidence: the committed tree is never
written). Every mutation edits candidate A's envelopes only, so candidate B
must still pass in the same record. Nothing here simulates.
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
SUMMARIZE = os.path.join(SIM, "delay-sizing", "summarize.py")
RESULTS = os.path.join(SIM, "delay-sizing", "results")
sys.path.insert(0, os.path.join(SIM, "harness"))

import evidence  # noqa: E402

RUNS = ("20261107T224325Z-mc", "20261114T073524Z-mc")
TAGS = [f"{v}_{k}_ss_1GHz" for v in "ab" for k in ("mc", "ctl", "ctl_repeat")]
A_CTL, A_REP = "a_ctl_ss_1GHz", "a_ctl_repeat_ss_1GHz"
MC0 = "mos_ss/VC=1.000_Vdd=1.080V/125C/mc0"
PASS = {"A": ("True", "True"), "B": ("True", "True")}


def _verdicts(record):
    """{candidate: (zero spread, repeat identical)} as the record states them."""
    parts = re.split(r"^## candidate (\w+):", record, flags=re.M)
    out = {}
    for cand, body in zip(parts[1::2], parts[2::2]):
        m = re.search(r"sigma exactly 0 across samples: \*\*(\w+)\*\*; repeat run identical: \*\*(\w+)\*\*", body)
        out[cand] = (m[1], m[2])
    return out


def _errors(record):
    """The Run status bullet lines; [] when the record says none."""
    return re.findall(r"^- (.*)$", record.split("## Run status")[1], re.M)


def _reverse_measurements(env):
    """Reorder the first sample's measurement array; every name and value is kept."""
    env["corners"][0]["measurements"].reverse()


def _rename_first_corner(env):
    env["corners"][0]["corner_id"] = "mos_ss/VC=1.000_Vdd=1.080V/125C/mc-renamed"


def _shift_iavg(env):
    for m in env["corners"][0]["measurements"]:
        if m["name"] == "iavg":
            m["value"] += 1e-6


def _shift_tap(env):
    for m in env["corners"][0]["measurements"]:
        if m["name"] == "dr3":
            m["value"] += 1e-12


def _truncate(k):
    """Keep the first `k` samples; the declared sample count stays at 32."""
    def edit(env):
        env["corners"] = env["corners"][:k]
    return edit


def _prepend_conflicting_duplicate(env):
    """A 33rd row repeating the first sample's ID with `dr3` 1 ps later."""
    dup = json.loads(json.dumps(env["corners"][0]))
    for m in dup["measurements"]:
        if m["name"] == "dr3":
            m["value"] += 1e-12
    env["corners"].insert(0, dup)


def _drop_first_id(env):
    del env["corners"][0]["corner_id"]


def _duplicate_measurement(name, position, delta):
    def edit(env):
        measurements = env["corners"][-1]["measurements"]
        index = next(i for i, m in enumerate(measurements) if m["name"] == name)
        duplicate = measurements[index].copy()
        duplicate["value"] += delta
        measurements.insert(index if position == "before" else index + 1, duplicate)
    return edit


def _declare_n(n):
    def edit(env):
        env["environment"]["monte_carlo"]["n"] = n
    return edit


def _both(*fns):
    def edit(env):
        for f in fns:
            f(env)
    return edit


def _to_error(env):
    env.clear()
    env["error"] = {"code": "synthetic", "message": "engine failed"}


class DelaySizingMcControl(unittest.TestCase):
    def _grade(self, run="20261114T073524Z-mc", drop=(), **edits):
        """Copy `run`'s envelopes to a scratch dir, drop the tags in `drop`,
        apply `edits` {tag: function} and run the MC entry point. -> (exit, record)"""
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        for tag in TAGS:
            path = os.path.join(tmp, tag + ".envelope.json")
            shutil.copy(os.path.join(RESULTS, run, tag + ".envelope.json"), path)
            if tag in edits:
                env = evidence.load(path)
                edits[tag](env)
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(env, fh)
        for tag in drop:
            os.remove(os.path.join(tmp, tag + ".envelope.json"))
        p = subprocess.run([sys.executable, "-I", SUMMARIZE, "mc", tmp], capture_output=True, text=True)
        with open(os.path.join(tmp, "record.md"), encoding="utf-8") as fh:
            return p.returncode, fh.read()

    def test_original_pairs_still_pass(self):
        for run in RUNS:
            with self.subTest(run=run):
                rc, record = self._grade(run)
                self.assertEqual(rc, 0)
                self.assertEqual(_verdicts(record), PASS)
                self.assertEqual(_errors(record), [])

    def test_reordered_repeat_measurement_array_is_identical(self):
        rc, record = self._grade(**{A_REP: _reverse_measurements})
        self.assertEqual(rc, 0)
        self.assertEqual(_verdicts(record), PASS)
        self.assertEqual(_errors(record), [])

    def test_renamed_repeat_corner_is_not_identical(self):
        rc, record = self._grade(**{A_REP: _rename_first_corner})
        self.assertEqual(rc, 1)
        self.assertEqual(_verdicts(record), dict(A=("True", "False"), B=("True", "True")))
        self.assertEqual(_errors(record), ["a control: repeat run has different corners"])

    def test_iavg_only_change_fails_the_repeat_verdict(self):
        rc, record = self._grade(**{A_REP: _shift_iavg})
        self.assertEqual(rc, 1)
        self.assertEqual(_verdicts(record), dict(A=("True", "False"), B=("True", "True")))
        self.assertEqual(_errors(record), [f"a control: {MC0} measurement values differ between repeat runs"])

    def test_duplicate_measurement_is_diagnosed_in_either_order(self):
        last_id = MC0.removesuffix("mc0") + "mc31"
        for tag, label in ((A_CTL, "a control"), (A_REP, "a control repeat")):
            for name, delta in (("dr3", 1e-12), ("df3", 1e-12), ("iavg", 1e-6), ("dr3", 0)):
                for position in ("before", "after"):
                    with self.subTest(tag=tag, name=name, delta=delta, position=position):
                        rc, record = self._grade(**{tag: _duplicate_measurement(name, position, delta)})
                        self.assertEqual(rc, 1)
                        spread = "False" if tag == A_CTL and name != "iavg" else "True"
                        self.assertEqual(_verdicts(record), dict(A=(spread, "False"), B=PASS["B"]))
                        self.assertEqual(_errors(record), [f"{label}: {last_id} duplicate measurement {name!r}"])

    def test_reordered_control_measurement_arrays_keep_zero_spread(self):
        rc, record = self._grade(**{A_CTL: _reverse_measurements, A_REP: _reverse_measurements})
        self.assertEqual(rc, 0)
        self.assertEqual(_verdicts(record), PASS)
        self.assertEqual(_errors(record), [])

    def test_one_changed_tap_delay_in_both_controls_fails_zero_spread(self):
        rc, record = self._grade(**{A_CTL: _shift_tap, A_REP: _shift_tap})
        self.assertEqual(rc, 1)
        self.assertEqual(_verdicts(record), dict(A=("False", "True"), B=("True", "True")))
        self.assertEqual(_errors(record), ["a control: tap delays differ across samples"])

    def test_truncated_controls_fail_on_sample_coverage(self):
        for k in (1, 0):
            with self.subTest(samples=k):
                rc, record = self._grade(**{A_CTL: _truncate(k), A_REP: _truncate(k)})
                self.assertEqual(rc, 1)
                self.assertEqual(_verdicts(record)["B"], ("True", "True"))
                self.assertEqual(_errors(record), [
                    f"a control: expected 32 distinct Monte Carlo samples, got {k}",
                    f"a control repeat: expected 32 distinct Monte Carlo samples, got {k}"])

    def test_truncated_repeat_alone_fails_coverage_and_identity(self):
        rc, record = self._grade(**{A_REP: _truncate(1)})
        self.assertEqual(rc, 1)
        self.assertEqual(_verdicts(record)["A"], ("True", "False"))
        self.assertEqual(_errors(record), [
            "a control repeat: expected 32 distinct Monte Carlo samples, got 1",
            "a control: repeat run has different corners"])

    def test_extra_conflicting_repeat_row_is_diagnosed(self):
        rc, record = self._grade(**{A_REP: _prepend_conflicting_duplicate})
        self.assertEqual(rc, 1)
        self.assertEqual(_verdicts(record), dict(A=("True", "False"), B=("True", "True")))
        self.assertEqual(_errors(record), [f"a control repeat: corner_id '{MC0}' appears 2 times"])

    def test_duplicate_id_in_the_control_is_diagnosed(self):
        rc, record = self._grade(**{A_CTL: _prepend_conflicting_duplicate})
        self.assertEqual(rc, 1)
        self.assertEqual(_verdicts(record)["A"][1], "False")
        self.assertIn(f"a control: corner_id '{MC0}' appears 2 times", _errors(record))

    def test_missing_corner_id_is_diagnosed_not_a_crash(self):
        for tag, label in ((A_REP, "a control repeat"), (A_CTL, "a control")):
            with self.subTest(tag=tag):
                rc, record = self._grade(**{tag: _drop_first_id})
                self.assertEqual(rc, 1)
                self.assertEqual(_verdicts(record)["A"][1], "False")
                self.assertEqual(_verdicts(record)["B"], ("True", "True"))
                self.assertIn(f"{label}: sample 0 has no corner_id", _errors(record))
                self.assertIn(f"{label}: expected 32 distinct Monte Carlo samples, got 31", _errors(record))

    def test_repeat_declares_its_own_sample_count(self):
        """Control declares n=1 and holds 1; the repeat still declares 32."""
        rc, record = self._grade(**{A_CTL: _both(_truncate(1), _declare_n(1)), A_REP: _truncate(1)})
        self.assertEqual(rc, 1)
        self.assertEqual(_errors(record), ["a control repeat: expected 32 distinct Monte Carlo samples, got 1"])

    def test_missing_or_errored_repeat_is_not_identical(self):
        for why in ("missing", "error"):
            with self.subTest(why=why):
                rc, record = self._grade(drop=[A_REP]) if why == "missing" else self._grade(**{A_REP: _to_error})
                self.assertEqual(rc, 1)
                self.assertEqual(_verdicts(record), dict(A=("True", "False"), B=("True", "True")))
                self.assertEqual(_errors(record), ["a control repeat: missing/error"])

    def test_control_notices_are_recorded_when_paired_inputs_are_unusable(self):
        def warn(env):
            env["corners"][0]["diagnostics"].append(
                {"severity": "warning", "code": "nonconvergence", "message": "gmin stepping failed"}
            )

        cases = (
            ("faulted candidate", {"a_mc_ss_1GHz": _to_error}, ("a control ", "a control repeat ")),
            ("empty candidate", {"a_mc_ss_1GHz": _truncate(0)}, ("a control ", "a control repeat ")),
            ("faulted control", {A_CTL: _to_error}, ("a control repeat ",)),
        )
        for case, edits, labels in cases:
            with self.subTest(case=case):
                rc, record = self._grade(**({A_CTL: warn, A_REP: warn} | edits))
                self.assertEqual(rc, 1)
                self.assertIn("## Simulator notices", record)
                for label in labels:
                    self.assertRegex(record, rf"(?m)^- {label}mos_ss[^\n]+gmin stepping failed")

    def test_warning_diagnostics_are_notices_and_error_diagnostics_fail(self):
        warn = {"severity": "warning", "code": "nonconvergence", "message": "Warning: Dynamic gmin stepping failed"}
        err = {"severity": "error", "code": "model_load", "message": "model load failed"}
        add_warn = lambda e: e["corners"][0]["diagnostics"].append(warn)
        add_err = lambda e: e["corners"][0]["diagnostics"].append(err)
        for tag in ("a_mc_ss_1GHz", A_CTL, A_REP):
            with self.subTest(kind="warning", tag=tag):
                rc, record = self._grade(**{tag: add_warn})
                self.assertEqual(rc, 0)
                self.assertEqual(_verdicts(record), PASS)
                self.assertEqual(_errors(record), [])
                self.assertIn("## Simulator notices", record)
                self.assertIn("Warning: Dynamic gmin stepping failed", record)
                self.assertEqual(record.split("## Run status")[1].strip(), "no errors")
            with self.subTest(kind="error", tag=tag):
                rc, record = self._grade(**{tag: add_err})
                self.assertEqual(rc, 1)
                self.assertTrue(any("model load failed" in line for line in _errors(record)), _errors(record))


if __name__ == "__main__":
    unittest.main()
