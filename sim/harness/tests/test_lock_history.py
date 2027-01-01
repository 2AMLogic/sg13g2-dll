"""Row 8 must trace physical launches and row 12 must see every LOCK interval."""

import gzip
import json
import math
import sys
import tempfile
import unittest
from bisect import bisect_left
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dllbench
import lock_history

SIM = Path(__file__).resolve().parents[2]
# A --resume that harvested ten finished jobs and launched three new ones.
HARVESTED = SIM / "supervisor-smoke/results/20261231T214338Z-taph-100ps-settle/out/settle/report.json"
# Six jobs klt re-attached to: all resumed, all under their job directory.
REATTACHED = SIM / "dll-top-smoke/results/20261230T062000Z-rest-ss-starts/baseline/f100.envelope.json"


def locked_trace(period, stop, axes, steps=80, periods=1):
    """Ideal delay line. Centre REF crossings at the deck's 50 ps offset."""
    step = period / steps
    ticks = range(-steps, round(stop / step) + 1)
    times = [0.0] + [50e-12 + (i - 0.5) * step for i in ticks if 0 < 50e-12 + (i - 0.5) * step < stop]
    times.append(stop)
    first = dllbench.clock_start_s(axes) + 50e-12

    def clock(delay):
        start = first + delay
        return [int(t > start and (t - start) % period < period / 2) for t in times]

    enabled = [t * 1e9 >= axes["vton"] and not axes["vtdis"] <= t * 1e9 < axes["vtre"] for t in times]
    lock = [t >= max(first, axes["vton"] * 1e-9) + 80 * period
            and not (axes["vtdis"] * 1e-9 + 2 * period <= t < axes["vtre"] * 1e-9 + 80 * period)
            for t in times]
    vdd, preset = axes["Vdd"], axes["vic"]
    vc = [vdd * preset if preset >= 0 and t <= 100e-12 else 0.6 for t in times]
    return {"time": times, "v(inn)": clock(0), "v(vc)": vc, "v(lockn)": list(map(int, lock)),
            "v(enn)": list(map(int, enabled)), "v(icseen)": [preset] * len(times),
            "v(vrh)": [vdd - v for v in vc],
            **{f"v(tn{k})": clock(k * periods * period / 8) for k in range(1, 9)}}


def save_artifact(out, req, corner, wave, shard=None):
    process = corner.setdefault("process", "mos_tt")
    temp = corner.setdefault("temperature_c", 27)
    axes = "_".join(f"{k}={v:.3f}" for k, v in sorted(corner["supply_v"].items()))
    corner["corner_id"] = f"{process}/{axes}V/{temp}C"
    directory = corner["corner_id"].replace("/", "_").replace("=", "").replace("-", "n").replace(".", "p")
    path = Path(out, "artifacts", req["tag"], shard or "", directory, "waveform.raw")
    corner["artifacts"] = {"raw": str(path), "deck": str(path.with_name("corner.cir")),
                           "log": str(path.with_name("ngspice.log")),
                           "waveform": str(path.with_name("waveform.raw.json"))}
    if wave is None:  # The paths alone, for a replay that must refuse them unread.
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        print(f"No. Points: {len(wave['time'])}\nVariables:", file=f)
        for i, key in enumerate(wave):
            print(i, key, "time" if i == 0 else "voltage", file=f)
        print("Values:", file=f)
        for i, point in enumerate(zip(*wave.values())):
            print(i, *point, file=f)
    return path


def passing_artifact(out, req, corner):
    wave = locked_trace(req["period_s"], 2e-6, corner["supply_v"], steps=16)
    save_artifact(out, req, corner, wave)
    for m in corner["measurements"]:
        if m["name"] == "tclk_edge":
            m["value"] = dllbench.clock_start_s(corner["supply_v"]) + 50e-12
    corner["measurements"].append({"name": "lock_peak", "value": 1.0})


class LockHistory(unittest.TestCase):
    def setUp(self):
        self.period = 1e-9
        self.stop = 500 * self.period
        self.ic = dllbench.state_axes("s5a_power_up", self.period, {"delay_law": {"min_s": 0, "span_s": 1}})
        self.ic["Vdd"] = 1.2
        self.wave = locked_trace(self.period, self.stop, self.ic)
        self.j_end = dllbench.window_end(self.period, self.stop)
        self.req = {"tag": "f100", "period_s": self.period, "window": {"j_end": self.j_end}}
        self.manifest = {"profile": "predicate", "run_s": self.stop, "tol": 0.02, "tmax_s": 20e-12}
        self.vals = {"tclk_edge": 50e-12, "ic_seen": -1, "lock_peak": 1, "lock_end": 1,
                     "d8_64": self.period, "perr": 0, "vcpp": 0, "rail_hi": 0.6, "rail_lo": 0.6}
        self.corner = {"corner_id": "tt", "supply_v": self.ic,
                       "measurements": [{"name": k, "value": v} for k, v in self.vals.items()]}

    def analyse(self):
        return lock_history.analyse(self.wave, self.corner, self.period, 0.02, self.stop, 20e-12)

    def grade(self):
        return lock_history.check_trace(self.analyse(), self.period)

    def test_limits_hold_whatever_the_rounding(self):
        """5 mV is excluded and 2 % of a period included, on both sides of the representation error."""
        self.assertLess(0.690 - 0.685, 5e-3)
        for low, high, ok in ((0.685, 0.690, False), (0.685, 0.690 - 1e-12, True), (0.6, 0.605, False), (0.748, 0.753, False)):
            self.assertIs(lock_history.ripple(low, high) < lock_history.VC_PP_MAX, ok, (low, high))
        self.assertGreater(abs(1.99903e-6 - 1.99805e-6 - 1e-9), 0.02 * 1e-9)
        for arrival, ok in ((1.99903e-6, True), (1.99907e-6, True), (1.99903e-6 - 1e-18, False), (1.99907e-6 + 1e-18, False)):
            self.assertIs(lock_history.delay_error(1.99805e-6, arrival, 1e-9, 0.02) <= 0.02 * 1e-9, ok, arrival)

    def test_nonfinite_errors_cannot_snap_to_a_passing_limit(self):
        for arrival in (math.inf, -math.inf, math.nan):
            error = lock_history.delay_error(0.0, arrival, 1e-9, 0.02)
            self.assertFalse(error <= 0.02 * 1e-9, arrival)
        self.assertEqual(lock_history.snap(1., 0.02, math.inf), 1.)

    def test_final_predicate_uses_the_same_limits(self):
        """The reported figures agree with the verdict: dllbench compares them with the limits again."""
        n = 100
        ref = [5e-11 + k * 1e-9 for k in range(n)]
        t = [k * 1e-9 for k in range(n + 1)]
        for late, top, ok in ((20e-12, 0.6, True), (20e-12 + 1e-18, 0.6, False), (-20e-12, 0.6, True),
                              (0, 0.690, False), (0, 0.690 - 1e-12, True)):
            arrivals = {r: r + 1e-9 + (late if k == 80 else 0) for k, r in enumerate(ref[:-1])}
            low = 0.685 if top > 0.6 else 0.6
            vc = [top if k == 80 else low for k in range(n + 1)]
            final = lock_history.final_predicate(ref, arrivals, sorted(arrivals.values()), t, vc, 1e-9, 0.02)
            self.assertIs(final["holds"], ok, (late, top))
            self.assertIs(final["perr"] <= 0.02 and final["vctrl_pp_v"] < lock_history.VC_PP_MAX, ok, (late, top))

    def test_timely_acquisition(self):
        self.assertEqual(self.grade(), "pass")

    def replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_artifact(tmp, self.req, self.corner, self.wave)
            return dllbench.history_corner(tmp, self.manifest, self.req, {}, self.corner, self.vals)

    def test_last_partial_cycle_vctrl_step_selects_never_high(self):
        for i, t in enumerate(self.wave["time"]):
            if t > 499.2e-9:
                self.wave["v(vc)"][i] = 0.62
        facts, history = self.replay()
        self.assertFalse(facts["locked"])
        self.assertFalse(facts["row8_pass"])
        self.assertFalse(facts["lock_ok"])
        self.assertIn("LOCK high in failing row-8 run", history)
        self.assertAlmostEqual(self.vals["vcpp"], 0.02)

    def test_later_observed_early_arrival_is_different_from_one_still_in_flight(self):
        self.assertTrue(self.replay()[0]["row8_pass"])
        # The last launch is at 499.05 ns. T7 rises at 499.925 ns.
        for i, t in enumerate(self.wave["time"]):
            if t > 499.95e-9:
                self.wave["v(tn8)"][i] = 1
        facts, history = self.replay()
        self.assertFalse(facts["row8_pass"])
        self.assertIn("LOCK high in failing row-8 run", history)
        self.assertAlmostEqual(self.vals["perr"], 0.1)

    def test_final_mature_launch_missing_after_card_window(self):
        for i, t in enumerate(self.wave["time"]):
            if t > 499e-9:
                self.wave["v(tn8)"][i] = 0
        with tempfile.TemporaryDirectory() as tmp:
            save_artifact(tmp, self.req, self.corner, self.wave)
            status, record = self.grade_record(tmp)
        self.assertEqual(status, 6, record)
        self.assertIn("1 corner(s) failed row 8", record)
        self.assertIn("LOCK high in failing row-8 run", record)

    def test_pin_must_still_be_high_at_stop(self):
        self.wave["v(lockn)"][-1] = 0
        facts, history = self.replay()
        self.assertTrue(facts["row8_pass"])
        self.assertFalse(facts["lock_ok"])
        self.assertNotEqual(history, "pass")

    def test_deadline_boundary(self):
        # The first complete predicate is at 64.050 ns. A step centred
        # exactly on the deadline passes. One sample later is too late.
        for ns, timely in ((192.05, True), (192.0625, False)):
            self.wave["v(lockn)"] = [int(t >= ns * 1e-9) for t in self.wave["time"]]
            self.assertEqual(self.grade() == "pass", timely)

    def test_short_early_pulse_and_high_without_any_rise(self):
        self.wave["v(lockn)"][1] = 1
        self.assertIn("without qualifying history", self.grade())
        self.wave["v(lockn)"] = [1] * len(self.wave["time"])
        self.assertIn("first sample", self.grade())

    def test_qualification_requires_all_64_delays_and_interior_vctrl_extrema(self):
        for i, t in enumerate(self.wave["time"]):
            if 52e-9 < t < 52.1e-9:
                self.wave["v(tn8)"][i] = 0
        self.assertIn("without qualifying history", self.grade())
        self.wave = locked_trace(self.period, self.stop, self.ic)
        self.wave["v(vc)"][bisect_left(self.wave["time"], 52.25e-9)] += 0.0051
        self.assertIn("without qualifying history", self.grade())

    def test_extra_t8_at_startup_cannot_hide_two_periods_until_acquisition(self):
        slow = locked_trace(self.period, self.stop, self.ic, periods=2)
        # An orphan T8 at 1.05 ns makes the ordinal train look perfect.
        # T1..T7 reveal the actual launch. After 250 ns the chain locks.
        cut = bisect_left(self.wave["time"], 250e-9)
        for tap in range(1, 8):
            name = f"v(tn{tap})"
            self.wave[name][:cut] = slow[name][:cut]
        trace = self.analyse()
        self.assertAlmostEqual(trace.last_delay / self.period, 1)
        self.assertGreater(trace.intervals[0][0], 300e-9)
        self.assertIn("without qualifying history", lock_history.check_trace(trace, self.period))

    def test_final_traced_delay_selects_never_high_despite_perfect_ordinals(self):
        slow = locked_trace(self.period, self.stop, self.ic, periods=2)
        slow["v(tn8)"] = self.wave["v(tn8)"]
        with tempfile.TemporaryDirectory() as tmp:
            save_artifact(tmp, self.req, self.corner, slow)
            facts, history = dllbench.history_corner(tmp, self.manifest, self.req, {}, self.corner, self.vals)
        self.assertEqual(facts["delay_periods"], 2)
        self.assertFalse(facts["row8_pass"])
        self.assertFalse(facts["lock_ok"])
        self.assertIn("LOCK high in failing row-8 run", history)

    def grade_record(self, tmp, remote=None):
        self.vals.update({f"{a}_seen": self.ic[a] for a in dllbench.AXES[1:]})
        self.corner["measurements"] = [{"name": k, "value": v} for k, v in self.vals.items()]
        self.req["states"] = [{"name": "s5a_power_up", "ic": self.ic}]
        manifest = dict(self.manifest, bench="false-lock", rows=[1, 2, 8, 12], dut="test",
                        stand_in=True, corners_per_state=1, f0_hz=1e9, requests=[self.req])
        env = {"status": "pass", "passed": 1, "corner_count": 1, "failed": 0, "errored": 0,
               "environment": {"engine": "ngspice", "engine_version": "47", "remote": remote},
               "corners": [self.corner]}
        Path(tmp, "manifest.json").write_text(json.dumps(manifest))
        Path(tmp, "f100.envelope.json").write_text(json.dumps(env))
        return dllbench.grade(None, tmp), Path(tmp, "record.md").read_text()

    def test_extra_startup_rise_cannot_veto_a_real_one_period_lock(self):
        # A T8 pulse before any T7 makes ordinal delay zero forever. Exercise
        # grade(), including the summary, verdict and exit status.
        for i, t in enumerate(self.wave["time"]):
            if 0.2e-9 <= t < 0.4e-9:
                self.wave["v(tn8)"][i] = 1
        self.vals.update(perr=1.0, d8_64=0.0)
        with tempfile.TemporaryDirectory() as tmp:
            save_artifact(tmp, self.req, self.corner, self.wave)
            status, record = self.grade_record(tmp)
        self.assertEqual(status, 0, record)
        self.assertIn("| s5a_power_up | 1000.0 | 1.00 | 0.00 % |", record)
        self.assertIn("rows 1, 2, 8 on this DUT: all corners pass", record)

    def test_ambiguous_and_unattributed_launches_are_insufficient(self):
        tap = self.wave["v(tn4)"]
        i = bisect_left(self.wave["time"], 480.75e-9)
        tap[i] = 0  # Two downstream rises from one T3.
        with self.assertRaisesRegex(ValueError, "ambiguous launch"):
            self.analyse()
        self.wave["v(tn4)"] = [0] * len(tap)  # T8 alone cannot prove attribution.
        with self.assertRaisesRegex(ValueError, "ambiguous launch"):
            self.analyse()

    def test_ambiguous_launch_before_qualification_is_insufficient(self):
        # Two T4 rises from one T3 long before the row-8 window. LOCK waits
        # for the later qualification, so only the ambiguity is at fault.
        self.wave["v(tn4)"][bisect_left(self.wave["time"], 30.75e-9)] = 0
        self.wave["v(lockn)"] = [int(t >= 150e-9) for t in self.wave["time"]]
        trace = self.analyse()
        self.assertTrue(trace.ambiguous)
        self.assertEqual(lock_history.check_trace(replace(trace, ambiguous=False), self.period), "pass")
        self.assertIn("ambiguous launch", lock_history.check_trace(trace, self.period))

    def test_lookback_expires_between_assertion_and_fall(self):
        for i, time in enumerate(self.wave["time"]):
            if 100e-9 < time < 265e-9:
                self.wave["v(vc)"][i] += 0.01 * (i % 2)
        self.assertIn("without qualifying history", self.grade())

    def test_requalification_does_not_cancel_release_on_phase_or_ripple_loss(self):
        for change in ("phase", "ripple"):
            with self.subTest(change=change):
                self.wave = locked_trace(self.period, self.stop, self.ic)
                for i, t in enumerate(self.wave["time"]):
                    if 219.9e-9 < t < 279.9e-9:
                        if change == "phase":
                            self.wave["v(tn8)"][i] = int(0.29 < (t * 1e9) % 1 < 0.79)
                        else:
                            self.wave["v(vc)"][i] += 0.006
                trace = self.analyse()
                self.assertAlmostEqual(trace.intervals[0][2] * 1e9, 220.05)
                self.assertLess(trace.intervals[1][0] * 1e9, 348.05)
                self.assertIn("release deadline 348.050 ns", lock_history.check_trace(trace, self.period))
                # The next qualification already permits high by lookback.
                # The original high must nonetheless have an actual fall.
                for fall, timely in ((348.05, True), (348.0625, False)):
                    self.wave["v(lockn)"] = [int(80e-9 < t and not fall <= t * 1e9 < 370)
                                             for t in self.wave["time"]]
                    self.assertEqual(self.grade() == "pass", timely)

    def test_release_in_the_same_cycle_as_the_loss(self):
        # Last true window at 300.050 ns, VCTRL steps at 300.3 ns, first
        # false window at 301.050 ns. A fall in between is not late or early.
        for i, t in enumerate(self.wave["time"]):
            if t > 300.3e-9:
                self.wave["v(vc)"][i] += 0.006
        for fall, allowed in ((300.6, True), (301.2, True), (299.9, False)):
            with self.subTest(fall=fall):
                self.wave["v(lockn)"] = [int(80e-9 < t and not fall <= t * 1e9 < 380)
                                         for t in self.wave["time"]]
                trace = self.analyse()
                _, last, loss = trace.intervals[0]
                self.assertAlmostEqual(last * 1e9, 300.05)
                self.assertAlmostEqual(loss * 1e9, 301.05)
                verdict = lock_history.check_trace(trace, self.period)
                if allowed:
                    self.assertEqual(verdict, "pass")
                else:
                    self.assertIn("assertion deadline 192.050 ns", verdict)

    def test_no_release_required_if_low_at_loss(self):
        # Brief first qualification, still within the assertion allowance.
        self.wave["v(vc)"][bisect_left(self.wave["time"], 70.25e-9)] += 0.006
        self.wave["v(lockn)"] = [int(t >= 150e-9) for t in self.wave["time"]]
        self.assertEqual(self.grade(), "pass")

    def test_capture_end_is_not_a_falling_edge(self):
        self.wave["v(vc)"][bisect_left(self.wave["time"], 410.25e-9)] += 0.006
        self.assertIn("no observed LOCK fall before capture ended", self.grade())

    def test_last_true_window_sets_lookback_even_before_first_false_plus_128(self):
        # Last true at 200.050 ns, first false at 201.050 ns. Keep VCTRL
        # moving, then settle and assert again after a fresh 64 cycles.
        for i, t in enumerate(self.wave["time"]):
            if 200.275e-9 <= t < 346e-9:
                self.wave["v(vc)"][i] += 0.01 * (i % 2)
            if 201.125e-9 <= t < 430e-9:
                self.wave["v(lockn)"][i] = 0
        self.assertEqual(self.grade(), "pass")
        for i, t in enumerate(self.wave["time"]):
            if 327.8e-9 <= t < 328.05e-9:
                self.wave["v(lockn)"][i] = 1
        self.assertEqual(self.grade(), "pass")  # fall exactly at the last true window + 128 T
        for i, t in enumerate(self.wave["time"]):
            if 328.625e-9 <= t < 328.875e-9:
                self.wave["v(lockn)"][i] = 1
        self.assertIn("without qualifying history", self.grade())

    def test_no_partial_waveform_can_pass(self):
        self.wave["time"] = self.wave["time"][1:]
        with self.assertRaisesRegex(ValueError, "span startup"):
            self.grade()

    def test_gap_cannot_hide_a_startup_pulse_despite_same_peak(self):
        i = bisect_left(self.wave["time"], 20.195e-9)
        self.wave["v(lockn)"][i] = 1
        self.assertIn("without qualifying history", self.grade())
        for vector in self.wave.values():
            del vector[i:i + 6]
        self.assertEqual(max(self.wave["v(lockn)"]), 1)
        with self.assertRaisesRegex(ValueError, "maximum step"):
            self.grade()

    def test_capture_must_match_enable_clock_preset_and_supply(self):
        for change, message in (({"vton": 200}, "enable schedule"), ({"vtdis": 200, "vtre": 300}, "enable schedule"),
                                ({"vtclk": 200}, "REF train"), ({"vic": 0.5}, "VCTRL/VDD"),
                                ({"Vdd": 1.32}, "supply")):
            self.corner["supply_v"] = {**self.ic, **change}
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                self.grade()
        self.corner["supply_v"] = self.ic
        self.wave["v(icseen)"] = [0.5] * len(self.wave["time"])
        with self.assertRaisesRegex(ValueError, "ic_seen"):
            self.grade()

    def test_archive_replays_the_named_corner_and_requires_its_waveform(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = save_artifact(tmp, self.req, self.corner, self.wave)
            archive = raw.with_suffix(".raw.gz")
            archive.write_bytes(gzip.compress(raw.read_bytes()))
            raw.unlink()
            self.corner["artifacts"]["raw"] = str(Path("/previous/checkout") / raw.relative_to(tmp))
            args = (tmp, self.manifest, self.req, {}, self.corner, self.vals)
            self.assertEqual(dllbench.history_corner(*args)[1], "pass")
            archive.unlink()
            self.assertIn("unavailable LOCK history", dllbench.history_corner(*args)[1])

    def test_replay_rejects_substituted_corner_even_when_the_peak_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_artifact(tmp, self.req, self.corner, self.wave)
            args = (tmp, self.manifest, self.req, {}, self.corner, self.vals)
            original = self.corner["artifacts"].copy()
            for change in ({"temperature_c": -40}, {"process": "mos_ss"}):
                other = dict(self.corner, **change)
                save_artifact(tmp, self.req, other, self.wave)
                for fields in (["raw"], ["log"], ["deck"], ["waveform"], list(original)):
                    with self.subTest(change=change, fields=fields):
                        self.corner["artifacts"] = {**original, **{k: other["artifacts"][k] for k in fields}}
                        facts, history = dllbench.history_corner(*args)
                        self.assertIsNone(facts["row8_pass"])
                        self.assertIn("unavailable LOCK history", history)
                self.corner["artifacts"] = original
                # Changing the envelope PVT while retaining the same ID and
                # paths must also be detected.
                with self.assertRaises(ValueError):
                    lock_history.replay(tmp, self.req, dict(self.corner, **change), self.vals, self.manifest)

    def test_replay_binds_to_shard_and_preserves_single_job_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = "klt-sim-123"
            self.corner["job_id"] = job
            save_artifact(tmp, self.req, self.corner, self.wave, shard=job)
            args = (tmp, self.manifest, self.req, {}, self.corner, self.vals)
            worker = {"job_id": job, "corner_ids": [self.corner["corner_id"]]}
            fleet = {"fleet": [None, worker], "job_ids": [job]}
            self.assertEqual(dllbench.history_corner(*args, remote=fleet)[1], "pass")
            self.corner["job_id"] = "klt-sim-wrong"
            self.assertIn("unavailable LOCK history", dllbench.history_corner(*args, remote=fleet)[1])
            del self.corner["job_id"]  # Earlier reports give the mapping only in fleet[].
            status, record = self.grade_record(tmp, remote=fleet)
            self.assertEqual(status, 0, record)
            save_artifact(tmp, self.req, self.corner, self.wave, shard="klt-sim-wrong")
            status, record = self.grade_record(tmp, remote=fleet)
            self.assertEqual(status, 6, record)
            self.assertIn("unavailable LOCK history", record)
            self.corner["job_id"] = job
            self.assertIn("unavailable LOCK history", dllbench.history_corner(*args)[1])
            save_artifact(tmp, self.req, self.corner, self.wave)
            self.assertIn("unavailable LOCK history", dllbench.history_corner(*args, remote=fleet)[1])
            self.assertEqual(dllbench.history_corner(*args, remote=worker)[1], "pass")

    def shard_run(self, tmp, *shards):
        """One locked corner per (job, under its job directory, fleet[] flags) shard of one request."""
        corners, fleet = [], []
        for temp, (job, nested, flags) in zip((27, -40, 125), shards):
            corner = dict(self.corner, temperature_c=temp, job_id=job)
            save_artifact(tmp, self.req, corner, self.wave, shard=job if nested else None)
            corners.append(corner)
            fleet.append({"job_id": job, "corner_ids": [corner["corner_id"]], **flags})
        return corners, {"fleet": fleet, "job_ids": [worker["job_id"] for worker in fleet]}

    def history(self, tmp, corner, remote):
        return dllbench.history_corner(tmp, self.manifest, self.req, {}, corner, dict(self.vals), remote=remote)[1]

    @staticmethod
    def without_corner_ids(remote):
        """Earlier reports name the job on the corner only."""
        return dict(remote, fleet=[{k: v for k, v in worker.items() if k != "corner_ids"} for worker in remote["fleet"]])

    def test_resumed_shards_replay_from_both_layouts_of_one_envelope(self):
        # klt --resume harvests a finished job into the corner directory and
        # re-attaches to a running one under its job directory. A job the
        # resuming run launched itself is not resumed.
        resumed = {"resumed": True}
        with tempfile.TemporaryDirectory() as tmp:
            corners, remote = self.shard_run(
                tmp, ("klt-sim-harvested", False, resumed), ("klt-sim-attached", True, resumed),
                ("klt-sim-launched", True, {"resumed": False}))
            for corner, shard in zip(corners, ((), ("klt-sim-attached",), ("klt-sim-launched",))):
                for fleet in (remote, self.without_corner_ids(remote)):
                    path = lock_history.waveform_path(tmp, "f100", corner, fleet)
                    self.assertEqual(path, Path(corner["artifacts"]["raw"]))
                    self.assertEqual(path.relative_to(tmp).parts[2:-2], shard)
                self.assertEqual(self.history(tmp, corner, remote), "pass")
            self.assertEqual(self.history(tmp, corners[0], self.without_corner_ids(remote)), "pass")
            self.corner = corners[0]
            status, record = self.grade_record(tmp, remote=remote)
            self.assertEqual(status, 0, record)
            self.assertIn("rows 1, 2, 8 on this DUT: all corners pass", record)
            self.assertNotIn("unavailable LOCK history", record)

    def test_the_envelope_not_the_disk_chooses_the_layout_of_a_resumed_shard(self):
        with tempfile.TemporaryDirectory() as tmp:
            (flat,), remote = self.shard_run(tmp, ("klt-sim-123", False, {"resumed": True}))
            nested = dict(flat)
            save_artifact(tmp, self.req, nested, self.wave, shard="klt-sim-123")
            for recorded, other in ((flat, nested), (nested, flat)):
                kept, removed = Path(other["artifacts"]["raw"]), Path(recorded["artifacts"]["raw"])
                self.assertEqual(lock_history.waveform_path(tmp, "f100", recorded, remote), removed)
                self.assertEqual(self.history(tmp, recorded, remote), "pass")
                data = removed.read_bytes()
                removed.unlink()
                self.assertTrue(kept.exists())
                self.assertEqual(lock_history.waveform_path(tmp, "f100", recorded, remote), removed)
                self.assertIn("unavailable LOCK history", self.history(tmp, recorded, remote))
                removed.write_bytes(data)

    def test_resumed_shard_still_binds_tag_corner_job_and_one_layout(self):
        job, other = "klt-sim-123", "klt-sim-other"

        def refused(tmp, corner, remote, artifacts=None, fleets=None, **change):
            corner = dict(corner, **change, artifacts=artifacts or corner["artifacts"])
            for fleet in fleets or (remote, self.without_corner_ids(remote)):
                with self.assertRaises(ValueError):
                    lock_history.waveform_path(tmp, "f100", corner, fleet)
            self.assertIn("unavailable LOCK history", self.history(tmp, corner, remote))

        for nested in (False, True):
            with self.subTest(job_directory=nested), tempfile.TemporaryDirectory() as tmp:
                (corner, peer), remote = self.shard_run(
                    tmp, (job, nested, {"resumed": True}), (other, nested, {"resumed": True}))
                self.assertEqual(self.history(tmp, corner, remote), "pass")
                shard = job if nested else None

                def paths(wave=None, shard=shard, tag="f100", **change):
                    substitute = dict(corner, **change)
                    save_artifact(tmp, dict(self.req, tag=tag), substitute, wave, shard=shard)
                    return substitute["artifacts"]

                # Another corner of the same job, and of the other one.
                refused(tmp, corner, remote, paths(process="mos_ss"))
                refused(tmp, corner, remote, peer["artifacts"])
                refused(tmp, corner, remote, paths(tag="f050"))
                # The other job's directory, and the other job named on the corner.
                # Without corner_ids that name is the only record of the owner.
                refused(tmp, corner, remote, paths(shard=other))
                refused(tmp, corner, remote, fleets=[remote], job_id=other)
                # Both layouts are open to this shard. One unit still uses one.
                mixed = paths(self.wave, shard=None if nested else job)
                self.assertEqual(self.history(tmp, dict(corner, artifacts=mixed), remote), "pass")
                for name in mixed:
                    refused(tmp, corner, remote, {**corner["artifacts"], name: mixed[name]})
                    refused(tmp, corner, remote, {**mixed, name: corner["artifacts"][name]})

    def test_only_a_resumed_shard_can_use_the_harvested_layout(self):
        job = "klt-sim-123"
        with tempfile.TemporaryDirectory() as tmp:
            (flat,), remote = self.shard_run(tmp, (job, False, {"resumed": True}))
            nested = dict(flat)
            save_artifact(tmp, self.req, nested, self.wave, shard=job)
            worker = remote["fleet"][0]
            for flags in ({}, {"resumed": False}, {"resumed": None}, {"resumed": "true"}, {"resumed": 1}):
                remote["fleet"] = [{"job_id": job, "corner_ids": worker["corner_ids"], **flags}]
                for fleet in (remote, self.without_corner_ids(remote)):
                    with self.subTest(fleet=fleet["fleet"]):
                        with self.assertRaisesRegex(ValueError, "raw artifact path disagrees"):
                            lock_history.waveform_path(tmp, "f100", flat, fleet)
                        self.assertIn("unavailable LOCK history", self.history(tmp, flat, fleet))
                        self.assertEqual(lock_history.waveform_path(tmp, "f100", nested, fleet),
                                         Path(nested["artifacts"]["raw"]))
            self.assertEqual(self.history(tmp, nested, remote), "pass")
            # A second record of the same job that was not resumed withdraws the permission.
            remote["fleet"] = [worker]
            self.assertEqual(self.history(tmp, flat, remote), "pass")
            remote["fleet"] = [worker, {"job_id": job, "corner_ids": [], "resumed": False}]
            self.assertIn("unavailable LOCK history", self.history(tmp, flat, remote))

    def test_archived_resumed_envelopes_use_the_layouts_their_shards_permit(self):
        directory = str.maketrans({"/": "_", "=": None, "-": "n", ".": "p"})

        def layouts_used(path):
            """(resumed, "job" or "corner" directory) of each job, and the envelope."""
            env = json.loads(path.read_text())
            remote = env["environment"]["remote"]
            resumed = {worker["job_id"]: worker["resumed"] for worker in remote["fleet"]}
            used = {}
            for corner in env["corners"]:
                job = corner["job_id"]
                layouts = lock_history.shard_layouts(corner, remote)
                self.assertEqual(layouts, [(job,), ()] if resumed[job] else [(job,)])
                for name in ("deck", "log"):
                    parts = Path(corner["artifacts"][name]).parent.parts
                    self.assertEqual(parts[-1], corner["corner_id"].translate(directory))
                    shard = parts[-2:-1] if parts[-2] == job else ()
                    self.assertIn(shard, layouts)
                    kind = resumed[job], "job" if shard else "corner"
                    self.assertEqual(used.setdefault(job, kind), kind)  # One layout per job.
            return sorted(used.values()), env

        kinds, _ = layouts_used(HARVESTED)
        self.assertEqual(kinds, [(False, "job")] * 3 + [(True, "corner")] * 10)
        kinds, env = layouts_used(REATTACHED)
        self.assertEqual(kinds, [(True, "job")] * 6)
        # This run kept its waveform paths: the recorded layout is the one returned.
        corner = env["corners"][0]
        rebased = lock_history.waveform_path("run", "f100", corner, env["environment"]["remote"])
        self.assertEqual(rebased.parts, ("run", *Path(corner["artifacts"]["raw"]).parts[-5:]))
        self.assertEqual(rebased.parts[3], corner["job_id"])

    def test_only_a_provable_miss_can_use_a_peak_without_the_capture(self):
        # Consecutive ordinal rises at 0.5T and 1.5T leave no rise near T.
        # A whole-period offset in the numbering alone proves nothing.
        excludes = lock_history.excludes_lock
        self.assertTrue(excludes({"d8_63": 0.5e-9, "d8_64": 0.5e-9}, self.period, 0.02))
        self.assertFalse(excludes({"d8_63": 2e-9, "d8_64": 2e-9}, self.period, 0.02))
        self.assertFalse(excludes({"d8_62": 0.5e-9, "d8_64": 0.5e-9}, self.period, 0.02))
        # These cards can precede the final 64 mature launches.
        self.assertFalse(excludes({"d8_01": 0.5e-9, "d8_02": 0.5e-9}, self.period, 0.02))
