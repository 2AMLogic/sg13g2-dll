"""The lock-detector in-span step probe (issue #539): stimulus and pass rule. Nothing simulates."""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.join(HERE, "..", "..", "lock-detector-smoke")
sys.path.insert(0, BENCH)

_SPEC = importlib.util.spec_from_file_location(
    "lock_detector_hold_probe", os.path.join(BENCH, "hold_probe.py")
)
probe = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(probe)
rp = probe.rp


def corner(lock, tapn_delay=1e-9, end=1.2):
    t_ref = [rp.edge(k) for k in range(probe.EDGE_COUNT)]

    def series(name, times, edges):
        return {"name": name, "crossings": {"times": times, "edges": edges}}

    return {
        "supply_v": {"Vdd": 1.2},
        "measurements": [
            series("t_ref", t_ref, ["rise"] * len(t_ref)),
            series("t_tapn", [t + tapn_delay for t in t_ref], ["rise"] * len(t_ref)),
            series("t_lock", [t for t, _ in lock], [e for _, e in lock]),
            {"name": "lock_at_end", "value": end},
        ],
    }


class HoldProbe(unittest.TestCase):
    def test_every_case_stays_inside_the_span_limit_and_returns(self):
        for case, (bias, _) in probe.CASES.items():
            points = probe.pwl(case)
            self.assertAlmostEqual(rp.pwl_span(points, 0, probe.TSTOP), probe.STEP)
            self.assertEqual(points[-1][1], bias)

    def test_both_polarities_are_applied_in_both_phases(self):
        self.assertEqual(
            sorted(probe.CASES),
            sorted(f"{d}_{b}" for d in ("up", "dn") for b in ("0850", "0895", "1000")),
        )

    def test_on_time_lock_that_holds_passes(self):
        unit = probe.evaluate_unit("up_0850", corner([(70e-9, "rise")]))
        self.assertTrue(unit["pass"])
        self.assertAlmostEqual(unit["rise_deadline_s"], rp.edge(192))

    def test_high_before_qualification_fails_startup_but_not_hold(self):
        unit = probe.evaluate_unit(
            "up_0895", corner([(0.9e-9, "fall"), (70e-9, "rise")])
        )
        self.assertFalse(unit["pass"])
        self.assertFalse(unit["startup_pass"])
        self.assertTrue(unit["acquisition_pass"])
        self.assertTrue(unit["hold_pass"])

    def test_rise_before_the_first_true_window_fails_acquisition(self):
        unit = probe.evaluate_unit("up_0850", corner([(5e-9, "rise")]))
        self.assertFalse(unit["acquisition_pass"])
        self.assertFalse(unit["pass"])

    def test_lock_high_throughout_fails_startup(self):
        self.assertFalse(probe.evaluate_unit("up_0850", corner([]))["startup_pass"])

    def test_failures(self):
        for bad in (
            corner([]),
            corner([(30e-9, "fall"), (70e-9, "rise")]),
            corner([(200e-9, "rise")]),
            corner([(70e-9, "rise"), (260e-9, "fall"), (330e-9, "rise")]),
            corner([(70e-9, "rise")], tapn_delay=1.1e-9),
            corner([(70e-9, "rise")], end=0.0),
        ):
            self.assertFalse(probe.evaluate_unit("dn_1000", bad)["pass"])


ARCHIVE = os.path.join(BENCH, "results", "20261231T220452Z-rampfix")


class ArchivedEvidence(unittest.TestCase):
    """The grader on scratch copies of the archived run."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        shutil.copytree(os.path.join(ARCHIVE, "decks"), os.path.join(self.dir, "decks"))
        for case in probe.CASES:
            shutil.copy(os.path.join(ARCHIVE, f"{case}.envelope.json"), self.dir)

    def path(self, case):
        return os.path.join(self.dir, f"{case}.envelope.json")

    def edit(self, case, change):
        with open(self.path(case), encoding="utf-8") as fh:
            env = json.load(fh)
        change(env)
        with open(self.path(case), "w", encoding="utf-8") as fh:
            json.dump(env, fh)

    def run_evaluate(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return probe.main(["evaluate", self.dir])

    def assert_rejected(self):
        self.assertEqual(self.run_evaluate(), 2)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "hold-timings.json")))

    def test_only_the_two_early_high_traces_fail_and_both_hold(self):
        self.assertEqual(self.run_evaluate(), 1)
        with open(os.path.join(self.dir, "hold-timings.json"), encoding="utf-8") as fh:
            units = json.load(fh)["units"]
        self.assertEqual(len(units), 18)
        self.assertTrue(all(u["hold_pass"] and u["acquisition_pass"] for u in units))
        failed = [u for u in units if not u["pass"]]
        self.assertEqual([u["case"] for u in failed], ["up_0895", "dn_0895"])
        for u in failed:
            self.assertTrue(u["corner_id"].startswith("mos_ff"))
            self.assertFalse(u["startup_pass"])

    def test_repeated_process_is_rejected(self):
        self.edit("up_0850", lambda e: e["corners"].__setitem__(1, e["corners"][0]))
        self.assert_rejected()

    def test_misfiled_envelope_is_rejected(self):
        shutil.copy(self.path("up_0850"), self.path("up_1000"))
        self.assert_rejected()

    def test_truncated_lock_series_is_rejected(self):
        def cut(env):
            lock = next(m for m in env["corners"][0]["measurements"] if m["name"] == "t_lock")
            lock["crossings"]["truncated"] = True

        self.edit("up_0850", cut)
        self.assert_rejected()

    def test_errored_engine_run_is_rejected(self):
        self.edit("up_0850", lambda e: e.update(errored=1))
        self.assert_rejected()


if __name__ == "__main__":
    unittest.main()
