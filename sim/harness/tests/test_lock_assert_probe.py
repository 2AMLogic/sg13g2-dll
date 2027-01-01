"""The LOCK assertion probe (issue #554) is generated and graded by one tool.

`sim/lock-assert/assert_probe.py` builds the mixed-loop request (a dllbench build on the
behavioural loop around the committed lock detector, plus the history cards the exact
predicate needs) and the sensor-only slew request, and grades the returned envelopes.
The tests pin the stimulus, the DUT wiring and the grading on hand-computed cases;
nothing simulates.
"""

import contextlib
import hashlib
import importlib.util
import io
import json
import math
import os
import shutil
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(os.path.dirname(HERE))
BENCH = os.path.join(SIM, "lock-assert")
ARCHIVE = os.path.join(BENCH, "results", "20270101T071638Z")
NETLIST = os.path.join(SIM, "..", "design", "netlist", "lock_detector.spice")

_SPEC = importlib.util.spec_from_file_location("lock_assert_probe", os.path.join(BENCH, "assert_probe.py"))
probe = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(probe)
import lock_history  # noqa: E402  (the probe puts sim/harness on the path)

T = probe.PERIOD
LOCK_END_AT = 1997e-9   # the archived request's lock_end card, 3 ns before the stop


def trace(n, bad_delay=(), step_at=None, step_v=0.0, disable=math.inf, reenable=math.inf):
    """Ideal edges 1..n at one period, with `bad_delay` edges 100 ps late and VCTRL stepping
    by `step_v` inside cycle `step_at`."""
    refs = [probe.edge(j) for j in range(1, n + 2)]
    arrivals = [refs[j] + (100e-12 if j in bad_delay else 0.0) for j in range(1, n + 1)]
    vhi, vlo = {}, {}
    for k in range(1, n + 1):
        before = 0.8 if step_at is None or k <= step_at else 0.8 + step_v
        after = 0.8 if step_at is None or k < step_at else 0.8 + step_v
        vhi[k], vlo[k] = max(before, after), min(before, after)
    return probe.windows(refs, arrivals, vhi, vlo, disable, reenable)


class Predicate(unittest.TestCase):
    def test_window_needs_64_cycles_of_history(self):
        win = trace(200)
        self.assertEqual(min(win), 64)
        self.assertTrue(all(w.qualified_at is not None for w in win.values()))

    def test_one_late_edge_breaks_exactly_the_64_windows_that_contain_it(self):
        win = trace(300, bad_delay={150})
        false = [j for j, w in win.items() if w.qualified_at is None]
        self.assertEqual(false, list(range(150, 214)))

    def test_a_window_needs_64_whole_enabled_cycles(self):
        win = trace(1100, disable=800e-9, reenable=900e-9)
        # Cycle 800 straddles disable. Cycle 901 is the first fully enabled cycle.
        self.assertEqual(win[799].qualified_at, probe.edge(800))
        self.assertTrue(all(win[j].qualified_at is None for j in range(800, 964)))
        self.assertEqual(win[964].qualified_at, probe.edge(965))

    def test_span_limit_is_exclusive_at_5_mV(self):
        w = trace(200, step_at=120, step_v=5e-3)[150]
        self.assertAlmostEqual(w.span, 5e-3)
        self.assertIsNone(w.qualified_at)
        self.assertIsNotNone(trace(200, step_at=120, step_v=4.9e-3)[150].qualified_at)

    def test_first_sustained_window_is_after_the_last_false_one(self):
        win = trace(400, bad_delay={150, 230})
        # windows 214..229 hold between the two breaks but do not persist
        self.assertIsNotNone(win[220].qualified_at)
        self.assertEqual(probe.first_sustained(win, 151, 400), 294)
        self.assertIsNone(probe.first_sustained(trace(400, bad_delay={399}), 151, 400))


def run_of(a, b, loss=None):
    """A qualifying run: windows end at every whole nanosecond from a to b, and the next one fails."""
    return (a * 1e-9, b * 1e-9, (b + 1 if loss is None else loss) * 1e-9)


class Assertion(unittest.TestCase):
    """One window from 1000 to 1064 ns with its deadline at 1192 ns, in an acquisition that starts at
    900 ns. The predicate held up to 899 ns, and holds again from 1064 ns on."""

    def grade(self, events, start_high=False, stop=2000e-9, runs=None):
        runs = [run_of(100, 899), run_of(1064, 2000, 2000)] if runs is None else runs
        return probe.assertion(start_high, [(t * 1e-9, kind) for t, kind in events], 1000e-9, 1064e-9, 1192e-9, stop,
                               runs, 900e-9)

    def test_rise_inside_the_deadline_is_on_time_with_its_margin(self):
        a = self.grade([(950, "fall"), (1150, "rise")], start_high=True)
        self.assertEqual(a["verdict"], "on time")
        self.assertAlmostEqual(a["margin_ns"], 42.0)
        self.assertNotIn("premature_rises_ns", a)

    def test_rise_after_the_deadline_is_late_by_the_difference(self):
        a = self.grade([(950, "fall"), (1240, "rise")], start_high=True)
        self.assertEqual(a["verdict"], "late")
        self.assertAlmostEqual(a["late_by_ns"], 48.0)

    def test_low_through_the_end_of_the_run_is_absent(self):
        a = self.grade([(950, "fall")], start_high=True)
        self.assertEqual(a["verdict"], "absent")
        self.assertFalse(a["lock_high_at_deadline"])

    def test_a_level_that_was_already_high_demonstrates_nothing(self):
        for events, start in (([], True), ([(400, "rise")], False)):
            a = self.grade(events, start_high=start)
            self.assertEqual(a["verdict"], "not demonstrated")

    def test_a_run_that_stops_before_the_deadline_is_inconclusive(self):
        a = self.grade([(950, "fall")], start_high=True, stop=1190e-9)
        self.assertEqual(a["verdict"], "inconclusive")

    def test_a_rise_with_no_window_in_the_preceding_128_cycles_is_premature(self):
        a = self.grade([(902, "fall"), (1040, "rise")], start_high=True)   # the last window ended 141 ns before
        self.assertEqual(a["verdict"], "premature")
        self.assertAlmostEqual(a["lock_rise_ns"], 1040.0)
        self.assertNotIn("margin_ns", a)

    def test_a_rise_on_old_history_is_premature_once_that_history_expires(self):
        # allowed from 1010 to 899 + 128 = 1027 ns, then high with nothing behind it until 1064 ns
        a = self.grade([(902, "fall"), (1010, "rise")], start_high=True)
        self.assertEqual(a["verdict"], "premature")

    def test_a_rise_on_old_history_that_does_not_expire_is_allowed_but_shows_no_assertion(self):
        runs = [run_of(100, 980), run_of(1064, 2000, 2000)]
        a = self.grade([(985, "fall"), (1010, "rise")], start_high=True, runs=runs)
        self.assertEqual(a["verdict"], "not demonstrated")
        self.assertIn("before the predicate held again", a["why"])

    def test_a_rise_that_answers_an_earlier_brief_hold_is_on_time(self):
        runs = [run_of(100, 899), run_of(990, 999), run_of(1064, 2000, 2000)]
        a = self.grade([(902, "fall"), (1010, "rise")], start_high=True, runs=runs)
        self.assertEqual(a["verdict"], "on time")

    def test_a_premature_pulse_denies_credit_to_a_later_rise_and_is_named_beside_a_late_one(self):
        pulse = [(902, "fall"), (1040, "rise"), (1050, "fall")]
        a = self.grade(pulse + [(1150, "rise")], start_high=True)
        self.assertEqual(a["verdict"], "premature")
        a = self.grade(pulse + [(1240, "rise")], start_high=True)
        self.assertEqual(a["verdict"], "late")
        self.assertEqual([round(t, 6) for t in a["premature_rises_ns"]], [1040.0])


class Levels(unittest.TestCase):
    TIMES = [10e-9, 30e-9, 50e-9]

    def history(self, times, edges, samples):
        return probe.history("x", {"times": times, "edges": edges}, samples)

    def test_events_follow_the_recorded_directions(self):
        start, evs = self.history(self.TIMES, ["fall", "rise", "fall"], [(20e-9, False), (40e-9, True)])
        self.assertTrue(start)
        self.assertEqual([k for _, k in evs], ["fall", "rise", "fall"])
        self.assertTrue(probe.level_at(start, self.TIMES, 40e-9))
        self.assertFalse(probe.level_at(start, self.TIMES, 60e-9))

    def test_a_crossing_before_the_first_sample_does_not_invert_the_rest(self):
        start, evs = self.history([0.05e-9, 30e-9], ["rise", "fall"], [(0.1e-9, True)])
        self.assertFalse(start)
        self.assertEqual(evs[-1], (30e-9, "fall"))

    def test_the_sampled_level_stands_when_nothing_crosses(self):
        self.assertEqual(self.history([], [], [(0.1e-9, True)]), (True, []))

    def test_directions_that_contradict_a_sample_or_do_not_alternate_are_refused(self):
        for edges, samples in ((["fall", "rise", "fall"], [(20e-9, True)]), (["fall", "fall", "rise"], [(1e-9, True)])):
            with self.assertRaises(probe.ProbeError):
                self.history(self.TIMES, edges, samples)

    def test_sustained_rise_needs_a_high_end_and_a_final_rise(self):
        self.assertEqual(probe.sustained_rise([(10e-9, "fall"), (30e-9, "rise")], True), 30e-9)
        self.assertIsNone(probe.sustained_rise([(10e-9, "fall")], False))
        self.assertIsNone(probe.sustained_rise([], True))


def series(name, start_high, times, vdd=1.2):
    """A crossing series as `klt sim` records it, alternating from `start_high`."""
    edges = ["fall" if start_high ^ (i % 2 == 1) else "rise" for i in range(len(times))]
    return {"name": name, "value": len(times),
            "crossings": {"times": list(times), "edges": edges, "truncated": False, "level": vdd / 2}}


def rises(name, times, vdd):
    return {"name": name, "value": len(times),
            "crossings": {"times": list(times), "edges": ["rise"] * len(times), "truncated": False, "level": vdd / 2}}


def find(corner, name):
    return next(m for m in corner["measurements"] if m["name"] == name)


def delay_cards(ref, t8, j_end):
    """Scalar observations of the same launches as the crossing series."""
    vals = {"tclk_edge": ref[0]}
    for j in range(16, j_end + 1, 16):
        vals[f"te_{j}"], vals[f"ds_{j}"] = ref[j - 1], t8[j - 1] - ref[j - 1]
    worst = 0.0
    for n, i in enumerate(range(j_end - 64, j_end), 1):
        vals[f"d8_{n:02d}"] = t8[i] - ref[i]
        worst = max(worst, abs(t8[i] - ref[i] - T))
        vals[f"c_{n:02d}"] = worst
    vals["perr"] = worst / T
    return vals


def refresh_delays(corner, j_end):
    ref, t8 = (find(corner, name)["crossings"]["times"] for name in ("t_ref", "t_t8"))
    cards = delay_cards(ref, t8, j_end)
    for m in corner["measurements"]:
        if m["name"] in cards:
            m["value"] = cards[m["name"]]


def synthetic_corner(lock_rise_ns, vdd=1.2, final=0.748, lock_start=False, lock_ns=None):
    """One envelope corner of a 2 us re-enable run with a known answer.

    VCTRL starts at VDD and approaches `final` with a 20 ns time constant, is held through the
    disable (800-900 ns), is reset to VDD at the re-enable and approaches `final` again. The T8
    delay is one period plus 1 ps per mV of VCTRL above `final`. LOCK rises at 250 ns, falls at
    902 ns and rises again at `lock_rise_ns` (None: never), or crosses at `lock_ns` from `lock_start`."""
    n = 2000

    def vc(t):
        t0 = 900e-9 if t >= 900e-9 else 0.0
        return final + (vdd - final) * math.exp(-(t - t0) / 20e-9)

    t_ref = [probe.edge(k) for k in range(1, n + 1)]
    t_t8 = [t_ref[k - 1] + T - 1e-12 * (vc(t_ref[k - 1]) - final) * 1e3 for k in range(1, n)]
    if lock_ns is None:
        lock_ns = [250.0, 902.0] + ([lock_rise_ns] if lock_rise_ns else [])
    lock = [t * 1e-9 for t in lock_ns]
    meas = [
        rises("t_ref", t_ref, vdd),
        rises("t_t8", t_t8, vdd),
        series("t_en", True, [800e-9, 900e-9], vdd),
        series("t_lock", lock_start, lock, vdd),
        series("t_still", True, [2e-9, 180e-9, 901e-9, 1150e-9], vdd),
        series("t_good", True, [2e-9, 181e-9, 901e-9, 1151e-9], vdd),
        series("t_s1", True, [901e-9, 905e-9], vdd),
        series("t_s2n", True, [901e-9, 960e-9], vdd),
        rises("t_to", [245e-9, 1215e-9], vdd),
    ]
    vals = {"lock_t0": vdd * probe.level_at(lock_start, lock, 0.1e-9),
            "still_t0": vdd, "good_t0": vdd, "s1_t0": vdd, "s2n_t0": vdd}
    for k in range(1, n):
        a, b = vc(probe.edge(k)), vc(probe.edge(k + 1))
        if probe.edge(k) < 900e-9 <= probe.edge(k + 1):
            a = vdd
        vals[f"vhi_{k:04d}"], vals[f"vlo_{k:04d}"] = max(a, b), min(a, b)
    for k in range(16, n, 16):
        vals.update({f"vsa_{k:04d}": 0.4, f"vsb_{k:04d}": 0.4, f"vsah_{k:04d}": 0.404, f"vsal_{k:04d}": 0.396})
    j_end = probe.dllbench.window_end(T, 2e-6)
    vals.update(delay_cards(t_ref, t_t8, j_end))
    for j in range(16, j_end + 1, 16):
        vals[f"ls_{j}"] = float(probe.level_at(lock_start, lock, t_ref[j - 1]))
    vals.update(vcmin=final, vcmax=final, vcpp=0.0, rail_hi=vdd - final, rail_lo=final,
                vcmin_stop=final, vcmax_stop=final, capture_end=2e-6,
                lock_end=float(probe.level_at(lock_start, lock, LOCK_END_AT)))
    meas += [{"name": k, "value": v} for k, v in vals.items()]
    axes = {"vic": -1.0, "vton": -1.0, "vtdis": 800.0, "vtre": 900.0, "vtclk": -1.0}
    corner = {"corner_id": "synthetic", "supply_v": dict(axes, Vdd=vdd), "measurements": meas}
    req = {"period_s": T, "window": {"j_end": j_end}, "lock_end_s": LOCK_END_AT, "states": [{"name": "s5c_reenable", "ic": axes, "ref_ns": 900.0}]}
    manifest = {"run_s": 2e-6, "profile": "samples", "tol": 0.02, "f0_hz": 1e9}
    return corner, req, manifest


class LoopEvaluation(unittest.TestCase):
    """The whole loop grading on a run whose answer is known in closed form.

    After the re-enable VCTRL is 452 mV x exp(-t / 20 ns) above its final value, and the delay
    error is 1 ps per mV, so the 5 mV span is the binding clause. A window's span is what is
    left to go at its start less the 0.2 mV left 64 ns later, so it is under 5 mV once
    452 x exp(-t / 20) < 5.2, t > 89.3 ns. The first cycle starting after 989.3 ns is cycle 991
    (990.05 ns), so the window's last edge is 1054. T8 edge 1054 arrives at 1054.05 ns and the
    deadline is 128 ns later, 1182.05 ns."""

    def test_late_rise_is_graded_against_the_exact_window(self):
        out = probe.loop_corner(*synthetic_corner(1216.0))
        re = out["reenable"]
        self.assertEqual(re["qualifying"]["edge"], 1054)
        self.assertEqual(re["qualifying"]["first_edge"], 991)
        self.assertAlmostEqual(re["assertion"]["window_end_ns"], 1054.05, places=2)
        self.assertAlmostEqual(re["assertion"]["deadline_ns"], 1182.05, places=2)
        self.assertEqual(re["assertion"]["verdict"], "late")
        self.assertAlmostEqual(re["assertion"]["late_by_ns"], 1216.0 - 1182.05, places=2)
        self.assertAlmostEqual(re["lock_fall_ns"], 902.0)
        self.assertAlmostEqual(re["gating"]["still_last_rise_ns"], 1150.0)
        self.assertAlmostEqual(re["gating"]["phase_flags_true_ns"], 960.0)
        # flags sampled on REF edge 960 (959.05 ns) see T8 edge 959: 452 mV x exp(-58.05 / 20) = 24.8 ps short
        self.assertEqual(re["gating"]["phase_flags_true_edge"], 959)
        self.assertAlmostEqual(re["gating"]["delay_when_flags_true_ps"], 1000 - 452 * math.exp(-58.05 / 20), places=2)
        self.assertTrue(out["final_window"]["row8_pass"])
        self.assertAlmostEqual(out["vctrl"]["peak_after_reenable_v"], 1.2)

    def test_rise_inside_the_deadline_passes_and_absence_is_reported(self):
        on_time = probe.loop_corner(*synthetic_corner(1120.0))["reenable"]["assertion"]
        self.assertEqual(on_time["verdict"], "on time")
        self.assertAlmostEqual(on_time["margin_ns"], 1182.05 - 1120.0, places=2)
        absent = probe.loop_corner(*synthetic_corner(None))["reenable"]["assertion"]
        self.assertEqual(absent["verdict"], "absent")

    def test_first_acquisition_is_graded_the_same_way(self):
        acq = probe.loop_corner(*synthetic_corner(1120.0))["acquisition"]
        # the same approach from t = 0: first cycle 91 (90.05 ns), last edge 154, deadline 282.05 ns
        self.assertEqual(acq["qualifying"]["edge"], 154)
        self.assertEqual(acq["assertion"]["verdict"], "on time")
        self.assertAlmostEqual(acq["assertion"]["margin_ns"], 282.05 - 250.0, places=2)

    def test_the_bench_sampled_grade_is_reported_beside_the_exact_one(self):
        grade = probe.loop_corner(*synthetic_corner(1216.0))["bench_grade"]
        self.assertTrue(grade["row8_pass"])
        # the sampled lock time tests the delay alone, every 16 cycles: 452 ps x exp(-t/20) <= 20 ps
        # from t >= 62.4 ns, so the first settled sample is edge 976 (975.05 ns)
        self.assertAlmostEqual(grade["sampled_lock_at_ns"], 975.05, places=2)
        self.assertAlmostEqual(grade["sampled_deadline_ns"], 1103.05, places=2)
        self.assertFalse(grade["lock_latency_ok"])

    def test_the_bench_grade_and_its_table_read_the_sample_that_is_due(self):
        """LOCK is low at edge 1104 (1103.05 ns), where it is due, and high at edge 1120."""
        # The envelope's spelling puts the deadline one ulp above the sample that equals it. A REF crossing
        # 0.1 ps late is within print precision of its edge, so it does not postpone the deadline either.
        for te_976 in (9.7505e-7, 9.750501e-7):
            unit = synthetic_corner(1110)
            find(unit[0], "t_ref")["crossings"]["times"][975] = te_976
            refresh_delays(unit[0], unit[1]["window"]["j_end"])
            grade = probe.loop_corner(*unit)["bench_grade"]
            self.assertEqual((grade["sample_edge"], grade["sample_lock"]), (1104, 0.0))
            self.assertIs(grade["lock_latency_ok"], False)

    def test_a_phase_flag_that_never_settles_is_reported_as_never(self):
        corner, req, manifest = synthetic_corner(None)
        # one pulse per cycle to the end of the run
        pulses = [t for k in range(905, 2000) for t in (k * 1e-9 + 0.22e-9, k * 1e-9 + 0.35e-9)]
        find(corner, "t_s2n").update(series("t_s2n", True, [901e-9] + pulses))
        gate = probe.loop_corner(corner, req, manifest)["reenable"]["gating"]
        self.assertIsNone(gate["phase_flags_true_ns"])
        self.assertEqual(gate["flags_low_at_end"], ["s2n"])
        self.assertAlmostEqual(gate["last_two_flag_crossings_ns"][1], 1999.35)
        text = "\n".join(probe.tables({"loop": [probe.loop_corner(corner, req, manifest)], "sensor": []}))
        self.assertIn("**never**: `s2_n` low at the end", text)

    def refused(self, corner_req_manifest, text):
        with self.assertRaises(probe.ProbeError) as caught:
            probe.loop_corner(*corner_req_manifest)
        self.assertIn(text, str(caught.exception))

    def test_a_capture_that_stops_before_the_deadline_is_refused_not_passed(self):
        unit = synthetic_corner(1120.0)
        corner = unit[0]
        for m in corner["measurements"]:
            if "crossings" in m:
                keep = [i for i, t in enumerate(m["crossings"]["times"]) if t <= 1130e-9]
                for key in ("times", "edges"):
                    m["crossings"][key] = [m["crossings"][key][i] for i in keep]
                m["value"] = len(keep)
        corner["measurements"] = [m for m in corner["measurements"]
                                  if not (m["name"][:4] in ("vhi_", "vlo_") and int(m["name"][4:]) > 1129)]
        self.refused(unit, "REF edge 1131 of 2000")

    def test_t8_arrivals_owed_by_the_stop_are_required(self):
        for count in (1130, 1998):   # the line stops at edge 1130; only the last owed arrival is missing
            unit = synthetic_corner(1120.0)
            c = find(unit[0], "t_t8")["crossings"]
            c["times"], c["edges"] = c["times"][:count], c["edges"][:count]
            find(unit[0], "t_t8")["value"] = count
            self.refused(unit, f"{count} T8 arrivals, and 1999 to 2000")

    def test_vctrl_excursion_after_the_last_ref_breaks_lock_as_in_the_waveform(self):
        unit = synthetic_corner(1120)
        ref, t8 = (find(unit[0], n)["crossings"]["times"] for n in ("t_ref", "t_t8"))
        times = [0, 1999.2e-9, 1999.45e-9, 1999.7e-9, 2e-6]
        volts = [0.748, 0.748, 0.768, 0.748, 0.748]
        wave = lock_history.final_predicate(ref, dict(zip(ref, t8)), t8, times, volts, T, 0.02)
        self.assertFalse(wave["holds"])
        self.assertAlmostEqual(wave["vctrl_pp_v"], 0)
        find(unit[0], "vcmax_stop")["value"] = max(volts)
        out = probe.loop_corner(*unit)
        final = out["final_window"]
        self.assertAlmostEqual(final["ripple_mv"], wave["vctrl_last_window_pp_v"] * 1e3)
        self.assertFalse(final["predicate"])
        self.assertFalse(final["row8_pass"])
        self.assertNotIn("assertion", out["reenable"])
        self.assertEqual(out["row12"]["verdict"], "violated")

    def test_stop_window_enforces_both_rails_even_below_the_ripple_limit(self):
        for final, name, voltage in ((0.052, "vcmin_stop", 0.05), (1.148, "vcmax_stop", 1.15)):
            unit = synthetic_corner(1120, vdd=1.0 if final < 1 else 1.2, final=final)
            find(unit[0], name)["value"] = voltage
            window = probe.loop_corner(*unit)["final_window"]
            self.assertTrue(window["predicate"])
            self.assertFalse(window["rails_clear"])
            self.assertFalse(window["row8_pass"])

    def test_ripple_is_checked_separately_for_the_two_overlapping_windows(self):
        # A dip before 1936 ns and a peak after 1999.05 ns are never in the same window.
        unit = synthetic_corner(1120)
        for name in ("vlo_1936", "vcmin", "rail_lo"):
            find(unit[0], name)["value"] = 0.745
        find(unit[0], "vcpp")["value"] = 0.003
        find(unit[0], "vcmax_stop")["value"] = 0.752
        window = probe.loop_corner(*unit)["final_window"]
        self.assertAlmostEqual(window["ripple_mv"], 4)
        self.assertTrue(window["row8_pass"])
        find(unit[0], "vcmax_stop")["value"] = 0.753
        self.assertFalse(probe.loop_corner(*unit)["final_window"]["row8_pass"])

    def test_bench_extrema_allow_straddling_cycles_and_print_precision(self):
        unit = synthetic_corner(1120)
        # The two peaks can fall before 1933 ns and after 1997 ns respectively.
        for name, voltage in (("vhi_1933", 0.84), ("vhi_1997", 0.751), ("vcmax_stop", 0.751),
                              ("vhi_1980", 0.7480004)):
            find(unit[0], name)["value"] = voltage
        self.assertTrue(probe.loop_corner(*unit)["final_window"]["row8_pass"])

    def test_the_last_partial_cycles_t8_arrival_can_disprove_lock(self):
        unit = synthetic_corner(1120)
        self.assertTrue(probe.loop_corner(*unit)["final_window"]["row8_pass"])
        t8 = find(unit[0], "t_t8")["crossings"]
        t8["times"].append(1999.750e-9)  # 700 ps after REF 2000, before the 2 us stop
        t8["edges"].append("rise")
        find(unit[0], "t_t8")["value"] += 1
        out = probe.loop_corner(*unit)
        final = out["final_window"]
        self.assertFalse(final["row8_pass"])
        self.assertFalse(final["predicate"])
        self.assertAlmostEqual(final["worst_err_ps"], 300)
        self.assertAlmostEqual(final["delay_min_ps"], 700)
        self.assertIsNone(out["reenable"]["qualifying"])
        self.assertNotIn("assertion", out["reenable"])
        self.assertEqual(out["row12"]["verdict"], "violated")

    def test_disabled_cycles_cannot_authorize_a_lock_pulse(self):
        # Last enabled completion 799.05 ns. Permission expires at 927.05 ns.
        for fall, verdict in ((927.04, "on time"), (927.05, "on time"), (927.06, "premature")):
            out = probe.loop_corner(*synthetic_corner(None, lock_ns=[250, 902, 915, fall, 1120]))
            self.assertEqual(out["reenable"]["assertion"]["verdict"], verdict, fall)
        out = probe.loop_corner(*synthetic_corner(None, lock_ns=[250, 902, 950, 970, 1120]))
        a = out["reenable"]["assertion"]
        self.assertEqual(a["verdict"], "premature")
        self.assertAlmostEqual(a["premature_rises_ns"][0], 950)

    def test_window_waits_for_both_cycle_end_and_arrival_at_both_acquisitions(self):
        for delay_ps, rise_ps, verdict in ((-19, -10, "premature"), (-19, 0, "on time"),
                                          (19, 10, "premature"), (19, 20, "on time")):
            unit = synthetic_corner(None, lock_ns=[154.05 + rise_ps / 1000, 902, 1054.05 + rise_ps / 1000])
            times = find(unit[0], "t_t8")["crossings"]["times"]
            for j in (154, 1054):
                times[j - 1] = probe.edge(j + 1) + delay_ps * 1e-12
            out = probe.loop_corner(*unit)
            for phase, j in (("acquisition", 154), ("reenable", 1054)):
                a = out[phase]["assertion"]
                self.assertEqual(a["verdict"], verdict, (phase, delay_ps, rise_ps))
                end = j + 0.05 + max(0, delay_ps) / 1000
                self.assertAlmostEqual(a["window_end_ns"], end)
                self.assertAlmostEqual(a["deadline_ns"], end + 128)

    def delay(self, unit, **edges):
        """Place T8 edge j `ps` after REF edge j+1, for each j given as e1060=40."""
        times = find(unit[0], "t_t8")["crossings"]["times"]
        for name, ps in edges.items():
            times[int(name[1:]) - 1] = probe.edge(int(name[1:]) + 1) + ps * 1e-12
        refresh_delays(unit[0], unit[1]["window"]["j_end"])
        return unit

    def rendered(self, out):
        return "\n".join(probe.tables({"loop": [out], "sensor": []}))

    def faults(self, out, phase="reenable"):
        return [{k: v if isinstance(v, str) or v is None else round(v, 3) for k, v in f.items()}
                for f in (out[phase].get("assertion") or out[phase]).get("row12_faults", [])]

    def test_history_that_expires_while_lock_is_high_is_not_on_time(self):
        """Windows qualify from 1054.05 to 1059.05 ns and again from 1188.05 ns. The lookback
        ends at 1187.05 ns with LOCK high, so the last nanosecond has nothing behind it."""
        unit = self.delay(synthetic_corner(1130.0), e1060=40, e1124=40)
        out = probe.loop_corner(*unit)
        a = out["reenable"]["assertion"]
        self.assertEqual(a["verdict"], "violated")
        self.assertAlmostEqual(a["margin_ns"], 186.05)     # the sustained window's margin stays visible
        self.assertEqual(self.faults(out), [{"fault": "unqualified high", "from_ns": 1187.05, "to_ns": 1188.05}])
        self.assertIn("**ROW 12 VIOLATED**: `LOCK` high from 1187.050 to 1188.050 ns", self.rendered(out))
        self.assertIn("is 186.050 ns early", self.rendered(out))
        # A fall at the expiry and a new rise at the next qualification leave no gap.
        for fall, verdict in ((1187.05, "on time"), (1187.06, "violated")):
            unit = self.delay(synthetic_corner(None, lock_ns=[250, 902, 1130, fall, 1188.05]), e1060=40, e1124=40)
            self.assertEqual(probe.loop_corner(*unit)["reenable"]["assertion"]["verdict"], verdict, fall)

    def test_an_earlier_missed_deadline_is_flagged_beside_the_sustained_window(self):
        """One late T8 edge 1200 ends a run that held past its 1182.05 ns deadline."""
        for rise, missed in ((1380.0, True), (1120.0, False)):
            unit = synthetic_corner(None, lock_ns=[250, 902, rise] if missed else [250, 902, 1120, 1201, 1380])
            out = probe.loop_corner(*self.delay(unit, e1200=40))
            a = out["reenable"]["assertion"]
            self.assertAlmostEqual(a["window_end_ns"], 1264.05)
            self.assertAlmostEqual(a["deadline_ns"], 1392.05)
            self.assertAlmostEqual(a["margin_ns"], 12.05)
            self.assertEqual(a["verdict"], "violated" if missed else "on time")
            self.assertEqual(self.faults(out), [{"fault": "missed deadline", "deadline_ns": 1182.05,
                                                 "window_end_ns": 1054.05, "held_to_ns": 1199.05}] if missed else [])
        # A run lost before its own deadline owed no assertion.
        out = probe.loop_corner(*self.delay(synthetic_corner(1300.0), e1180=40))
        self.assertEqual(out["reenable"]["assertion"]["verdict"], "on time")

    def test_a_fall_while_the_predicate_holds_is_not_on_time(self):
        for lock in ([250, 902, 1120, 1300], [250, 902, 1120, 1300, 1310]):
            out = probe.loop_corner(*synthetic_corner(None, lock_ns=lock))
            self.assertEqual(out["reenable"]["assertion"]["verdict"], "violated")
            self.assertEqual(self.faults(out), [{"fault": "early release", "fall_ns": 1300.0, "held_to_ns": 2000.0}])
        out = probe.loop_corner(*synthetic_corner(None, lock_ns=[250, 500, 501, 902, 1120]))
        self.assertEqual(out["acquisition"]["assertion"]["verdict"], "violated")
        self.assertEqual(out["reenable"]["assertion"]["verdict"], "on time")

    def test_requalification_does_not_excuse_a_missed_release(self):
        """T8 edge 1200 is late, so the loss is at 1200.05 ns and LOCK owes a fall by 1328.05 ns."""
        for fall, late in ((1328.05, False), (1328.06, True)):
            unit = synthetic_corner(None, lock_ns=[250, 902, 1120, fall, 1340])
            out = probe.loop_corner(*self.delay(unit, e1200=40))
            self.assertEqual(out["reenable"]["assertion"]["verdict"], "violated" if late else "on time", fall)
            self.assertEqual([f["fault"] for f in self.faults(out)], ["late release"] * late)
        out = probe.loop_corner(*self.delay(synthetic_corner(1120.0), e1200=40))
        self.assertIn("`LOCK` never falls after the loss at 1200.050 ns, deadline 1328.050 ns", self.rendered(out))

    def test_lock_held_from_before_the_reenable_is_dated_after_it(self):
        out = probe.loop_corner(*synthetic_corner(None, lock_ns=[250.0]))
        self.assertEqual(out["acquisition"]["assertion"]["verdict"], "on time")
        self.assertEqual(out["reenable"]["assertion"]["verdict"], "not demonstrated")
        self.assertEqual(self.faults(out), [
            {"fault": "unqualified high", "from_ns": 927.05, "to_ns": 1054.05},
            {"fault": "late release", "loss_ns": 800.05, "deadline_ns": 928.05, "fall_ns": None}])
        self.assertIn("not demonstrated: LOCK was already high when the window began; **also violated**", self.rendered(out))

    def test_release_is_due_from_the_cycle_interrupted_by_the_recorded_disable(self):
        # The archive's EN falls straddle REF 801 (800.050 ns).
        for disable, deadline in ((800.049207, 928.05), (800.050341, 929.05), (800.050295, 929.05)):
            unit = synthetic_corner(None, lock_ns=[250])
            find(unit[0], "t_en")["crossings"]["times"][0] = disable * 1e-9
            faults = self.faults(probe.loop_corner(*unit))
            release = next(f for f in faults if f["fault"] == "late release")
            self.assertEqual(release["deadline_ns"], deadline)
            # The re-enable excursion is a reference, not when release is due.
            re = probe.loop_corner(*unit)["reenable"]
            self.assertAlmostEqual(re["release_deadline_ns"], deadline)
            self.assertAlmostEqual(re["excursion_reference_ns"], re["first_false_ns"] + 128)

    def test_release_deadline_follows_the_last_loss_before_the_reenable(self):
        # A slip at edge 790 ends the run. Cycles 791 to 800 cannot fill another window before disable.
        out = probe.loop_corner(*self.delay(synthetic_corner(1120), e790=40))
        self.assertAlmostEqual(out["reenable"]["release_deadline_ns"], probe.edge(791) * 1e9 + 128)
        # A delay outside tolerance up to the disable leaves nothing to release.
        out = probe.loop_corner(*self.delay(synthetic_corner(None, lock_ns=[1120]), **{f"e{k}": 40 for k in range(40, 801, 40)}))
        self.assertIsNone(out["reenable"]["release_deadline_ns"])

    def test_faults_are_reported_without_a_sustained_window_before_disable(self):
        unit = self.delay(synthetic_corner(None, lock_ns=[1120]), e790=40)
        out = probe.loop_corner(*unit)
        self.assertNotIn("assertion", out["acquisition"])
        self.assertEqual([f["fault"] for f in self.faults(out, "acquisition")], ["missed deadline"])
        self.assertIn("no qualifying window; **also violated**: `LOCK` low at the 282.050 ns deadline", self.rendered(out))

    def test_failing_row_8_forbids_every_high_even_before_disable(self):
        for unit in (synthetic_corner(1120, final=1.151), self.delay(synthetic_corner(1120), e1990=40)):
            out = probe.loop_corner(*unit)
            self.assertFalse(out["final_window"]["row8_pass"])
            self.assertEqual(out["row12"]["verdict"], "violated")
            spans = [(round(f["from_ns"]), round(f["to_ns"])) for f in out["row12"]["row12_faults"]]
            self.assertEqual(spans, [(250, 902), (1120, 2000)])
            text = self.rendered(out)
            self.assertNotIn("on time", text)
            self.assertIn("**ROW 12 VIOLATED**", text)
            self.assertIn("250.000 to 902.000 ns", text)
            self.assertIn("1120.000 to 2000.000 ns", text)

    def test_failing_row_8_checks_initial_high_and_owes_no_rise(self):
        for start, verdict in ((True, "violated"), (False, "stayed low")):
            unit = self.delay(synthetic_corner(None, lock_start=start, lock_ns=[]), e1999=40)
            out = probe.loop_corner(*unit)
            self.assertEqual(out["row12"]["verdict"], verdict)
            self.assertNotIn("missed deadline", self.rendered(out))
            self.assertNotIn("**ABSENT**", self.rendered(out))
            self.assertIn("0.000 to 2000.000 ns" if start else "stayed low", self.rendered(out))

    def test_rail_clearance_must_exceed_50_mV_on_both_rails(self):
        for final, ok in ((1.15, False), (1.15 - 1e-12, True), (1.15 + 1e-12, False),
                          (0.05, False), (0.05 + 1e-12, True), (0.05 - 1e-12, False)):
            # Keep the synthetic delay law positive on the first launch even at 50 mV.
            out = probe.loop_corner(*synthetic_corner(1120, vdd=1.2 if final > 1 else 1.0, final=final))
            self.assertTrue(out["final_window"]["predicate"])
            self.assertIs(out["final_window"]["rails_clear"], ok, final)
            self.assertIs(out["final_window"]["row8_pass"], ok, final)
            self.assertIs(out["bench_grade"]["row8_pass"], ok, final)

    def test_inconclusive_deadline_does_not_hide_a_premature_pulse(self):
        unit = synthetic_corner(None, lock_ns=[250, 902, 950, 970, 1120, 1821, 1980])
        out = probe.loop_corner(*self.delay(unit, e1820=40))
        a = out["reenable"]["assertion"]
        self.assertEqual(a["verdict"], "inconclusive")
        self.assertAlmostEqual(a["deadline_ns"], 2012.05)
        self.assertEqual([round(t) for t in a["premature_rises_ns"]], [950])
        self.assertIn("inconclusive: the run ends before the deadline; also premature at 950.000 ns", self.rendered(out))

    def test_the_probe_and_the_waveform_harness_agree_on_the_same_history(self):
        """Both apply the same interval rules: a passing verdict here is a passing trace there."""
        for rise, edges in ((1130.0, {"e1060": 40, "e1124": 40}), (1380.0, {"e1200": 40}), (1120.0, {}), (1216.0, {})):
            unit = self.delay(synthetic_corner(rise), **edges)
            a = probe.loop_corner(*unit)["reenable"]["assertion"]
            t_ref, t_t8 = (find(unit[0], n)["crossings"]["times"] for n in ("t_ref", "t_t8"))
            vals = probe.evidence.mvals(unit[0])
            vhi, vlo = ({int(n[4:]): v for n, v in vals.items() if n.startswith(p)} for p in ("vhi_", "vlo_"))
            win = probe.windows(t_ref, t_t8, vhi, vlo, 800e-9, 900e-9)
            lock = find(unit[0], "t_lock")["crossings"]
            highs = probe.high_spans(False, list(zip(lock["times"], lock["edges"])), 2e-6)
            trace = lock_history.Trace(0, T, 0, 0, 0, 1, probe.qualifying_runs(sorted(win.items()), t_ref, 2e-6),
                                       highs, 2e-6, False)
            self.assertEqual(a["verdict"] == "on time", lock_history.check_trace(trace, T) == "pass", (rise, edges))

    def test_the_5_mV_limit_is_exclusive_whatever_the_rounding(self):
        # 0.690 - 0.685 = 4.999999999999893 mV in floating point.
        for final, top, ok in ((0.685, 0.690, False), (0.685, 0.690 - 1e-12, True), (0.685, 0.690 + 1e-12, False),
                               (0.748, 0.753, False), (0.748, 0.753 - 1e-12, True)):
            unit = synthetic_corner(1120.0, final=final)
            find(unit[0], "vhi_1999")["value"] = top
            find(unit[0], "vcmax_stop")["value"] = top
            self.assertIs(probe.loop_corner(*unit)["final_window"]["row8_pass"], ok, (final, top))

    def test_the_20_ps_limit_is_inclusive_whatever_the_rounding(self):
        # 1999.03 - 1998.05 ns is below 980 ps in floating point.
        for t8, ok in ((1.99903e-6, True), (1.99907e-6, True), (1.99903e-6 - 1e-18, False), (1.99903e-6 + 1e-18, True),
                       (1.99907e-6 - 1e-18, True), (1.99907e-6 + 1e-18, False)):
            unit = synthetic_corner(1120.0)
            find(unit[0], "t_ref")["crossings"]["times"][1998] = 1.99805e-6
            find(unit[0], "t_t8")["crossings"]["times"][1998] = t8
            out = probe.loop_corner(*unit)
            self.assertIs(out["final_window"]["row8_pass"], ok, t8)
            self.assertEqual(out["reenable"]["qualifying"] is not None, ok)

    def test_a_flag_with_no_crossing_is_high_since_the_reenable_not_never(self):
        unit = synthetic_corner(1120.0)
        find(unit[0], "t_s1").update(series("t_s1", True, []))
        out = probe.loop_corner(*unit)
        gate = out["reenable"]["gating"]
        self.assertAlmostEqual(gate["phase_flags_true_ns"], 960.0)
        self.assertEqual(gate["flags_high_since_reenable"], ["s1"])
        self.assertNotIn("flags_low_at_end", gate)
        self.assertIn("| 960.000 (`s1` high since before the re-enable) |", self.rendered(out))
        self.assertIn("| high, no rise | 960.000 |", self.rendered(out))
        self.assertNotIn("never", self.rendered(out))
        # Neither flag moves: no delay marks the edge of the phase window.
        find(unit[0], "t_s2n").update(series("t_s2n", True, []))
        out = probe.loop_corner(*unit)
        gate = out["reenable"]["gating"]
        self.assertAlmostEqual(gate["phase_flags_true_ns"], 900.0)
        self.assertNotIn("delay_when_flags_true_ps", gate)
        self.assertIn("| 900.000 (`s1`, `s2_n` high since before the re-enable) | - | - | - |", self.rendered(out))

    def test_phase_settling_includes_a_dropout_after_lock(self):
        for times in ([1200e-9, 1400e-9], [901e-9, 905e-9, 1200e-9, 1400e-9]):
            unit = synthetic_corner(1120)
            find(unit[0], "t_s1").update(series("t_s1", True, times))
            out = probe.loop_corner(*unit)
            gate = out["reenable"]["gating"]
            self.assertAlmostEqual(gate["phase_flags_true_ns"], 1400.0)
            self.assertNotIn("s1", gate.get("flags_high_since_reenable", []))
            self.assertEqual(gate["s1_last_rise_ns"], None if len(times) == 2 else 905.0)
            self.assertIn("| 1400.000 |", self.rendered(out))

    def test_a_flag_that_ends_low_is_never_and_names_its_own_crossings(self):
        for times, start, text in (([], False, "`s1` never crossed VDD/2 after the re-enable"),
                                   ([901e-9], True, "`s1` crossed VDD/2 1 times after the re-enable, last 901.000")):
            unit = synthetic_corner(1120.0)
            find(unit[0], "t_s1").update(series("t_s1", start, times))
            find(unit[0], "s1_t0")["value"] = 1.2 * start
            out = probe.loop_corner(*unit)
            self.assertEqual(out["reenable"]["gating"]["flags_low_at_end"], ["s1"])
            self.assertIn(f"**never**: `s1` low at the end; {text}", self.rendered(out))

    def test_a_missing_extreme_enable_edge_or_start_level_is_refused(self):
        for name, text in (("vhi_1500", "input cycle 1500"), ("vlo_1999", "input cycle 1999"), ("lock_t0", "lock_t0 is missing")):
            unit = synthetic_corner(1120.0)
            find(unit[0], name)["value"] = None
            self.refused(unit, text)
        for times in ([800e-9], [800e-9, 905e-9]):
            unit = synthetic_corner(1120.0)
            find(unit[0], "t_en").update(series("t_en", True, times))
            self.refused(unit, "disable and the re-enable")

    def test_a_pin_that_crosses_before_the_first_sample_keeps_its_recorded_directions(self):
        """Rise at 50 ps, fall at 250 ns, rise at 902 ns, fall at 1120 ns: low at the 1182.05 ns deadline."""
        out = probe.loop_corner(*synthetic_corner(None, lock_ns=[0.05, 250.0, 902.0, 1120.0]))
        a = out["reenable"]["assertion"]
        self.assertFalse(a["lock_high_at_deadline"])
        self.assertEqual(a["verdict"], "absent")
        self.assertEqual([round(t, 6) for t in a["premature_rises_ns"]], [902.0])
        self.assertIn("also premature at 902.000 ns", "\n".join(probe.tables({"loop": [out], "sensor": []})))

    def test_lock_directions_are_checked_against_the_bench_samples(self):
        unit = synthetic_corner(1120.0)
        find(unit[0], "ls_1600")["value"] = 0.0
        self.refused(unit, "sampled low at 1599.050 ns")

    def test_the_end_card_is_checked_at_its_own_time(self):
        for lock_ns, high in (([250, 902, 1120], 1.0), ([250, 902], 0.0)):
            unit = synthetic_corner(None, lock_ns=lock_ns)
            self.assertEqual(find(unit[0], "lock_end")["value"], high)
            find(unit[0], "lock_end")["value"] = 1.0 - high
            self.refused(unit, f"sampled {'low' if high else 'high'} at 1997.000 ns")
        # A crossing between the card and the 2000 ns stop contradicts nothing.
        for lock_ns, high in (([250, 902, 1120, 1998], True), ([250, 902, 1998], False)):
            out = probe.loop_corner(*synthetic_corner(None, lock_ns=lock_ns))
            self.assertEqual((out["bench_grade"]["lock_end"] > 0.5, out["lock_end_high"]), (high, not high))

    def test_a_pin_that_is_high_throughout_is_not_demonstrated(self):
        out = probe.loop_corner(*synthetic_corner(None, lock_start=True, lock_ns=[]))
        re = out["reenable"]
        self.assertEqual(re["assertion"]["verdict"], "not demonstrated")
        self.assertIsNone(re["assertion"]["lock_rise_ns"])
        self.assertAlmostEqual(re["gating"]["good_last_rise_ns"], 1151.0)
        self.assertIsNone(re["gating"]["good_to_lock_ns"])
        self.assertEqual(out["acquisition"]["assertion"]["verdict"], "not demonstrated")
        self.assertIn("not demonstrated: LOCK was already high", "\n".join(probe.tables({"loop": [out], "sensor": []})))

    def test_a_rise_before_the_first_window_ends_is_premature(self):
        """The first qualifying window ends at T8 edge 154, 154.05 ns."""
        for rise, verdict in ((100.0, "premature"), (154.0, "premature"), (154.1, "on time")):
            out = probe.loop_corner(*synthetic_corner(None, lock_ns=[rise, 902.0, 1120.0]))
            self.assertEqual(out["acquisition"]["assertion"]["verdict"], verdict, rise)
            self.assertEqual(out["reenable"]["assertion"]["verdict"], "on time")
        out = probe.loop_corner(*synthetic_corner(None, lock_ns=[250.0, 902.0, 1040.0]))
        self.assertEqual(out["reenable"]["assertion"]["verdict"], "premature")
        self.assertIn("**PREMATURE**: LOCK rises at 1040.000 ns", "\n".join(probe.tables({"loop": [out], "sensor": []})))

    def test_corner_labels_drop_the_start_state_axes(self):
        self.assertEqual(probe.short("mos_ff/Vdd=1.320_vic=-1.000_vtclk=-1.000_vtdis=800.000_vton=-1.000_vtre=900.000V/-40C"),
                         "mos_ff/1.320V/-40C")
        self.assertEqual(probe.short("mos_tt/1.200V/27C"), "mos_tt/1.200V/27C")

    def test_tables_render_for_a_complete_result(self):
        result = {"loop": [probe.loop_corner(*synthetic_corner(1216.0))], "sensor": []}
        text = "\n".join(probe.tables(result))
        self.assertIn("**LATE by 33.950 ns**", text)
        self.assertIn("991-1054", text)


class Made(unittest.TestCase):
    """A request set that `make` wrote into a temporary directory."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.osdi = os.path.join(self.tmp, "osdi")
        os.makedirs(self.osdi)
        for name in probe.OSDI:
            open(os.path.join(self.osdi, name + ".osdi"), "w").close()
        self.out = os.path.join(self.tmp, "run")
        self.assertEqual(self.make(), 0)

    def make(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return probe.main(["make", self.out, "--osdi-dir", self.osdi])

    def load(self, *parts):
        with open(os.path.join(self.out, *parts), encoding="utf-8") as fh:
            return json.load(fh)


class Build(Made):
    def test_loop_request_is_the_reduced_set_on_the_reenable_state_for_2_us(self):
        req = self.load("loop", "requests", "f100.request.json")
        units = req["corners"]["units"]
        self.assertEqual([(u["process"]["name"], u["supply_v"]["Vdd"], u["temperature_c"]) for u in units],
                         [("mos_tt", 1.2, 27), ("mos_ss", 1.08, 125), ("mos_ff", 1.32, -40)])
        self.assertTrue(all(u["supply_v"]["vtdis"] == 800.0 and u["supply_v"]["vtre"] == 900.0 for u in units))
        self.assertEqual(req["analysis"]["args"].split()[1], "2e-06")
        manifest = self.load("loop", "manifest.json")
        self.assertTrue(manifest["stand_in"])
        self.assertEqual(manifest["profile"], "samples")

    def test_loop_request_carries_the_bench_samples_and_the_history_cards(self):
        names = [m["name"] for m in self.load("loop", "requests", "f100.request.json")["measurements"]]
        self.assertEqual(len(names), len(set(names)))
        for name in ("perr", "vcpp", "lock_end", "ls_1024", "t_ref", "t_t8", "t_lock", "t_still", "t_good",
                     "vhi_0001", "vlo_1999", "vsa_0016", "vsal_1984", "lock_t0"):
            self.assertIn(name, names)
        self.assertNotIn("vhi_2000", names)

    def test_vctrl_extrema_cover_the_64_periods_up_to_the_actual_stop(self):
        request = self.load("loop", "requests", "f100.request.json")
        for op in ("min", "max"):
            name = f"vc{op}_stop"
            self.assertEqual(find(request, name)["spice"],
                             f".meas tran {name} {op} v(vc) from=1.936e-06 to=2e-06")

    def test_both_requests_record_the_last_simulated_time(self):
        for parts in (("loop", "requests", "f100.request.json"), ("sensor", "requests", "slew.request.json")):
            self.assertEqual(find(self.load(*parts), "capture_end")["spice"], ".meas tran capture_end max time")

    def test_neither_deck_reaches_the_ngspice_par_limit(self):
        """ngspice aborts a file holding more than 99 par() calls; the first submission of the
        loop request did, with 377."""
        loop = self.load("loop", "requests", "f100.request.json")
        sensor = self.load("sensor", "requests", "slew.request.json")
        self.assertEqual(probe.par_calls(loop), 0)
        self.assertLessEqual(probe.par_calls(sensor), probe.PAR_LIMIT)
        self.assertEqual(probe.par_calls({"measurements": [{"spice": ".meas tran a find par('v(x)-v(y)') at=1n"}] * 100}), 100)

    def test_sensor_taps_are_differences_of_the_four_nodes(self):
        vals = {"vsa_0016": 0.400, "vsb_0016": 0.390, "vsah_0016": 0.404, "vsal_0016": 0.396}
        lag, thh, thl = probe.sensor_taps(vals, 16)
        self.assertAlmostEqual(lag, 0.010)
        self.assertAlmostEqual(thh, 0.004)
        self.assertAlmostEqual(thl, 0.004)
        self.assertIsNone(probe.sensor_taps({"vsa_0016": 0.4}, 16))

    def test_staged_dut_is_the_committed_detector_then_the_loop_and_the_detector_drives_lock_alone(self):
        with open(os.path.join(self.out, "loop", "decks", "dut", "mixed_lock.spice"), encoding="utf-8") as fh:
            staged = fh.read()
        with open(NETLIST, encoding="utf-8") as fh:
            detector = fh.read()
        self.assertTrue(staged.startswith(detector))
        loop = staged[len(detector):]
        drivers = [line for line in loop.splitlines() if not line.startswith("*") and " lock " in f" {line} "]
        self.assertEqual(drivers, [".subckt dll_mixed_loop vdd in en tap0 tap1 tap2 tap3 tap4 tap5 tap6 tap7 tap8 lock vc",
                                   "XLOCK in tap8 vc lock vdd 0 lock_detector"])
        files = [n["file"] for n in self.load("loop", "manifest.json")["dut_netlists"]]
        self.assertEqual(files, ["design/netlist/lock_detector.spice", "sim/lock-assert/dll_mixed_loop.spice"])

    def test_loop_locks_one_period_at_the_sensor_probe_bias(self):
        """The RC stage does not settle in half a period, so its delay in the periodic steady
        state is RC*ln(2H), H = 1/(1 + exp(-T/2RC)). One period needs that to be T/8."""
        with open(os.path.join(BENCH, "dll_mixed_loop.spice"), encoding="utf-8") as fh:
            text = fh.read()
        params = dict(p.split("=") for p in next(l for l in text.splitlines() if l.startswith(".param")).split()[1:])
        sdmin, sdspan = float(params["sdmin"][:-1]) * 1e-12, float(params["sdspan"][:-1]) * 1e-12
        lo, hi = 50e-12, 400e-12
        for _ in range(60):
            rc = (lo + hi) / 2
            if rc * math.log(2 / (1 + math.exp(-T / 2 / rc))) < T / 8:
                lo = rc
            else:
                hi = rc
        frac = 1 - (0.6931 * rc - sdmin) / sdspan
        self.assertAlmostEqual(frac, probe.LOCK_FRAC, places=3)
        self.assertIn("Rpu vc vdd 1g", text)

    def test_sensor_deck_slews_each_copy_from_a_rail_to_the_lock_bias(self):
        with open(os.path.join(self.out, "sensor", "decks", "slew.spice"), encoding="utf-8") as fh:
            deck = fh.read()
        self.assertIn("Vf_fast f_fast 0 PWL(0 1 300n 1 301n 0.6235 1800n 0.6235)", deck)
        self.assertIn("Vf_low f_low 0 PWL(0 0 300n 0 301n 0.6235 1800n 0.6235)", deck)
        self.assertIn("Vf_hold f_hold 0 PWL(0 0.6235 1800n 0.6235)", deck)
        with open(NETLIST, encoding="utf-8") as fh:
            body = deck[len(fh.read()):]
        self.assertEqual(body.count(" vmov_cmp\n"), len(probe.SENSOR_CASES))
        req = self.load("sensor", "requests", "slew.request.json")
        self.assertEqual(len(req["corners"]["units"]), 3)

    def test_make_refuses_an_existing_directory(self):
        self.assertEqual(self.make(), 2)


def sensor_unit(unit):
    """One sensor corner. STILL drops at 302 ns or starts low, then rises at 600 ns."""
    vdd = unit["supply_v"]["Vdd"]
    meas = []
    for name, start, slew in probe.SENSOR_CASES:
        low_first = name == "low"
        times = [] if slew is None else [600e-9] if low_first else [302e-9, 600e-9]
        vals = {f"still_{name}_pre": 0.0 if low_first else vdd, f"still_{name}_end": vdd,
                f"vc_{name}_pre": start * vdd, f"vc_{name}_end": probe.LOCK_FRAC * vdd}
        vals.update({f"{q}_{name}_{tag}": 0.004 for q in ("lag", "thh", "thl") for tag in ("pre", "end")})
        if name in probe.LADDER_CASES:
            vals.update({f"lag_{name}_p{d:03d}": 0.01 for d in probe.LADDER_NS})
        meas += [series(f"t_still_{name}", not low_first, times, vdd), series(f"t_good_{name}", not low_first, times, vdd)]
        meas += [{"name": k, "value": v} for k, v in vals.items()]
    meas.append({"name": "capture_end", "value": probe.SENSOR_STOP})
    return dict(unit, corner_id=unit["process"]["name"], process=unit["process"]["name"], measurements=meas)


class SensorEvaluation(unittest.TestCase):
    def setUp(self):
        self.corner = sensor_unit({"supply_v": {"Vdd": 1.2}, "process": {"name": "mos_tt"}})

    def test_settling_crossing_after_the_pre_sample_sets_the_start_level(self):
        find(self.corner, "t_still_low").update(series("t_still_low", False, [299.5e-9]))
        low = probe.sensor_corner(self.corner)["cases"]["low"]
        self.assertEqual(low["still_before_slew"], "high")
        self.assertEqual(low["class"], "no drop")

    def test_last_nanosecond_rise_recovers_after_a_low_sample(self):
        find(self.corner, "still_fast_end")["value"] = 0
        find(self.corner, "t_still_fast")["crossings"]["times"][-1] = 1799.5e-9
        fast = probe.sensor_corner(self.corner)["cases"]["fast"]
        self.assertEqual(fast["class"], "recovered")
        self.assertEqual(fast["still_at_end"], "high")
        self.assertAlmostEqual(fast["recovery_after_slew_end_ns"], 1498.5)
        self.assertNotIn("recovery_bound_ns", fast)

    def test_last_nanosecond_fall_cancels_recovery(self):
        find(self.corner, "t_still_fast").update(series("t_still_fast", True, [302e-9, 600e-9, 1799.5e-9]))
        fast = probe.sensor_corner(self.corner)["cases"]["fast"]
        self.assertEqual(fast["class"], "no recovery")
        self.assertEqual(fast["still_at_end"], "low")
        self.assertAlmostEqual(fast["recovery_bound_ns"], 1499)

    def test_the_1799_ns_sample_must_still_agree_with_the_history(self):
        find(self.corner, "still_fast_end")["value"] = 0
        with self.assertRaisesRegex(probe.ProbeError, "sampled low at 1799"):
            probe.sensor_corner(self.corner)

    def test_a_crossing_after_the_capture_cannot_supply_recovery(self):
        find(self.corner, "still_fast_end")["value"] = 0
        find(self.corner, "t_still_fast")["crossings"]["times"][-1] = 1800.1e-9
        with self.assertRaisesRegex(probe.ProbeError, "outside"):
            probe.sensor_corner(self.corner)


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


class Identity(Made):
    """`evaluate` grades an envelope only against the decks, DUT and corners it simulated."""

    def setUp(self):
        super().setUp()
        self.deck = os.path.join(self.out, "loop", "decks", "tb_f100.spice")
        self.dut = os.path.join(self.out, "loop", "decks", "dut", "mixed_lock.spice")
        self.slew = os.path.join(self.out, "sensor", "decks", "slew.spice")
        loop = []
        req = self.load("loop", "requests", "f100.request.json")
        for u in req["corners"]["units"]:
            corner = synthetic_corner(1120.0, vdd=u["supply_v"]["Vdd"])[0]
            # Fill out the unused intermediate dllbench cards for a complete envelope.
            present = set(probe.evidence.mvals(corner))
            corner["measurements"].extend({"name": m["name"], "value": 0.0}
                                          for m in req["measurements"] if m["name"] not in present)
            loop.append(dict(corner, process=u["process"]["name"],
                             supply_v=u["supply_v"], temperature_c=u["temperature_c"]))
        runner = [{"sha256": "0" * 64}, {"sha256": sha(self.dut)}]   # the worker rewrites the deck's include line
        self.env = {"corners": loop, "environment": {
            "netlist_sha256": sha(self.deck), "netlist_closure": [{"sha256": sha(self.deck)}, {"sha256": sha(self.dut)}],
            "remote": {"fleet": [{"job_id": "j", "runner_netlist_closure": runner}]}}}
        units = self.load("sensor", "requests", "slew.request.json")["corners"]["units"]
        self.senv = {"corners": [sensor_unit(u) for u in units], "environment": {
            "netlist_sha256": sha(self.slew), "netlist_closure": [{"sha256": sha(self.slew)}],
            "remote": {"job_id": "s", "runner_netlist_closure": [{"sha256": sha(self.slew)}]}}}
        for env in (self.env, self.senv):
            env.update(status="pass", corner_count=3, passed=3, failed=0, errored=0, inconclusive=0)
            for corner in env["corners"]:
                corner["corner_id"] = probe.evidence.pvt_id(corner)
                corner["status"] = "pass"
                for m in corner["measurements"]:
                    m["status"] = "pass"

    def evaluate(self):
        """(exit code, stderr) of an evaluation of the two envelopes as they stand."""
        for env, parts in ((self.env, ("loop", "f100.envelope.json")), (self.senv, ("sensor", "slew.envelope.json"))):
            with open(os.path.join(self.out, *parts), "w", encoding="utf-8") as fh:
                json.dump(env, fh)
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = probe.main(["evaluate", self.out])
        return code, err.getvalue()

    def refused(self, text):
        code, err = self.evaluate()
        self.assertEqual(code, 2)
        self.assertIn(text, err)
        self.assertFalse(os.path.exists(os.path.join(self.out, "timings.json")))

    def change_detector(self, *paths, manifest=True):
        """Rebuild the named files, and the manifest, as `make` would on another detector export."""
        with open(NETLIST, "rb") as fh:
            old = fh.read()
        new = b"* another export\n" + old
        for path in paths:
            with open(path, "rb") as fh:
                data = fh.read()
            with open(path, "wb") as fh:
                fh.write(new + data[len(old):])
        if manifest:
            named = self.load("loop", "manifest.json")
            named["dut_netlists"][0]["sha256"] = hashlib.sha256(new).hexdigest()
            with open(os.path.join(self.out, "loop", "manifest.json"), "w", encoding="utf-8") as fh:
                json.dump(named, fh)

    def test_matching_envelopes_are_graded_whatever_the_checkout_holds(self):
        with mock.patch.object(probe, "DETECTOR", os.path.join(self.tmp, "gone", "lock_detector.spice")), \
                mock.patch.object(probe, "DUT", "gone"), mock.patch.object(probe, "CORNERS", "gone"):
            self.assertEqual(self.evaluate(), (0, ""))

    def test_unusable_results_and_fault_diagnostics_are_refused(self):
        self.senv["status"] = "inconclusive"
        self.refused("sensor/slew: status=inconclusive")
        self.senv["status"] = "pass"
        corner = self.senv["corners"][0]
        corner["status"] = "inconclusive"
        self.refused("mos_tt/1.200V/27C: status=inconclusive")
        corner["status"] = "pass"
        self.env["corners"][1]["diagnostics"] = [{"severity": "error", "message": "solver failed"}]
        self.refused("solver failed")

    def test_an_engine_failure_is_refused_whatever_the_corner_reports(self):
        for env, name in ((self.env, "loop/f100"), (self.senv, "sensor/slew")):
            corner = env["corners"][0]
            corner["engine_exit_code"] = 1
            self.refused(f"{name} {corner['corner_id']}: engine_exit_code=1")
            corner["engine_exit_code"] = 0
            corner["engine_killed_by_signal"] = 9
            self.refused(f"{name} {corner['corner_id']}: killed by signal 9")
            corner["engine_killed_by_signal"] = None
        self.assertEqual(self.evaluate(), (0, ""))

    def test_an_end_sample_that_contradicts_the_crossings_is_refused(self):
        find(self.env["corners"][0], "lock_end")["value"] = 0.0
        self.refused("sampled low at 1997.000 ns")

    def test_a_contradictory_t8_arrival_cannot_postpone_qualification(self):
        corner = self.env["corners"][0]
        find(corner, "t_t8")["crossings"]["times"][1023] = 1.02409e-6
        self.refused("ds_1024")

    def test_a_contradictory_voltage_cannot_change_the_row_12_rule(self):
        ff = self.env["corners"][2]
        # With LOCK low throughout, a spurious row 8 failure would excuse the missing assertion.
        find(ff, "t_lock").update(series("t_lock", False, [], ff["supply_v"]["Vdd"]))
        for m in ff["measurements"]:
            if m["name"].startswith("ls_") or m["name"] == "lock_end":
                m["value"] = 0
        for name, voltage in (("vhi_1980", 0.84), ("vlo_1934", 0.70), ("vhi_1999", 0.76),
                              ("vcpp", 0.01), ("rail_lo", 0.05), ("rail_hi", 0.05)):
            with self.subTest(name=name):
                card = find(ff, name)
                saved, card["value"] = card["value"], voltage
                self.refused(name)
                card["value"] = saved
        self.assertEqual(self.evaluate(), (0, ""))
        self.assertEqual(self.load("timings.json")["loop"][2]["reenable"]["assertion"]["verdict"], "absent")

    def test_a_new_capture_without_stop_extrema_cannot_grade(self):
        path = os.path.join(self.out, "loop", "requests", "f100.request.json")
        request = probe.evidence.load(path)
        for obj in [request, *self.env["corners"]]:
            obj["measurements"] = [m for m in obj["measurements"] if not m["name"].endswith("_stop")]
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(request, fh)
        self.refused("stop")

    def test_stop_cards_must_measure_to_the_stop(self):
        path = os.path.join(self.out, "loop", "requests", "f100.request.json")
        request = probe.evidence.load(path)
        card = find(request, "vcmax_stop")
        card["spice"] = card["spice"].replace("to=2e-06", "to=1.999e-06")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(request, fh)
        self.refused("vcmax_stop")

    LOOP_REQUEST = ("loop", "requests", "f100.request.json")
    SENSOR_REQUEST = ("sensor", "requests", "slew.request.json")

    def edit_request(self, parts, edit):
        """Apply `edit(request)` to a saved request; returns the request as it was."""
        path = os.path.join(self.out, *parts)
        saved = self.load(*parts)
        request = self.load(*parts)
        edit(request)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(request, fh)
        return saved

    def test_correct_section_names_in_another_mos_library_are_refused(self):
        def change_library(request):
            request["models"]["lib"] = "libs.tech/ngspice/models/cornerMOShv.lib"

        self.edit_request(self.SENSOR_REQUEST, change_library)
        self.refused("sensor/slew: expected the SG13G2 LV MOS library")

    def test_a_request_for_a_shorter_run_is_refused(self):
        """At 1999.1 ns every REF edge and owed T8 arrival is in, so the crossings cannot show the cut."""
        def analysis(args, kind="tran"):
            return lambda request: request.update(analysis={"kind": kind, "args": args})

        for parts, name, cases in (
                (self.LOOP_REQUEST, "loop/f100", ("5e-12 1.9991e-6 0 1e-11", "5e-12 2e-06 1e-09 1e-11", "5e-12")),
                (self.SENSOR_REQUEST, "sensor/slew", ("50p 1799.1n 0 100p", "50p 1800n 10n 100p"))):
            for args in cases:
                with self.subTest(name=name, args=args):
                    saved = self.edit_request(parts, analysis(args))
                    self.refused(f"{name}: the requested analysis")
                    self.edit_request(parts, lambda request: request.update(saved))
        self.assertEqual(self.evaluate(), (0, ""))

    def test_a_capture_that_ended_before_its_requested_stop_is_refused(self):
        for env, name, end in ((self.env, "loop/f100", 1.9991e-6), (self.senv, "sensor/slew", 1.7991e-6)):
            for corner in env["corners"]:
                with self.subTest(corner=corner["corner_id"]):
                    card = find(corner, "capture_end")
                    saved, card["value"] = card["value"], end
                    self.refused(f"{name} {corner['corner_id']}: incomplete capture")
                    card["value"] = saved
        self.assertEqual(self.evaluate(), (0, ""))

    def test_a_new_capture_must_measure_its_end(self):
        for parts, env in ((self.LOOP_REQUEST, self.env), (self.SENSOR_REQUEST, self.senv)):
            with self.subTest(parts[0]):
                def weaken(request):
                    find(request, "capture_end")["spice"] = ".meas tran capture_end param='2e-6'"

                def drop(obj):
                    obj["measurements"] = [m for m in obj["measurements"] if m["name"] != "capture_end"]

                saved = self.edit_request(parts, weaken)
                self.refused("capture_end")
                corners = [list(corner["measurements"]) for corner in env["corners"]]
                self.edit_request(parts, lambda request: (request.update(saved), drop(request)))
                for corner in env["corners"]:
                    drop(corner)
                self.refused("capture_end")
                self.edit_request(parts, lambda request: request.update(saved))
                for corner, measurements in zip(env["corners"], corners):
                    corner["measurements"] = measurements
        self.assertEqual(self.evaluate(), (0, ""))

    def sampled_case(self, te_976, digits=None):
        """LOCK rises at 1110 ns at tt, after the sample due at edge 1104, with REF edge 976 at `te_976`."""
        req = self.load("loop", "manifest.json")["requests"][0]
        for i, corner in enumerate(self.env["corners"]):
            if i == 0:
                new = {m["name"]: m for m in synthetic_corner(1110)[0]["measurements"]}
                for m in corner["measurements"]:
                    m.update(new.get(m["name"], {}))
                find(corner, "t_ref")["crossings"]["times"][975] = te_976
                refresh_delays(corner, req["window"]["j_end"])
            for axis, seen in req["states"][0]["ic"].items():
                find(corner, "ic_seen" if axis == "vic" else f"{axis}_seen")["value"] = seen
            if digits:
                for m in corner["measurements"]:
                    if "crossings" not in m:
                        m["value"] = float(f"{m['value']:.{digits}g}")

    def grade(self):
        """(exit status, record) of `dllbench.py grade` on the loop envelope that `evaluate` read."""
        loop = os.path.join(self.out, "loop")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            status = probe.dllbench.grade(BENCH, loop)
        with open(os.path.join(loop, "record.md"), encoding="utf-8") as fh:
            return status, fh.read()

    def test_both_commands_grade_the_same_sample(self):
        for digits in (None, 6):
            with self.subTest(digits=digits):
                self.sampled_case(9.750501e-7, digits)
                self.assertEqual(self.evaluate(), (0, ""))
                os.rename(os.path.join(self.out, "timings.json"), os.path.join(self.out, f"timings-{digits}.json"))
                tt, *rest = [c["bench_grade"] for c in self.load(f"timings-{digits}.json")["loop"]]
                self.assertEqual((tt["sample_edge"], tt["sample_lock"], tt["lock_latency_ok"]), (1104, 0.0, False))
                status, text = self.grade()
                self.assertEqual(status, 6, text)
                failing = 1 + sum(not c["lock_latency_ok"] for c in rest)
                self.assertIn(f"{failing} corner(s) with the wrong LOCK timing", text)

    def test_both_commands_refuse_a_ref_time_that_is_not_its_edge(self):
        for digits in (None, 6):
            with self.subTest(digits=digits):
                self.sampled_case(9.750506e-7, digits)
                self.refused("te_976")
                status, text = self.grade()
                self.assertEqual(status, 1, text)
                self.assertIn("te_976", text)

    def test_each_scalar_time_and_delay_must_match_its_own_crossings(self):
        corner = self.env["corners"][0]
        for name in ("tclk_edge", "te_1072", "ds_16", "d8_01", "d8_64", "perr"):
            with self.subTest(name=name):
                card = find(corner, name)
                saved = card["value"]
                card["value"] += 0.03 if name == "perr" else 10e-12
                self.refused(name)
                card["value"] = saved

    def test_swapped_corner_ids_are_refused_in_both_envelopes(self):
        for env in (self.env, self.senv):
            tt, ss, _ = env["corners"]
            tt["corner_id"], ss["corner_id"] = ss["corner_id"], tt["corner_id"]
            self.refused("corner ID")
            tt["corner_id"], ss["corner_id"] = ss["corner_id"], tt["corner_id"]

    def test_a_limit_miss_is_a_result(self):
        self.env.update(status="fail", failed=1, passed=2)
        corner = self.env["corners"][0]
        corner["status"] = "fail"
        j = self.load("loop", "manifest.json")["requests"][0]["window"]["j_end"]
        find(corner, "t_t8")["crossings"]["times"][j - 1] = probe.edge(j) + 1.03 * T
        refresh_delays(corner, j)
        find(corner, "perr")["status"] = "fail"
        self.assertEqual(self.evaluate(), (0, ""))
        self.assertFalse(self.load("timings.json")["loop"][0]["bench_grade"]["row8_pass"])

    def test_a_failed_observation_is_not_a_limit_miss(self):
        self.senv.update(status="fail", failed=1, passed=2)
        corner = self.senv["corners"][0]
        corner["status"] = "fail"
        find(corner, "still_fast_end")["status"] = "fail"
        self.refused("still_fast_end")

    def test_incomplete_or_duplicate_measurements_cannot_grade(self):
        cards = self.senv["corners"][0]["measurements"]
        card = cards.pop()
        self.refused("measurement names disagree")
        cards.extend([card, card])
        self.refused("duplicate measurement")

    def test_crossings_must_be_at_half_of_the_actual_supply(self):
        for env, i, name, level in ((self.env, 0, "t_lock", 0.30), (self.senv, 2, "t_still_fast", 0.60)):
            corner = env["corners"][i]
            cross = find(corner, name)["crossings"]
            cross["level"] = level
            self.refused("VDD/2")
            cross["level"] = corner["supply_v"]["Vdd"] / 2

    def test_recorded_counts_must_match_both_crossing_lists(self):
        still = find(self.senv["corners"][0], "t_still_fast")
        self.assertEqual(still["value"], 2)
        still["crossings"].update(times=[], edges=[])
        self.refused("t_still_fast")
        still.update(series("t_still_fast", True, [302e-9, 600e-9]))
        lock = find(self.env["corners"][0], "t_lock")
        for count in (None, 2, 4):
            lock["value"] = count
            self.refused("t_lock")
        lock["value"] = 3
        lock["crossings"]["edges"].pop()
        self.refused("t_lock")

    def test_concurrent_output_is_preserved(self):
        load = probe._load_run

        def create_during_evaluation(out):
            run = load(out)
            with open(os.path.join(out, "timings.json"), "x", encoding="utf-8") as fh:
                json.dump("other result", fh)
            return run

        with mock.patch.object(probe, "_load_run", side_effect=create_during_evaluation):
            self.assertEqual(self.evaluate()[0], 2)
        self.assertEqual(self.load("timings.json"), "other result")

    def test_envelopes_of_another_detector_are_refused(self):
        self.change_detector(self.dut, self.slew)
        self.refused("loop/f100: the envelope's netlist closure")

    def test_a_manifest_that_names_another_detector_is_refused(self):
        self.change_detector()
        self.refused("does not contain design/netlist/lock_detector.spice")

    def test_a_sensor_run_of_another_detector_is_refused(self):
        self.change_detector(self.slew, manifest=False)
        self.refused("sensor/slew: the envelope did not simulate the archived deck")
        self.senv["environment"] = {"netlist_sha256": sha(self.slew), "netlist_closure": [{"sha256": sha(self.slew)}]}
        self.refused("does not carry the loop's detector")

    def test_a_worker_that_ran_another_netlist_is_refused(self):
        self.env["environment"]["remote"]["fleet"][0]["runner_netlist_closure"] = [{"sha256": "0" * 64}]
        self.refused("fleet job j did not run the archived netlist")

    def resume(self, *lost):
        """Record the loop as a run completed with --resume: one job harvested, one launched by the resuming run."""
        sim = self.env["environment"]
        sim["resume"] = {"resumed_corners": 2, "checkpoint_retained": False}
        worker = sim["remote"]["fleet"][0]
        sim["remote"]["fleet"] = [dict(worker, resumed=True), *lost, dict(worker, job_id="k", resumed=False)]

    def test_a_run_completed_with_resume_is_graded(self):
        # The probe reads the envelopes alone, so where klt collected a resumed shard does not concern it.
        self.resume()
        self.assertEqual(self.evaluate(), (0, ""))

    def test_a_resumed_worker_that_ran_another_netlist_is_refused(self):
        self.resume(None)
        self.env["environment"]["remote"]["fleet"][-1]["runner_netlist_closure"] = [{"sha256": "0" * 64}]
        self.refused("fleet job k did not run the archived netlist")

    def test_a_lost_shard_is_refused_by_its_error_corner_not_by_a_traceback(self):
        # klt keeps a null fleet[] slot for a lost shard and reports each of its units as an error corner.
        self.resume(None)
        corner = self.env["corners"][1]
        kept = dict(corner)
        corner.update(status="error", diagnostics=[{"severity": "error", "code": "lost_shard", "message": "shard lost: no capacity"}])
        self.env.update(status="error", passed=2, errored=1)
        self.refused("shard lost: no capacity")
        # The slot alone records nothing that was graded.
        corner.clear()
        corner.update(kept)
        self.env.update(status="pass", passed=3, errored=0)
        self.assertEqual(self.evaluate(), (0, ""))

    def test_each_requested_corner_must_appear_exactly_once(self):
        for env in (self.env, self.senv):
            kept = env["corners"]
            for corners in (kept[:2], kept[:2] + kept[:1], kept + kept[:1]):
                env["corners"] = corners
                self.refused("exactly once")
            env["corners"] = kept


class Archive(unittest.TestCase):
    def test_the_archived_run_still_grades_to_its_archived_timings(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst = os.path.join(tmp, "replay.json")
            with contextlib.redirect_stdout(io.StringIO()) as text, contextlib.redirect_stderr(io.StringIO()) as warning:
                self.assertEqual(probe.main(["evaluate", ARCHIVE, "--output", dst]), 0)
            self.assertIn("950 ps before the stop", warning.getvalue())
            self.assertEqual(sha(dst), sha(os.path.join(ARCHIVE, "timings-r2.json")))
        with open(os.path.join(ARCHIVE, "record.md"), encoding="utf-8") as fh:
            self.assertIn(text.getvalue().strip(), fh.read())

    def test_the_regrade_differs_from_the_first_grade_in_the_release_fields_alone(self):
        first, regrade = (probe.evidence.load(os.path.join(ARCHIVE, name)) for name in ("timings.json", "timings-r2.json"))
        due = []
        for old, new in zip(first["loop"], regrade["loop"], strict=True):
            due.append(round(new["reenable"].pop("release_deadline_ns"), 6))
            # The first grade called the re-enable excursion's reference a release deadline.
            old["reenable"]["excursion_reference_ns"] = old["reenable"].pop("release_deadline_ns")
        self.assertEqual(due, [928.05, 929.05, 929.05])
        self.assertEqual(first, regrade)


if __name__ == "__main__":
    unittest.main()
