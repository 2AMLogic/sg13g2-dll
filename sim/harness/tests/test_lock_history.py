"""Row 12 must see short, initially high and deadline-straddling LOCK intervals."""

import gzip
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dllbench
import lock_history


def locked_trace(period, stop, axes):
    """Ideal one-period delay. Sample on quarter cycles, including both endpoints."""
    clk = max(0, round(axes["vtclk"] * 1e-9 / period * 4))
    ticks = range(round(stop / period * 4) + 1)
    times = [i * period / 4 for i in ticks]
    enabled = [t * 1e9 >= axes["vton"] and not axes["vtdis"] <= t * 1e9 < axes["vtre"] for t in times]
    first = max(clk * period / 4, axes["vton"] * 1e-9, 0)
    lock = [t >= first + 80 * period and not (axes["vtdis"] * 1e-9 + 2 * period <= t
                                              < axes["vtre"] * 1e-9 + 80 * period) for t in times]

    def clock(start):
        return [int(i >= start and (i - start) % 4 in (1, 2)) for i in ticks]

    return {"time": times, "v(inn)": clock(clk), "v(tn8)": clock(clk + 4), "v(vc)": [0.6] * len(times),
            "v(lockn)": list(map(int, lock)), "v(enn)": list(map(int, enabled))}


def passing_artifact(out, req, corner):
    period = req["period_s"]
    wave = locked_trace(period, 2e-6, corner["supply_v"])
    # One trace per state so the enable and late-clock history follow that unit.
    path = Path(out, "artifacts", req["tag"], corner["corner_id"], "waveform.raw")
    path.parent.mkdir(parents=True)
    with path.open("w") as f:
        print(f"No. Points: {len(wave['time'])}\nVariables:", file=f)
        for i, key in enumerate(wave):
            print(i, key, "time" if i == 0 else "voltage", file=f)
        print("Values:", file=f)
        for i, point in enumerate(zip(*wave.values())):
            print(i, *point, file=f)
    corner["artifacts"] = {"raw": str(path)}
    for m in corner["measurements"]:
        if m["name"] == "tclk_edge":
            m["value"] = max(0, corner["supply_v"]["vtclk"]) * 1e-9 + period / 8
    corner["measurements"].append({"name": "lock_peak", "value": 1.0})


class LockHistory(unittest.TestCase):
    def setUp(self):
        self.period = 1e-9
        self.stop = 400 * self.period
        self.ic = dllbench.state_axes("s5a_power_up", self.period, {"delay_law": {"min_s": 0, "span_s": 1}})
        self.wave = locked_trace(self.period, self.stop, self.ic)

    def grade(self):
        return lock_history.check_trace(self.wave, self.period, 0.02, self.period / 8, self.stop)

    def test_timely_acquisition(self):
        self.assertEqual(self.grade(), "pass")

    def test_deadline_boundary(self):
        # The input half-rail rise is at T/8. A LOCK step between ticks 768
        # and 769 crosses at precisely first predicate + 128 T.
        for tick, timely in ((769, True), (770, False)):
            self.wave["v(lockn)"] = [int(i >= tick) for i in range(len(self.wave["time"]))]
            self.assertEqual(self.grade() == "pass", timely)

    def test_short_early_pulse_and_high_without_any_rise(self):
        self.wave["v(lockn)"][1] = 1
        self.assertIn("without qualifying history", self.grade())
        self.wave["v(lockn)"] = [1] * len(self.wave["time"])
        self.assertIn("first sample", self.grade())

    def test_qualification_requires_all_64_delays_and_interior_vctrl_extrema(self):
        # A half-cycle-late T8 rise, or VC motion strictly between REF edges,
        # invalidates the first otherwise qualifying window.
        self.wave["v(tn8)"][4 * 52 + 1] = 0
        self.assertIn("without qualifying history", self.grade())
        self.wave = locked_trace(self.period, self.stop, self.ic)
        self.wave["v(vc)"][4 * 52 + 2] += 0.0051
        self.assertIn("without qualifying history", self.grade())

    def test_lookback_expires_between_assertion_and_fall(self):
        for i, time in enumerate(self.wave["time"]):
            if 100e-9 < time < 265e-9:
                self.wave["v(vc)"][i] += 0.01 * (i % 2)
        self.assertIn("without qualifying history", self.grade())

    def test_no_partial_waveform_can_pass(self):
        self.wave["time"] = self.wave["time"][1:]
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.grade()

    def test_archive_replays_the_named_corner_and_requires_its_waveform(self):
        req = {"tag": "f100", "period_s": self.period}
        corner = {"corner_id": "ff", "supply_v": self.ic, "measurements": [{"name": "tclk_edge"}]}
        with tempfile.TemporaryDirectory() as tmp:
            passing_artifact(tmp, req, corner)
            raw = Path(corner["artifacts"]["raw"])
            archive = raw.with_suffix(".raw.gz")
            archive.write_bytes(gzip.compress(raw.read_bytes()))
            raw.unlink()
            corner["artifacts"]["raw"] = str(Path("/previous/checkout") / raw.relative_to(tmp))
            vals = {m["name"]: m["value"] for m in corner["measurements"]}
            args = (tmp, req["tag"], corner, vals, True, self.period, 0.02, 2e-6)
            self.assertEqual(lock_history.verdict(*args), "pass")
            archive.unlink()
            self.assertIn("unavailable LOCK history", lock_history.verdict(*args))
