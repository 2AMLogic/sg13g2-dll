"""Row 8 must trace physical launches and row 12 must see every LOCK interval."""

import gzip
import json
import sys
import tempfile
import unittest
from bisect import bisect_left
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dllbench
import lock_history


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


def save_artifact(out, req, corner, wave):
    path = Path(out, "artifacts", req["tag"], corner["corner_id"], "waveform.raw")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        print(f"No. Points: {len(wave['time'])}\nVariables:", file=f)
        for i, key in enumerate(wave):
            print(i, key, "time" if i == 0 else "voltage", file=f)
        print("Values:", file=f)
        for i, point in enumerate(zip(*wave.values())):
            print(i, *point, file=f)
    corner["artifacts"] = {"raw": str(path)}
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
        return lock_history.analyse(self.wave, self.corner, self.period, 0.02, self.stop, 20e-12, self.j_end)

    def grade(self):
        return lock_history.check_trace(self.analyse(), self.period)

    def test_timely_acquisition(self):
        self.assertEqual(self.grade(), "pass")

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

    def test_extra_startup_rise_cannot_veto_a_real_one_period_lock(self):
        # A T8 pulse before any T7 makes ordinal delay zero forever. Exercise
        # grade(), including the summary, verdict and exit status.
        for i, t in enumerate(self.wave["time"]):
            if 0.2e-9 <= t < 0.4e-9:
                self.wave["v(tn8)"][i] = 1
        vals = dict(self.vals, perr=1.0, d8_64=0.0)
        vals.update({f"{a}_seen": self.ic[a] for a in dllbench.AXES[1:]})
        self.corner["measurements"] = [{"name": k, "value": v} for k, v in vals.items()]
        self.req["states"] = [{"name": "s5a_power_up", "ic": self.ic}]
        manifest = dict(self.manifest, bench="false-lock", rows=[1, 2, 8, 12], dut="test",
                        stand_in=True, corners_per_state=1, f0_hz=1e9, requests=[self.req])
        env = {"status": "pass", "passed": 1, "corner_count": 1, "failed": 0, "errored": 0,
               "environment": {"engine": "ngspice", "engine_version": "47"}, "corners": [self.corner]}
        with tempfile.TemporaryDirectory() as tmp:
            save_artifact(tmp, self.req, self.corner, self.wave)
            Path(tmp, "manifest.json").write_text(json.dumps(manifest))
            Path(tmp, "f100.envelope.json").write_text(json.dumps(env))
            status = dllbench.grade(None, tmp)
            record = Path(tmp, "record.md").read_text()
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

    def test_lookback_expires_between_assertion_and_fall(self):
        for i, time in enumerate(self.wave["time"]):
            if 100e-9 < time < 265e-9:
                self.wave["v(vc)"][i] += 0.01 * (i % 2)
        self.assertIn("without qualifying history", self.grade())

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

    def test_only_a_provable_miss_can_use_a_peak_without_the_capture(self):
        # Consecutive ordinal rises at 0.5T and 1.5T leave no rise near T.
        # A whole-period offset in the numbering alone proves nothing.
        excludes = lock_history.excludes_lock
        self.assertTrue(excludes({"d8_01": 0.5e-9, "d8_02": 0.5e-9}, self.period, 0.02))
        self.assertFalse(excludes({"d8_01": 2e-9, "d8_02": 2e-9}, self.period, 0.02))
        self.assertFalse(excludes({"d8_01": 0.5e-9, "d8_03": 0.5e-9}, self.period, 0.02))
