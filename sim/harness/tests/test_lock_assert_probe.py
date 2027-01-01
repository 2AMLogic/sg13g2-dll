"""The LOCK assertion probe (issue #554) is generated and graded by one tool.

`sim/lock-assert/assert_probe.py` builds the mixed-loop request (a dllbench build on the
behavioural loop around the committed lock detector, plus the history cards the exact
predicate needs) and the sensor-only slew request, and grades the returned envelopes.
The tests pin the stimulus, the DUT wiring and the grading on hand-computed cases;
nothing simulates.
"""

import contextlib
import importlib.util
import io
import json
import math
import os
import shutil
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(os.path.dirname(HERE))
BENCH = os.path.join(SIM, "lock-assert")
NETLIST = os.path.join(SIM, "..", "design", "netlist", "lock_detector.spice")

_SPEC = importlib.util.spec_from_file_location("lock_assert_probe", os.path.join(BENCH, "assert_probe.py"))
probe = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(probe)

T = probe.PERIOD


def trace(n, bad_delay=(), step_at=None, step_v=0.0):
    """Ideal edges 1..n at one period, with `bad_delay` edges 100 ps late and VCTRL stepping
    by `step_v` inside cycle `step_at`."""
    delays = {j: T + (100e-12 if j in bad_delay else 0.0) for j in range(1, n + 1)}
    vhi, vlo = {}, {}
    for k in range(1, n + 1):
        before = 0.8 if step_at is None or k <= step_at else 0.8 + step_v
        after = 0.8 if step_at is None or k < step_at else 0.8 + step_v
        vhi[k], vlo[k] = max(before, after), min(before, after)
    return delays, vhi, vlo


class Predicate(unittest.TestCase):
    def test_window_needs_64_cycles_of_history(self):
        win = probe.windows(*trace(200))
        self.assertEqual(min(win), 64)
        self.assertTrue(all(ok for ok, _, _ in win.values()))

    def test_one_late_edge_breaks_exactly_the_64_windows_that_contain_it(self):
        win = probe.windows(*trace(300, bad_delay={150}))
        false = [j for j in sorted(win) if not win[j][0]]
        self.assertEqual(false, list(range(150, 214)))

    def test_span_limit_is_exclusive_at_5_mV(self):
        ok, _, span = probe.predicate(*trace(200, step_at=120, step_v=5e-3), 150)
        self.assertAlmostEqual(span, 5e-3)
        self.assertFalse(ok)
        ok, _, _ = probe.predicate(*trace(200, step_at=120, step_v=4.9e-3), 150)
        self.assertTrue(ok)

    def test_first_sustained_window_is_after_the_last_false_one(self):
        win = probe.windows(*trace(400, bad_delay={150, 230}))
        # windows 214..229 hold between the two breaks but do not persist
        self.assertTrue(win[220][0])
        self.assertEqual(probe.first_sustained(win, 151, 400), 294)
        self.assertIsNone(probe.first_sustained(probe.windows(*trace(400, bad_delay={399})), 151, 400))


class Assertion(unittest.TestCase):
    def grade(self, events, start_high=False, stop=2000e-9):
        return probe.assertion(start_high, events, 1000e-9, 1064e-9, 1192e-9, stop)

    def test_rise_inside_the_deadline_is_on_time_with_its_margin(self):
        a = self.grade([(950e-9, "fall"), (1150e-9, "rise")], start_high=True)
        self.assertEqual(a["verdict"], "on time")
        self.assertAlmostEqual(a["margin_ns"], 42.0)

    def test_rise_after_the_deadline_is_late_by_the_difference(self):
        a = self.grade([(950e-9, "fall"), (1240e-9, "rise")], start_high=True)
        self.assertEqual(a["verdict"], "late")
        self.assertAlmostEqual(a["late_by_ns"], 48.0)

    def test_low_through_the_end_of_the_run_is_absent(self):
        a = self.grade([(950e-9, "fall")], start_high=True)
        self.assertEqual(a["verdict"], "absent")
        self.assertFalse(a["lock_high_at_deadline"])

    def test_a_level_that_was_already_high_demonstrates_nothing(self):
        for events, start in (([], True), ([(400e-9, "rise")], False)):
            a = self.grade(events, start_high=start)
            self.assertEqual(a["verdict"], "not demonstrated")

    def test_a_run_that_stops_before_the_deadline_is_inconclusive(self):
        a = self.grade([(950e-9, "fall")], start_high=True, stop=1190e-9)
        self.assertEqual(a["verdict"], "inconclusive")


class Levels(unittest.TestCase):
    def test_events_and_levels_follow_the_start_level(self):
        times = [10e-9, 30e-9, 50e-9]
        self.assertEqual([k for _, k in probe.events(True, times)], ["fall", "rise", "fall"])
        self.assertTrue(probe.level_at(True, times, 40e-9))
        self.assertFalse(probe.level_at(True, times, 60e-9))

    def test_sustained_rise_needs_a_high_end_and_a_final_rise(self):
        evs = probe.events(True, [10e-9, 30e-9])
        self.assertEqual(probe.sustained_rise(evs, True), 30e-9)
        self.assertIsNone(probe.sustained_rise(probe.events(True, [10e-9]), False))
        self.assertIsNone(probe.sustained_rise([], True))


def synthetic_corner(lock_rise_ns, vdd=1.2, final=0.748, lock_start=0.0):
    """One envelope corner of a 2 us re-enable run with a known answer.

    VCTRL starts at VDD and approaches `final` with a 20 ns time constant, is held through the
    disable (800-900 ns), is reset to VDD at the re-enable and approaches `final` again. The T8
    delay is one period plus 1 ps per mV of VCTRL above `final`. LOCK rises at 250 ns, falls at
    902 ns and rises again at `lock_rise_ns` (None: never)."""
    n = 2000

    def vc(t):
        t0 = 900e-9 if t >= 900e-9 else 0.0
        return final + (vdd - final) * math.exp(-(t - t0) / 20e-9)

    t_ref = [probe.edge(k) for k in range(1, n + 1)]
    t_t8 = [t_ref[k - 1] + T - 1e-12 * (vc(t_ref[k - 1]) - final) * 1e3 for k in range(1, n)]
    meas = [
        {"name": "t_ref", "crossings": {"times": t_ref, "truncated": False}},
        {"name": "t_t8", "crossings": {"times": t_t8, "truncated": False}},
        {"name": "t_en", "crossings": {"times": [800e-9, 900e-9], "truncated": False}},
        {"name": "t_lock", "crossings": {"times": [250e-9, 902e-9] + ([lock_rise_ns * 1e-9] if lock_rise_ns else []),
                                         "truncated": False}},
        {"name": "t_still", "crossings": {"times": [2e-9, 180e-9, 901e-9, 1150e-9], "truncated": False}},
        {"name": "t_good", "crossings": {"times": [2e-9, 181e-9, 901e-9, 1151e-9], "truncated": False}},
        {"name": "t_s1", "crossings": {"times": [901e-9, 905e-9], "truncated": False}},
        {"name": "t_s2n", "crossings": {"times": [901e-9, 960e-9], "truncated": False}},
        {"name": "t_to", "crossings": {"times": [245e-9, 1215e-9], "truncated": False}},
    ]
    vals = {"lock_t0": lock_start, "still_t0": vdd, "good_t0": vdd, "s1_t0": vdd, "s2n_t0": vdd}
    for k in range(1, n):
        a, b = vc(probe.edge(k)), vc(probe.edge(k + 1))
        if probe.edge(k) < 900e-9 <= probe.edge(k + 1):
            a = vdd
        vals[f"vhi_{k:04d}"], vals[f"vlo_{k:04d}"] = max(a, b), min(a, b)
    for k in range(16, n, 16):
        vals.update({f"vsa_{k:04d}": 0.4, f"vsb_{k:04d}": 0.4, f"vsah_{k:04d}": 0.404, f"vsal_{k:04d}": 0.396})
    j_end = 1998
    for j in range(16, j_end + 1, 16):
        vals[f"te_{j}"], vals[f"ds_{j}"] = t_ref[j - 1], t_t8[j - 1] - t_ref[j - 1]
        lock = probe.level_at(lock_start > vdd / 2, meas[3]["crossings"]["times"], t_ref[j - 1])
        vals[f"ls_{j}"] = 1.0 if lock else 0.0
    vals.update(perr=0.0, vcpp=0.0, d8_64=T, rail_hi=vdd - final, rail_lo=final,
                lock_end=1.0 if lock_rise_ns else 0.0)
    meas += [{"name": k, "value": v} for k, v in vals.items()]
    axes = {"vic": -1.0, "vton": -1.0, "vtdis": 800.0, "vtre": 900.0, "vtclk": -1.0}
    corner = {"corner_id": "synthetic", "supply_v": dict(axes, Vdd=vdd), "measurements": meas}
    req = {"period_s": T, "window": {"j_end": j_end}, "states": [{"name": "s5c_reenable", "ic": axes, "ref_ns": 900.0}]}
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

    def test_a_phase_flag_that_never_settles_is_reported_as_never(self):
        corner, req, manifest = synthetic_corner(None)
        for m in corner["measurements"]:
            if m["name"] == "t_s2n":      # one pulse per cycle to the end of the run
                m["crossings"]["times"] = [901e-9] + [t for k in range(905, 2000) for t in (k * 1e-9 + 0.22e-9, k * 1e-9 + 0.35e-9)]
        gate = probe.loop_corner(corner, req, manifest)["reenable"]["gating"]
        self.assertIsNone(gate["phase_flags_true_ns"])
        self.assertEqual(gate["flags_low_at_end"], ["s2n"])
        self.assertAlmostEqual(gate["last_two_flag_crossings_ns"][1], 1999.35)
        text = "\n".join(probe.tables({"loop": [probe.loop_corner(corner, req, manifest)], "sensor": []}))
        self.assertIn("**never**: `s2_n` low at the end", text)

    def test_corner_labels_drop_the_start_state_axes(self):
        self.assertEqual(probe.short("mos_ff/Vdd=1.320_vic=-1.000_vtclk=-1.000_vtdis=800.000_vton=-1.000_vtre=900.000V/-40C"),
                         "mos_ff/1.320V/-40C")
        self.assertEqual(probe.short("mos_tt/1.200V/27C"), "mos_tt/1.200V/27C")

    def test_tables_render_for_a_complete_result(self):
        result = {"loop": [probe.loop_corner(*synthetic_corner(1216.0))], "sensor": []}
        text = "\n".join(probe.tables(result))
        self.assertIn("**LATE by 33.950 ns**", text)
        self.assertIn("991-1054", text)


class Build(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
