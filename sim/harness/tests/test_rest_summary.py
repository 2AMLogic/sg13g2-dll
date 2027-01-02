import copy
import csv
import gzip
import hashlib
import io
import itertools
import json
import stat
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest import mock

from line_stream import lines_only

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "dll-top-smoke"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rest_summary

DECK = b"deck"
DECK_SHA = hashlib.sha256(DECK).hexdigest()


# Ten 1 GHz cycles on the same 20 ps maximum time step as the replay.
STEP_S = 20e-12
STOP_NS = 10
TICKS = range(501)


def write_waveform(
    path, ticks=TICKS, clock_start=None, detector=False, ic=None, *,
    clock_period_ticks=50, clock_stop=TICKS.stop, taps=True,
):
    """An ASCII ngspice capture with a clock, nine taps and two startup resets."""
    top, sup = rest_summary.TOP, rest_summary.SUP
    ic = axes(vic=0) if ic is None else ic
    if clock_start is None:
        clock_start = round(max(ic["vtclk"], 0) * 1e-9 / STEP_S)
    nodes = [
        "inn", "enn", "icseen", *(f"tn{i}" for i in range(9)), "vc", "lockn",
        *(top + n for n in ("rst", "refm", "up", "dn", "xpfd.reset")),
        *([top + "fault_n"] if detector else []),
        *(sup + n for n in ("over", "near", "pt", "xwin.a_up", "xwin.b_up", "xwin.a_dn_n")),
    ]
    sample = {"time": 0.0, **{f"v({n})": 0 for n in nodes}, rest_summary.rest_trace.CURRENT: 0}
    sample["v(vc)"] = max(ic["vic"], 0) * 1.08
    sample["v(icseen)"] = ic["vic"]

    def ramp(time_ns, axis):
        return min(1, max(0, (time_ns - ic[axis]) / 0.05))

    with path.open("w") as f:
        print("Variables:", file=f)
        for i, name in enumerate(sample):
            print(i, name, "time" if name == "time" else "voltage", file=f)
        print("Values:", file=f)
        for i, tick in enumerate(ticks):
            sample["time"] = tick * STEP_S
            time_ns = sample["time"] * 1e9
            turn_on = max(0, (time_ns - ic["vton"]) / 0.05)
            enabled = turn_on * (1 - ramp(time_ns, "vtdis"))
            sample["v(enn)"] = min(1, enabled + ramp(time_ns, "vtre"))
            clocking = clock_start <= tick < clock_stop
            phase = (tick - clock_start) % clock_period_ticks if clocking else -1
            # The first half-rail crossing is 50 ps after the clock starts.
            sample["v(inn)"] = int(3 <= phase < 3 + clock_period_ticks / 2)
            for tap in range(9):
                sample[f"v(tn{tap})"] = int(taps and 4 + tap <= phase < 29 + tap)
            sample[f"v({top}rst)"] = int(tick < 10 or 65 <= tick < 75)
            print(i, *sample.values(), file=f)


def measurements(**values):
    return [{"name": n, "value": v, "status": "pass"} for n, v in values.items()]


# The deck's read-back of each start-state source.
SEEN = {a: "ic_seen" if a == "vic" else f"{a}_seen" for a in rest_summary.dllbench.AXES}


def axes(**over):
    never = rest_summary.dllbench.NEVER
    return {"vic": -1.0, "vton": -1.0, "vtdis": never, "vtre": never, "vtclk": -1.0} | over


def readback(ic):
    return measurements(**{SEEN[a]: ic[a] for a in SEEN})


class RestSummaryTests(unittest.TestCase):
    def setUp(self):
        stop = mock.patch.object(rest_summary, "STOP_NS", STOP_NS)
        stop.start()
        self.addCleanup(stop.stop)

    def test_pulse_width_and_peak_are_interpolated_at_half_supply(self):
        t = [0, 1e-12, 2e-12, 3e-12]
        (pulse,) = rest_summary.pulses(t, [0.0, 1.08, 1.08, 0.0])
        self.assertAlmostEqual(pulse["at_ns"], 0.5e-3)
        self.assertAlmostEqual(pulse["width_ps"], 2.0)
        self.assertEqual(pulse["peak_v"], 1.08)

    def test_unfinished_pulse_has_no_width(self):
        (pulse,) = rest_summary.pulses([0, 1e-12], [0.0, 1.0])
        self.assertIsNone(pulse["width_ps"])

    def test_locked_needs_delay_and_ripple(self):
        good = dict(perr=0.01, vcpp=0.001, rail_hi=0.3, rail_lo=0.7)
        self.assertTrue(rest_summary.grade(measurements(**good))["locked"])
        for change in ({"perr": 0.3}, {"perr": None}, {"vcpp": 0.005}, {"vcpp": 0.006}):
            row = rest_summary.grade(measurements(**{**good, **change}))
            self.assertFalse(row["locked"], change)
        for margin in (0.01, 0.05):
            self.assertTrue(rest_summary.grade(measurements(**{**good, "rail_lo": margin}))["on_rail"])

    def test_window_charge_is_a_total_and_needs_four_cycles(self):
        rows = [
            {name: 1.0 for name in rest_summary.FIELDS}
            | {"ref_ns": 200.05 + i, "pair": "unique"}
            for i in range(4)
        ]
        picked = rest_summary.window(rows, 200.05, 0)
        self.assertEqual(picked["filter_fC"], 4.0)
        self.assertEqual(picked["delay_ns"], 1.0)
        self.assertIsNone(rest_summary.window(rows, 200.05, 1))

    def test_timeout_reset_is_measured_on_rst_not_on_the_request(self):
        requests = [{"at_ns": 23.6, "width_ps": 189.6, "peak_v": 1.143}]
        rst = [{"at_ns": at} for at in (0.0, 23.69, 23.9, 40.0)]
        self.assertEqual(rest_summary.timeout_rst_pulses(requests, rst), [{"at_ns": 23.69}])
        self.assertEqual(rest_summary.timeout_rst_pulses(requests, rst[:1]), [])

    def test_release_reports_its_immediate_pair_or_why_not(self):
        rows = [
            {"refm_ns": 902.165, "pair": "unique", "fb_ns": 801.3,
             "fb_launch_ns": 800.05, "periods_back": 102},
        ]
        releases = [{"first_refm_ns": at} for at in (902.165, None, 5.0)]
        first, none, outside = rest_summary.immediate_pairs(releases, rows)
        self.assertEqual(first["immediate_pair"]["periods_back"], 102)
        self.assertEqual(none["immediate_pair"], {"pair": "no REFM"})
        self.assertEqual(outside["immediate_pair"], {"pair": "REFM outside the cycle table"})

    def test_report_of_another_dut_is_rejected_before_anything_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self.stage(tmp)
            report = {"environment": {"netlist_closure": [{"sha256": DECK_SHA}]}}
            (tmp / "retry.json").write_text(json.dumps(report))
            args = [str(tmp), str(tmp / "out"), f"f100={tmp / 'retry.json'}"]
            with self.assertRaisesRegex(ValueError, "lacks the staged DUT"):
                rest_summary.main(args)
            self.assertFalse((tmp / "out").exists())

    def test_power_up_mask_is_reported_only_when_rst_starts_low(self):
        def observe(initial_v, refm_ns):
            rows = [{"ref_ns": 0.05, "refm_ns": refm_ns, "pair": "x"}]
            events = {"events": {"xdut.xdut.rst": {"initial_v": initial_v}}}
            return rest_summary.power_up(rows, events)

        self.assertEqual(observe(0.0, 0.16)["raw_rises_skipped"], 0)
        self.assertIsNone(observe(0.0, None)["raw_rises_skipped"])
        self.assertIsNone(observe(1.08, 0.16))

    def stage(self, tmp, first=None, *, detector=False):
        """Two staged starts with one ss report for the first start."""
        first = axes(vic=0) if first is None else first
        second = axes(vic=1)
        (tmp / "tb.spice").write_bytes(DECK)
        write_waveform(tmp / "waveform.raw", ic=first, detector=detector)
        (tmp / "requests").mkdir()
        states = [{"name": "a", "ic": first}, {"name": "b", "ic": second}]
        manifest = {
            "staged_dut_sha256": "aa",
            "tmax_s": STEP_S,
            "requests": [{"tag": "f100", "period_s": 1e-9, "states": states}],
        }
        (tmp / "manifest.json").write_text(json.dumps(manifest))
        corner = {"temperature_c": 125, "supply_v": {"Vdd": 1.08, **first}}
        tclk_edge = max(first["vtclk"], 0) * 1e-9 + 50e-12
        names = ["perr", *SEEN.values(), "tclk_edge"]
        staged = {"netlist": "../tb.spice", "measurements": [{"name": n} for n in names]}
        staged["options"] = {"save_vectors": [rest_summary.DETECTOR] if detector else []}
        staged["corners"] = {"units": [
            {**corner, "process": {"name": "mos_ss"}},
            {**corner, "process": {"name": "mos_ss"}, "supply_v": {"Vdd": 1.08, **second}},
        ]}
        (tmp / "requests/f100.request.json").write_text(json.dumps(staged))
        unit = {
            **corner,
            "process": "mos_ss",
            "status": "fail",
            "corner_id": "c",
            "job_id": "j",
            "measurements": [
                {"name": "perr", "value": 0.3, "status": "fail"},
                *readback(first), *measurements(tclk_edge=tclk_edge),
            ],
            "artifacts": {"raw": str(tmp / "waveform.raw")},
        }
        job = {
            "job_id": "j",
            "corner_ids": ["c"],
            "netlist_closure_verified_by": "worker",
            "runner_netlist_closure": [{"sha256": "aa"}],
        }
        environment = {"netlist_closure": [{"sha256": "aa"}, {"sha256": DECK_SHA}], "remote": {"fleet": [job]}}
        return {"environment": environment, "corners": [unit]}

    def reduce(self, tmp, *reports):
        args = [str(tmp), str(tmp / "out")]
        for i, report in enumerate(reports):
            (tmp / f"{i}.json").write_text(json.dumps(report))
            args.append(f"f100={tmp / f'{i}.json'}")
        rest_summary.main(args)
        return json.loads((tmp / "out" / "summary.json").read_text())

    def test_unit_without_a_complete_cycle_does_not_abort_the_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            report = self.stage(tmp)
            write_waveform(tmp / "waveform.raw", clock_start=TICKS.stop)
            summary = self.reduce(tmp, report)
            self.assertFalse(summary["a"]["graded"])
            self.assertIn("no complete REF cycle", summary["a"]["reduction_error"])
            self.assertEqual(summary["b"]["status"], "not collected")

    def test_report_of_another_corner_does_not_replace_the_staged_unit(self):
        for change in (
            {"process": "mos_ff"},
            {"temperature_c": -40},
            {"supply_v": {"Vdd": 1.32, "vic": 0}},
        ):
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                good = self.stage(tmp)
                other = json.loads(json.dumps(good))
                for key, value in change.items():
                    if key == "supply_v":
                        value = other["corners"][0][key] | value
                    other["corners"][0][key] = value
                other["corners"][0]["status"] = "pass"
                self.assertEqual(self.reduce(tmp, good, other)["a"]["status"], "fail", change)

    def test_worker_that_did_not_run_the_staged_dut_is_rejected(self):
        for change in (
            {"runner_netlist_closure": [{"sha256": "bb"}]},
            {"netlist_closure_verified_by": "client"},
            {"job_id": "other"},
        ):
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                report = self.stage(tmp)
                report["environment"]["remote"]["fleet"][0].update(change)
                with self.assertRaisesRegex(ValueError, "no worker evidence"):
                    self.reduce(tmp, report)
                self.assertFalse((tmp / "out").exists())

    def test_report_of_another_experiment_is_rejected(self):
        for change, message in (("deck", "lacks the staged deck"), ("set", "measurement set")):
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                good = self.stage(tmp)
                other = json.loads(json.dumps(good))
                if change == "deck":
                    other["environment"]["netlist_closure"][1]["sha256"] = "disturbance"
                else:
                    other["corners"][0]["measurements"] = [{"name": "end_vc", "value": 0.7}]
                with self.assertRaisesRegex(ValueError, message):
                    self.reduce(tmp, good, other)
                self.assertFalse((tmp / "out").exists())

    def test_retry_without_a_usable_waveform_keeps_the_earlier_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            good = self.stage(tmp)
            missing = copy.deepcopy(good)
            missing["corners"][0].update(status="error", artifacts={})
            malformed = copy.deepcopy(good)
            partial = tmp / "partial/waveform.raw"
            partial.parent.mkdir()
            partial.write_bytes(b"cut")
            malformed["corners"][0]["artifacts"]["raw"] = str(partial)
            entry = self.reduce(tmp, good, missing, malformed)["a"]
            self.assertTrue(entry["graded"])
            digest = hashlib.sha256((tmp / "waveform.raw").read_bytes()).hexdigest()
            self.assertEqual(entry["waveform_sha256"], digest)

    def test_errored_attempt_is_never_graded(self):
        for earlier in (True, False):
            with self.subTest(earlier=earlier), tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                good = self.stage(tmp)
                # A complete waveform, but the run errored and measured nothing.
                errored = copy.deepcopy(good)
                errored["corners"][0]["status"] = "error"
                for measurement in errored["corners"][0]["measurements"]:
                    measurement["value"] = None
                entry = self.reduce(tmp, *([good, errored] if earlier else [errored]))["a"]
                self.assertEqual(entry["graded"], earlier)
                self.assertEqual(entry["status"], "fail" if earlier else "error")
                self.assertEqual("row8" in entry, earlier)
                self.assertEqual((tmp / "out/a.events.json").exists(), earlier)

    def assert_retry_rejected(self, tmp, good, retry, earlier, problem):
        entry = self.reduce(tmp, *([good, retry] if earlier else [retry]))["a"]
        self.assertEqual(entry["graded"], earlier)
        self.assertEqual("row8" in entry, earlier)
        self.assertEqual((tmp / "out/a.events.json").exists(), earlier)
        self.assertEqual((tmp / "out/a.cycles.csv.gz").exists(), earlier)
        if earlier:
            digest = hashlib.sha256((tmp / "waveform.raw").read_bytes()).hexdigest()
            self.assertEqual(entry["waveform_sha256"], digest)
        else:
            self.assertIn(problem, entry["reduction_error"])
            self.assertNotIn("waveform_sha256", entry)
        return entry

    def test_retry_waveform_must_match_the_staged_detector_variant(self):
        for detector in (True, False):
            for earlier in (True, False):
                with (
                    self.subTest(detector=detector, earlier=earlier),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    tmp = Path(tmp)
                    good = self.stage(tmp, detector=detector)
                    retry = copy.deepcopy(good)
                    swapped = tmp / "swapped/waveform.raw"
                    swapped.parent.mkdir()
                    write_waveform(swapped, detector=not detector)
                    retry["corners"][0]["artifacts"]["raw"] = str(swapped)
                    entry = self.assert_retry_rejected(tmp, good, retry, earlier, "detector signal")
                    if earlier:
                        self.assertEqual(entry["fault_n_falls_ns"], [] if detector else None)

    def test_retry_waveform_must_match_the_staged_ref_train(self):
        cases = (
            {"clock_period_ticks": 60},  # Wrong frequency and fewer rises.
            {"clock_period_ticks": 51},  # Same rise count but the timestamps drift.
            {"clock_period_ticks": 45},  # Extra rises.
            {"clock_stop": 450},  # Complete capture with the final rise missing.
            {"clock_start": 1},  # Every rise is late, including the reported first rise.
        )
        for clock in cases:
            for earlier in (True, False):
                with self.subTest(clock=clock, earlier=earlier), tempfile.TemporaryDirectory() as tmp:
                    tmp = Path(tmp)
                    good = self.stage(tmp)
                    retry = copy.deepcopy(good)
                    other = tmp / "clock/waveform.raw"
                    other.parent.mkdir()
                    write_waveform(other, **clock)
                    unit = retry["corners"][0]
                    unit["artifacts"]["raw"] = str(other)
                    if "clock_start" in clock:
                        unit["measurements"][-1]["value"] = 70e-12
                    self.assert_retry_rejected(tmp, good, retry, earlier, "staged REF train")

    def test_retry_with_another_clock_than_it_measured_is_unusable(self):
        # The unit reports a late first REF; the retry's capture starts at once.
        for earlier in (True, False):
            for measured in (5.05e-9, None):
                with (
                    self.subTest(earlier=earlier, measured=measured),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    tmp = Path(tmp)
                    good = self.stage(tmp, first=axes(vic=0, vtclk=5.0))
                    retry = copy.deepcopy(good)
                    retry["corners"][0]["measurements"][-1]["value"] = measured
                    other = tmp / "early/waveform.raw"
                    other.parent.mkdir()
                    write_waveform(other)
                    retry["corners"][0]["artifacts"]["raw"] = str(other)
                    entry = self.reduce(tmp, *([good, retry] if earlier else [retry]))["a"]
                    self.assertEqual(entry["graded"], earlier)
                    if earlier:
                        self.assertAlmostEqual(entry["first_ref_ns"], 5.05)
                    else:
                        self.assertIn("disagrees with tclk_edge", entry["reduction_error"])
                        self.assertFalse((tmp / "out/a.events.json").exists())

    def test_retry_that_did_not_apply_the_staged_start_is_unusable(self):
        # Each read-back in turn disagrees with the start, or is absent. The
        # unit's metadata still names the staged corner.
        cases = [(name, value) for name in SEEN.values() for value in (1.0, None)]
        cases.append(("tclk_edge", 3.05e-9))
        for name, value in cases:
            for earlier in (True, False):
                with (
                    self.subTest(name=name, value=value, earlier=earlier),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    tmp = Path(tmp)
                    good = self.stage(tmp)
                    # The capture agrees with tclk_edge in the delayed-clock case.
                    retry = copy.deepcopy(good)
                    for measurement in retry["corners"][0]["measurements"]:
                        if measurement["name"] == name:
                            measurement["value"] = value
                    other = tmp / "retry/waveform.raw"
                    other.parent.mkdir()
                    write_waveform(other, clock_start=150 if name == "tclk_edge" else 0)
                    retry["corners"][0]["artifacts"]["raw"] = str(other)
                    entry = self.reduce(tmp, *([good, retry] if earlier else [retry]))["a"]
                    self.assertEqual(entry["graded"], earlier)
                    if earlier:
                        self.assertAlmostEqual(entry["first_ref_ns"], 0.05)
                    else:
                        self.assertIn(
                            "first input edge" if name == "tclk_edge" else name,
                            entry["reduction_error"],
                        )
                        self.assertNotIn("row8", entry)
                        self.assertFalse((tmp / "out/a.events.json").exists())

    def test_retry_capture_must_apply_the_start_its_report_names(self):
        cases = (
            (axes(vic=0.5), axes(vic=1), "VCTRL/VDD at 50 ps"),
            (axes(vic=0), axes(), "v(icseen) at 50 ps"),
            (axes(), axes(vic=1), "v(icseen) at 50 ps"),
            (axes(vton=2), axes(), "EN at time zero"),
            (axes(vton=2), axes(vton=3), "EN rises"),
            (axes(vtdis=3, vtre=6), axes(), "EN rises"),
            (axes(vtdis=3, vtre=6), axes(vtdis=4, vtre=6), "EN falls"),
        )
        for expected, captured, problem in cases:
            for earlier in (True, False):
                with (
                    self.subTest(expected=expected, captured=captured, earlier=earlier),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    tmp = Path(tmp)
                    good = self.stage(tmp, first=expected)
                    retry = copy.deepcopy(good)
                    other = tmp / "retry/waveform.raw"
                    other.parent.mkdir()
                    # Same clock edge and valid envelope, different captured stimulus.
                    write_waveform(other, ic=captured)
                    retry["corners"][0]["artifacts"]["raw"] = str(other)
                    entry = self.reduce(tmp, *([good, retry] if earlier else [retry]))["a"]
                    self.assertEqual(entry["graded"], earlier)
                    self.assertEqual((tmp / "out/a.events.json").exists(), earlier)
                    self.assertEqual("row8" in entry, earlier)
                    if earlier:
                        digest = hashlib.sha256((tmp / "waveform.raw").read_bytes()).hexdigest()
                        self.assertEqual(entry["waveform_sha256"], digest)
                    else:
                        self.assertIn(problem, entry["reduction_error"])

    def test_undecodable_retry_report_is_named_and_skipped(self):
        for content in (b'{"environment": {', b"\xff\xfe\x00"):
            with self.subTest(content=content), tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                report = self.stage(tmp)
                (tmp / "0.json").write_text(json.dumps(report))
                (tmp / "cut.json").write_bytes(content)
                args = [str(tmp), str(tmp / "out")]
                args += [f"f100={tmp / name}" for name in ("0.json", "cut.json")]
                with mock.patch("sys.stderr", new_callable=io.StringIO) as stderr:
                    rest_summary.main(args)
                self.assertIn("cut.json: skipping unreadable report", stderr.getvalue())
                summary = json.loads((tmp / "out/summary.json").read_text())
                self.assertTrue(summary["a"]["graded"])

    def test_retry_keeps_the_full_trace_and_both_startup_resets(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            good = self.stage(tmp)
            retry = copy.deepcopy(good)
            partial = tmp / "tail/waveform.raw"
            partial.parent.mkdir()
            write_waveform(partial, range(350, 501))  # Only the last three cycles.
            retry["corners"][0]["artifacts"]["raw"] = str(partial)
            entry = self.reduce(tmp, good, retry)["a"]
            self.assertTrue(entry["graded"])
            self.assertAlmostEqual(entry["first_ref_ns"], 0.05)
            self.assertEqual(entry["launches_traced"], 9)
            self.assertEqual(len(entry["resets"]), 2)
            with gzip.open(tmp / "out/a.cycles.csv.gz", "rt") as f:
                self.assertEqual(len(list(csv.DictReader(f))), 9)
            events = json.loads((tmp / "out/a.events.json").read_text())
            self.assertEqual(events["ref_rises"], 10)
            self.assertEqual(len(events["reset_releases"]), 2)

    def test_complete_late_clock_retry_can_win(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            original = self.stage(tmp, first=axes(vic=0, vtclk=5.0))
            retry = copy.deepcopy(original)
            retry["corners"][0]["runtime_s"] = 42
            entry = self.reduce(tmp, original, retry)["a"]
            self.assertTrue(entry["graded"])
            self.assertAlmostEqual(entry["first_ref_ns"], 5.05)
            self.assertEqual(len(entry["resets"]), 2)
            self.assertEqual(entry["runtime_s"], 42)

    def test_correct_ref_train_can_grade_without_traced_tap_launches(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            report = self.stage(tmp)
            write_waveform(tmp / "waveform.raw", taps=False)
            entry = self.reduce(tmp, report)["a"]
            self.assertTrue(entry["graded"])
            self.assertEqual(entry["launches_traced"], 0)
            self.assertEqual(entry["launches_untraced"], 10)

    def test_waveform_missing_the_middle_or_end_is_unusable(self):
        for times, reason in (([0.0, STEP_S], "ends at"), ([0.0, STOP_NS * 1e-9], "gap")):
            with self.subTest(times=times), self.assertRaisesRegex(ValueError, reason):
                rest_summary.reduce_unit({"time": times}, STEP_S)

    def test_read_failure_is_local_to_the_attempt(self):
        def refused(path):
            opened = Path.open

            def open_(file, *args, **kwargs):
                if file == path:
                    raise PermissionError("unreadable retry")
                return opened(file, *args, **kwargs)

            return mock.patch.object(Path, "open", open_)

        def interrupted(path):
            # The read fails among the samples, after the header has parsed.
            return lines_only(path, fail_after=100)

        failures = ((refused, "unreadable retry"), (interrupted, "Input/output error"))
        for (failing, message), earlier in itertools.product(failures, (True, False)):
            with (
                self.subTest(message=message, earlier=earlier),
                tempfile.TemporaryDirectory() as tmp,
            ):
                tmp = Path(tmp)
                good = self.stage(tmp)
                other = copy.deepcopy(good)
                other["corners"][0]["supply_v"]["vic"] = 1
                other["corners"][0]["measurements"][1]["value"] = 1
                other_raw = tmp / "other/waveform.raw"
                other_raw.parent.mkdir()
                write_waveform(other_raw, ic=axes(vic=1))
                other["corners"][0]["artifacts"]["raw"] = str(other_raw)
                retry = copy.deepcopy(good)
                path = tmp / "retry/waveform.raw"
                path.parent.mkdir()
                # A complete capture: only the read stands in its way.
                write_waveform(path)
                retry["corners"][0]["artifacts"]["raw"] = str(path)
                with failing(path):
                    reports = [good, other, retry] if earlier else [other, retry]
                    summary = self.reduce(tmp, *reports)
                self.assertTrue(summary["b"]["graded"])
                self.assertEqual(summary["a"]["graded"], earlier)
                self.assertEqual((tmp / "out/a.events.json").exists(), earlier)
                if earlier:
                    digest = hashlib.sha256((tmp / "waveform.raw").read_bytes()).hexdigest()
                    self.assertEqual(summary["a"]["waveform_sha256"], digest)
                else:
                    self.assertIn(message, summary["a"]["reduction_error"])
                    self.assertNotIn("waveform_sha256", summary["a"])

    def test_waveform_is_read_once_line_by_line_and_hashed_whole(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            report = self.stage(tmp)
            path = tmp / "waveform.raw"
            # CRLF line ends and trailing blank space are part of the digest.
            capture = path.read_bytes().replace(b"\n", b"\r\n") + b"\r\n \t\r\n  "
            path.write_bytes(capture)
            with lines_only(path) as opened:
                entry = self.reduce(tmp, report)["a"]
            self.assertEqual(opened, ["rb"])
            self.assertTrue(entry["graded"])
            self.assertEqual(entry["waveform_sha256"], hashlib.sha256(capture).hexdigest())

    def test_hash_describes_the_bytes_that_were_reduced(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            report = self.stage(tmp)
            path = tmp / "waveform.raw"
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            reduce_unit = rest_summary.reduce_unit

            def replace_source(*args):
                path.write_bytes(b"replaced after parsing")
                return reduce_unit(*args)

            with mock.patch.object(rest_summary, "reduce_unit", replace_source):
                entry = self.reduce(tmp, report)["a"]
            self.assertTrue(entry["graded"])
            self.assertEqual(entry["waveform_sha256"], digest)

    def test_overlapping_collectors_publish_one_complete_result(self):
        for existing in (False, True):
            with self.subTest(existing=existing), tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                report = self.stage(tmp)
                out = tmp / "out"
                if existing:
                    target = tmp / "empty"
                    target.mkdir(mode=0o700)
                    out.symlink_to(target, target_is_directory=True)
                args = {}
                for vic, name in enumerate(("a", "b")):
                    report["corners"][0]["supply_v"]["vic"] = vic
                    report["corners"][0]["measurements"][1]["value"] = vic  # ic_seen
                    raw = tmp / name / "waveform.raw"
                    raw.parent.mkdir()
                    write_waveform(raw, ic=axes(vic=vic))
                    report["corners"][0]["artifacts"]["raw"] = str(raw)
                    path = tmp / f"{name}.json"
                    path.write_text(json.dumps(report))
                    args[name] = [str(tmp), str(out), f"f100={path}"]

                # Both writers have passed the initial emptiness check before either proceeds.
                overlap = Barrier(2, timeout=10)
                select_units = rest_summary.select_units

                def select(*args):
                    overlap.wait()
                    return select_units(*args)

                with (
                    mock.patch.object(rest_summary, "select_units", select),
                    ThreadPoolExecutor(2) as pool,
                ):
                    attempts = {
                        name: pool.submit(rest_summary.main, argv) for name, argv in args.items()
                    }
                winners = [name for name, run in attempts.items() if run.exception() is None]
                self.assertEqual(len(winners), 1)
                (winner,) = winners
                (loser,) = args.keys() - {winner}
                with self.assertRaisesRegex(ValueError, "not empty"):
                    attempts[loser].result()
                summary = json.loads((out / "summary.json").read_text())
                self.assertTrue(summary[winner]["graded"])
                self.assertEqual(summary[loser]["status"], "not collected")
                self.assertEqual(
                    {p.name for p in out.iterdir()},
                    {"summary.json", f"{winner}.events.json", f"{winner}.cycles.csv.gz"},
                )
                if existing:
                    self.assertTrue(out.is_symlink())
                    self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o700)

    def test_failure_after_writing_one_start_leaves_destination_empty_for_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            good = self.stage(tmp)
            other = copy.deepcopy(good)
            other["corners"][0].update(supply_v={"Vdd": 1.08, **axes(vic=1)}, measurements=[])
            out = tmp / "out"
            out.mkdir()
            with self.assertRaisesRegex(ValueError, "measurement set"):
                self.reduce(tmp, good, other)
            self.assertEqual(list(out.iterdir()), [])
            self.assertTrue(self.reduce(tmp, good)["a"]["graded"])

    def test_populated_output_directory_is_refused_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            report = self.stage(tmp)
            (tmp / "out").mkdir()
            (tmp / "out/a.events.json").write_text("old")
            with self.assertRaisesRegex(ValueError, "not empty"):
                self.reduce(tmp, report)
            self.assertEqual([p.name for p in (tmp / "out").iterdir()], ["a.events.json"])
            self.assertEqual((tmp / "out/a.events.json").read_text(), "old")


if __name__ == "__main__":
    unittest.main()
