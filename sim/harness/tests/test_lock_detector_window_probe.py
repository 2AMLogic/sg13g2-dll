"""The lock-detector phase-window probe (issue #556): stimulus, verdicts, window. Nothing simulates."""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.join(HERE, "..", "..", "lock-detector-smoke")
sys.path.insert(0, BENCH)

_SPEC = importlib.util.spec_from_file_location(
    "lock_detector_window_probe", os.path.join(BENCH, "window_probe.py")
)
probe = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(probe)
rp = probe.rp

VDD = 1.2


def corner(e_ps=0, tap_edge=30, lock=(), flags=None, process="mos_tt", end=None):
    """A returned unit: ideal clocks at E_PS, node levels from FLAGS, LOCK events from LOCK."""
    levels = {"s1": "high", "s2_n": "high", "active": "high", "still": "high", "good": "high"}
    levels.update(flags or {})
    swing = {"high": (1.19, 1.2), "low": (0.0, 0.01), "unsettled": (0.0, 1.2)}
    risen = any(e == "rise" for _, e in lock) and lock[-1][1] == "rise"
    end = (VDD if risen else 0.0) if end is None else end
    t_ref = [probe.REF_CROSS_S + k * rp.PERIOD for k in range(64, 193)]
    t_tapn = [t + e_ps * 1e-12 for t in t_ref]

    def series(name, times, edges=None):
        edges = ["rise"] * len(times) if edges is None else edges
        return {
            "name": name,
            "status": "pass",
            "value": len(times),
            "crossings": {"times": times, "edges": edges, "truncated": False},
        }

    def scalar(name, value):
        return {"name": name, "status": "pass", "value": value}

    meas = [
        series("t_ref", t_ref),
        series("t_tapn", t_tapn),
        series("t_refd", [100.6e-9]),
        series("t_tapd", [100.7e-9]),
        series("t_to", []),
        series("t_lock", [t for t, _ in lock], [e for _, e in lock]),
    ]
    for node, state in levels.items():
        lo, hi = swing[state]
        meas += [scalar(f"{node}_min", lo), scalar(f"{node}_max", hi), series(f"t_{node}", [])]
    meas += [
        scalar("lock_min", 0.0),
        scalar("lock_max", end),
        scalar("lock_max_settle", 0.0),
        scalar("lock_at_deadline", end),
        scalar("lock_at_end", end),
        scalar("vctrl_min", probe.VCTRL),
        scalar("vctrl_max", probe.VCTRL),
    ]
    return {
        "corner_id": f"{process}/1.200V/27C/params:e_ps={e_ps},tap_edge_ps={tap_edge}",
        "process": process,
        "status": "pass",
        "supply_v": {"Vdd": VDD},
        "temperature_c": 27,
        "params": {"e_ps": e_ps, "tap_edge_ps": tap_edge},
        "measurements": meas,
    }


ON_TIME = [(70e-9, "rise")]


def group(verdicts):
    """Evaluated units of one corner from {offset: kwargs for corner()}."""
    return [probe.evaluate_unit(corner(e_ps=e, **kw)) for e, kw in verdicts.items()]


class Stimulus(unittest.TestCase):
    def test_ref_is_the_spec_input_and_duty_is_half(self):
        text = probe.body()
        self.assertIn("Vck ck 0 PULSE(0 1 0.5n 100p 100p 400p 1n)", text)
        # 100 ps ramp from 0.5 ns crosses half at 0.55 ns; high for 50 + 400 + 50 ps.
        self.assertAlmostEqual(probe.REF_CROSS_S, 0.5e-9 + 0.5 * probe.REF_EDGE_PS * 1e-12)
        self.assertIn(f"Vctrl vctrl 0 {probe.VCTRL:.3f}", text)
        self.assertIn("Cl lock 0 20f", text)

    def test_tapn_half_crossing_lands_e_after_the_next_ref_crossing(self):
        self.assertIn("{1.55n+(e_ps-0.5*tap_edge_ps)*1p}", probe.body())
        # The issue's check: a 30 ps ramp starting 1 ns after the REF ramp is e = -35 ps.
        start_delay_ps = 1000.0
        e = start_delay_ps + 0.5 * 30 - 0.5 * probe.REF_EDGE_PS - 1000.0
        self.assertEqual(e, -35.0)

    def test_offsets_spec(self):
        self.assertEqual(probe.parse_offsets("20,-20,0,0"), [-20, 0, 20])
        self.assertEqual(probe.parse_offsets("-10:10:5,-35"), [-35, -10, -5, 0, 5, 10])
        self.assertEqual(probe.parse_offsets(""), [])
        with self.assertRaises(ValueError):
            probe.parse_offsets("10:0:5")

    def test_units_cross_reduced_corners_edges_and_offsets(self):
        sections = ["mos_tt", "mos_ss", "mos_ff"]
        by = {s: [-20, 0, 20] for s in sections}
        by["mos_ff"] = [0]
        got = probe.units(by, (30, 100))
        self.assertEqual(len(got), 2 * (3 + 3 + 1))
        self.assertEqual(
            {(u["process"]["name"], u["supply_v"]["Vdd"], u["temperature_c"]) for u in got},
            {("mos_tt", 1.2, 27), ("mos_ss", 1.08, 125), ("mos_ff", 1.32, -40)},
        )
        self.assertIn({"e_ps": -20, "tap_edge_ps": 100}, [u["params"] for u in got])

    def test_graded_window_is_first_true_edge_to_the_deadline(self):
        self.assertAlmostEqual(probe.T_FIRST, 64.55e-9)
        self.assertAlmostEqual(probe.T_DEADLINE, 192.55e-9)
        cards = {m["name"]: m for m in probe.measurements()}
        self.assertIn("from=64.55n to=192.55n", cards["s1_min"]["spice"])
        self.assertIn("from=64.55n to=192.55n", cards["s2_n_max"]["spice"])
        self.assertEqual(cards["t_ref"]["crossings"]["level"], {"frac_of": "Vdd", "fraction": 0.5})
        self.assertLess(probe.T_DEADLINE, probe.TSTOP)


class Verdict(unittest.TestCase):
    def test_error_is_the_paired_crossing_difference(self):
        unit = probe.evaluate_unit(corner(e_ps=-20, lock=ON_TIME))
        self.assertAlmostEqual(unit["e_mean_ps"], -20.0, places=6)
        self.assertAlmostEqual(unit["e_min_ps"], unit["e_max_ps"], places=6)
        self.assertEqual(unit["e_pairs"], 128)

    def test_on_time_rise_that_holds_is_accepted(self):
        unit = probe.evaluate_unit(corner(lock=ON_TIME))
        self.assertEqual(unit["verdict"], "accept")
        self.assertEqual(unit["nodes"]["s1"]["state"], "high")

    def test_no_crossing_through_the_deadline_is_rejected(self):
        unit = probe.evaluate_unit(corner(e_ps=-20, flags={"s2_n": "low", "good": "low"}))
        self.assertEqual(unit["verdict"], "reject")
        self.assertEqual(probe.limiting(unit), {"s2_n": "low"})

    def test_late_rise_or_a_fall_is_ambiguous(self):
        late = probe.evaluate_unit(corner(lock=[(195e-9, "rise")]))
        self.assertEqual(late["verdict"], "ambiguous")
        fell = probe.evaluate_unit(corner(lock=[(70e-9, "rise"), (150e-9, "fall")]))
        self.assertEqual(fell["verdict"], "ambiguous")
        self.assertEqual(fell["lock_falls_s"], [150e-9])

    def test_unsettled_flag_is_reported_whatever_lock_does(self):
        unit = probe.evaluate_unit(corner(flags={"s2_n": "unsettled", "good": "unsettled"}))
        self.assertEqual(unit["nodes"]["s2_n"]["state"], "unsettled")
        self.assertEqual(unit["verdict"], "reject")

    def test_sensor_or_enable_not_high_is_invalid_not_a_window_result(self):
        for node in ("active", "still"):
            unit = probe.evaluate_unit(corner(flags={node: "low"}))
            self.assertEqual(unit["verdict"], "invalid")

    def test_thresholds(self):
        self.assertEqual(probe.classify(0.8 * VDD, VDD, VDD), "high")
        self.assertEqual(probe.classify(0.79 * VDD, VDD, VDD), "unsettled")
        self.assertEqual(probe.classify(0.0, 0.2 * VDD, VDD), "low")
        self.assertEqual(probe.classify(0.0, 0.21 * VDD, VDD), "unsettled")


class Window(unittest.TestCase):
    def test_brackets_name_the_limiting_flag_on_each_side(self):
        early = {"flags": {"s2_n": "low", "good": "low"}}
        late = {"flags": {"s1": "low", "good": "low"}}
        ok = {"lock": ON_TIME}
        w = probe.summarize(group({-20: early, -10: early, 0: ok, 20: ok, 40: ok, 50: late}))
        self.assertEqual(w["accepted_runs_ps"], [[0, 40]])
        self.assertEqual((w["accepted_width_ps"], w["accepted_centre_ps"]), (40, 20.0))
        self.assertTrue(w["contiguous"] and w["zero_accepted"])
        self.assertEqual((w["early"]["other_ps"], w["early"]["accept_ps"]), (-10, 0))
        self.assertEqual(w["early"]["limiting_flag"], ["s2_n"])
        self.assertEqual(w["early"]["resolution_ps"], 10)
        self.assertEqual((w["late"]["accept_ps"], w["late"]["other_ps"]), (40, 50))
        self.assertEqual(w["late"]["limiting_flag"], ["s1"])
        self.assertEqual(w["rejected_in_tol_ps"], [-20, -10])
        self.assertEqual(w["rejected_in_tol_runs_ps"], [[-20, -10]])
        self.assertEqual(w["accepted_outside_tol_ps"], [40])
        self.assertEqual(w["accepted_outside_tol_runs_ps"], [[40, 40]])
        self.assertEqual(w["ref_to_refd_ps_range"], [w["ref_to_refd_ps_range"][0]] * 2)

    def test_acceptance_outside_the_tolerance_is_reported_per_side(self):
        ok = {"lock": ON_TIME}
        w = probe.summarize(group({-40: ok, -30: ok, -20: ok, 0: ok, 20: ok, 30: ok}))
        self.assertEqual(w["accepted_outside_tol_runs_ps"], [[-40, -30], [30, 30]])
        self.assertEqual(w["rejected_in_tol_ps"], [])

    def test_disjoint_and_unsettled_regions_are_reported(self):
        ok = {"lock": ON_TIME}
        hole = {"flags": {"s2_n": "unsettled", "good": "unsettled"}, "lock": [(195e-9, "rise")]}
        w = probe.summarize(group({0: ok, 1: hole, 2: ok}))
        self.assertFalse(w["contiguous"])
        self.assertEqual(w["accepted_runs_ps"], [[0, 0], [2, 2]])
        self.assertEqual(w["not_settled_ps"], [1])
        self.assertEqual(w["ambiguous_ps"], [1])

    def test_no_window_reports_the_tested_bounds(self):
        bad = {"flags": {"s1": "low", "good": "low"}}
        w = probe.summarize(group({-20: bad, 0: bad, 20: bad}))
        self.assertEqual(w["accepted_runs_ps"], [])
        self.assertIsNone(w["early"])
        self.assertEqual((w["tested_min_ps"], w["tested_max_ps"]), (-20, 20))
        self.assertFalse(w["zero_accepted"])
        self.assertEqual(w["rejected_in_tol_runs_ps"], [[-20, 20]])

    def test_runs_follow_the_tested_grid_not_the_integers(self):
        self.assertEqual(probe.runs_of([-20, -10, 20], [-20, -10, 0, 10, 20]), [[-20, -10], [20, 20]])

    def test_open_side_has_no_bracket(self):
        w = probe.summarize(group({0: {"lock": ON_TIME}, 10: {"lock": ON_TIME}}))
        self.assertIsNone(w["late"]["other_ps"])
        self.assertNotIn("limiting_flag", w["late"])


class PhaseWindowDecision(unittest.TestCase):
    """Check decision 0034 against the original detector's simulated offsets."""

    @classmethod
    def setUpClass(cls):
        bench = Path(BENCH).resolve()
        units, _, _ = probe.load(bench / "results/20270101T082402Z-phasewindow")
        cls.groups = {}
        for unit in units:
            key = (unit["process"].removeprefix("mos_"), unit["tap_edge_ps"])
            cls.groups.setdefault(key, {})[unit["e_set_ps"]] = unit
        decision = bench.parents[1] / "spec/decisions/0034-lock-detector-phase-window-centre.md"
        cls.rows = [
            [cell.strip() for cell in line.strip("|").split("|")]
            for line in decision.read_text(encoding="utf-8").splitlines()
            if line.startswith("|")
        ]

    @staticmethod
    def signed(ps):
        return f"{ps:+d}".replace("-", "−") if ps else "0"

    def test_30_ps_sampler_and_lock_at_zero_and_the_tt_neighbour(self):
        for process, offset in (("tt", -1), ("tt", 0), ("ff", 0)):
            with self.subTest(process=process, offset=offset):
                unit = self.groups[process, 30][offset]
                rise = unit["lock_rise_s"]
                expected = [
                    process, self.signed(offset),
                    str(unit["nodes"]["s2_n"]["crossings_graded"]),
                    unit["nodes"]["good"]["state"],
                    "none" if rise is None else f"{rise * 1e9:.3f}",
                    unit["verdict"],
                ]
                self.assertIn(expected, self.rows)

    def test_shifts_cover_both_tapn_edges_at_each_corner(self):
        for process in ("tt", "ss", "ff"):
            with self.subTest(process=process):
                spans = []
                for edge in (30, 100):
                    window = probe.summarize(self.groups[process, edge].values())
                    (span,) = window["accepted_runs_ps"]
                    spans.append(span)
                lo = max(a for a, _ in spans)
                hi = min(b for _, b in spans)
                accepted = [f"{self.signed(a)} to {self.signed(b)}" for a, b in spans]
                shifts = [f"{lo + radius} to {hi - radius}" for radius in (20, 30)]
                self.assertIn([process, *accepted, *shifts], self.rows)


class Evidence(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = os.path.join(self.tmp.name, "run")
        os.makedirs(os.path.join(self.out, "decks"))
        os.makedirs(os.path.join(self.out, "requests"))
        with open(rp.NETLIST, encoding="utf-8") as fh:
            self.deck = (fh.read() + probe.body()).encode()
        with open(os.path.join(self.out, "decks", probe.DECK), "wb") as fh:
            fh.write(self.deck)
        by = {"mos_tt": [0, 20], "mos_ss": [], "mos_ff": []}
        self.req = probe.request("a", probe.units(by, (30,)), "/osdi")
        self.env = {
            "status": "pass",
            "errored": 0,
            "inconclusive": 0,
            "environment": {"netlist_sha256": hashlib.sha256(self.deck).hexdigest()},
            "corners": [corner(0, lock=ON_TIME), corner(20, lock=ON_TIME)],
        }
        for c in self.env["corners"]:
            have = {m["name"] for m in c["measurements"]}
            self.assertEqual(have, {m["name"] for m in self.req["measurements"]})

    def write(self):
        with open(os.path.join(self.out, "requests", "a.request.json"), "w", encoding="utf-8") as fh:
            json.dump(self.req, fh)
        with open(os.path.join(self.out, "a.envelope.json"), "w", encoding="utf-8") as fh:
            json.dump(self.env, fh)

    def run_evaluate(self):
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rc = probe.main(["evaluate", self.out])
        return rc, err.getvalue()

    def test_complete_run_is_written_once(self):
        self.write()
        self.assertEqual(self.run_evaluate()[0], 0)
        with open(os.path.join(self.out, "window.json"), encoding="utf-8") as fh:
            result = json.load(fh)
        self.assertEqual(len(result["units"]), 2)
        self.assertEqual(result["windows"][0]["accepted_runs_ps"], [[0, 20]])
        self.assertEqual(result["definitions"]["graded_ref_edges"], [64, 192])
        # Append-only: a second evaluate refuses to overwrite.
        self.assertEqual(self.run_evaluate()[0], 2)

    def rejected(self, needle):
        self.write()
        rc, err = self.run_evaluate()
        self.assertEqual(rc, 2)
        self.assertIn(needle, err)
        self.assertFalse(os.path.exists(os.path.join(self.out, "window.json")))

    def test_other_deck_is_rejected(self):
        self.env["environment"]["netlist_sha256"] = "0" * 64
        self.rejected("did not simulate the archived deck")

    def test_missing_unit_is_rejected(self):
        self.env["corners"].pop()
        self.rejected("not the requested units")

    def test_errored_unit_is_rejected(self):
        self.env["errored"] = 1
        self.rejected("engine execution was not successful")

    def test_truncated_series_is_rejected(self):
        series = next(m for m in self.env["corners"][0]["measurements"] if m["name"] == "t_s2_n")
        series["crossings"]["truncated"] = True
        self.rejected("truncated crossing data")

    def test_offset_that_was_not_applied_is_rejected(self):
        self.env["corners"][1] = dict(corner(0, lock=ON_TIME), params={"e_ps": 20, "tap_edge_ps": 30})
        self.rejected("simulated error is not the set offset")

    def test_missing_measurement_is_rejected(self):
        self.env["corners"][0]["measurements"].pop()
        self.rejected("missing, repeated or unexpected measurements")


if __name__ == "__main__":
    unittest.main()
