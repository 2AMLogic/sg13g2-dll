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
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.join(HERE, "..", "..", "lock-detector-smoke")
sys.path.insert(0, BENCH)

_SPEC = importlib.util.spec_from_file_location(
    "lock_detector_hold_probe", os.path.join(BENCH, "hold_probe.py")
)
probe = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(probe)
rp = probe.rp

HALF = {"frac_of": "Vdd", "fraction": 0.5}
REDUCED_SET = [("mos_tt", 1.2, 27), ("mos_ss", 1.08, 125), ("mos_ff", 1.32, -40)]


def no_ramp():
    """Fail on any use of the ramp probe's request, its stimulus or its window scan."""
    stack = contextlib.ExitStack()
    for name in ("request", "pwl", "violation_edges"):
        stack.enter_context(
            mock.patch.object(rp, name, side_effect=AssertionError(f"ramp_probe.{name} was used"))
        )
    return stack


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


class Request(unittest.TestCase):
    """The step probe's own request (issue #552): nothing in it comes from a ramp case."""

    def test_six_series_then_the_fall_gate_and_the_end_level(self):
        series = [
            {"name": name, "crossings": {"signal": signal, "level": HALF, "edge": edge, "max": 4000}}
            for name, signal, edge in (
                ("t_ref", "v(ref)", "rise"),
                ("t_tapn", "v(tapn)", "rise"),
                ("t_still", "v(xdut.still)", "either"),
                ("t_good", "v(xdut.good)", "either"),
                ("t_to", "v(xdut.to)", "rise"),
                ("t_lock", "v(lock)", "either"),
            )
        ]
        for case in probe.CASES:
            with self.subTest(case=case):
                self.assertEqual(
                    probe.request(case, "/osdi")["measurements"],
                    series
                    + [
                        {
                            "name": "t_lock_fall_any",
                            "crossings": {
                                "signal": "v(lock)",
                                "level": HALF,
                                "edge": "fall",
                                "max": 10,
                            },
                            "limits": {"max": 0},
                        },
                        {
                            "name": "lock_at_end",
                            "unit": "V",
                            "spice": ".meas tran lock_at_end find v(lock) at=399.9n",
                        },
                    ],
                )

    def test_each_case_runs_its_own_deck_for_400_ns_at_the_reduced_set(self):
        for case in probe.CASES:
            with self.subTest(case=case):
                req = probe.request(case, "/osdi")
                self.assertEqual(req["netlist"], f"../decks/{case}.spice")
                self.assertEqual(req["analysis"], {"kind": "tran", "args": "20p 400n"})
                self.assertIn(f"case {case} (issue #539)", req["_comment"][0])
                self.assertEqual(len(req["_comment"]), 3)
                self.assertEqual(
                    [
                        (u["process"]["name"], u["supply_v"]["Vdd"], u["temperature_c"])
                        for u in req["corners"]["units"]
                    ],
                    REDUCED_SET,
                )

    def test_run_settings_and_field_order_are_the_ramp_probes(self):
        ramp = rp.request("flat", "/osdi")
        req = probe.request("up_0850", "/osdi")
        self.assertEqual(list(req), list(ramp))
        for key in ("engine", "netlist_source", "models", "options", "corners"):
            with self.subTest(key=key):
                self.assertEqual(req[key], ramp[key])
        self.assertEqual(
            req["options"]["osdi_preload"],
            [f"/osdi/{n}.osdi" for n in ("psp103", "psp103_nqs", "r3_cmc", "mosvar")],
        )

    def test_corners_follow_the_shared_reduced_set(self):
        moved = [{"process": "mos_fs", "Vdd": 1.1, "temperature_c": 85}]
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "corners.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"schema": 1, "reduced_set": {"corners": moved}}, fh)
            with mock.patch.object(rp, "CORNERS", path):
                units = probe.request("dn_1000", "/osdi")["corners"]["units"]
        self.assertEqual(
            [(u["process"]["name"], u["supply_v"]["Vdd"], u["temperature_c"]) for u in units],
            [("mos_fs", 1.1, 85)],
        )

    def test_no_ramp_request_stimulus_or_window_scan_is_built(self):
        with no_ramp():
            for case in probe.CASES:
                with self.subTest(case=case):
                    self.assertEqual(len(probe.request(case, "/osdi")["measurements"]), 8)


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

    def test_validation_builds_no_ramp_request(self):
        with no_ramp():
            self.assertEqual(self.run_evaluate(), 1)
        self.assertTrue(os.path.exists(os.path.join(self.dir, "hold-timings.json")))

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
