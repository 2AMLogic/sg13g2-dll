"""Check the standalone waveform tracers shipped with the two row-8 records."""

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


RESULTS = Path(__file__).resolve().parents[2] / "dll-top-smoke" / "results"
RECORDS = (
    "20261225T192024Z-near-lock-ss",
    "20261225T195129Z-near-lock-ttff-retry",
)


def tracers():
    for record in RECORDS:
        spec = importlib.util.spec_from_file_location("trace", RESULTS / record / "trace.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield record, module


class NearLockTrace(unittest.TestCase):
    def test_two_launches_competing_for_one_arrival_are_both_untraced(self):
        for name, trace in tracers():
            with self.subTest(name):
                ref = [0, 1e-9, 2e-9]
                taps = [[0.8e-9, 1.1e-9, 2.2e-9], [1.25e-9, 2.4e-9]]
                edges, untraced = trace.follow(ref, taps)
                self.assertEqual(edges, [(ref[2], taps[1][1] - ref[2])])
                self.assertEqual(untraced, [(ref[0], 1, "ambiguous"), (ref[1], 1, "ambiguous")])

    def test_orphan_tap_crossing_also_competes_for_downstream_arrival(self):
        for name, trace in tracers():
            with self.subTest(name):
                # The first T0 rise predates REF. It still competes for T1.
                edges, untraced = trace.follow([1e-9], [[0.8e-9, 1.1e-9], [1.25e-9]])
                self.assertEqual(edges, [])
                self.assertEqual(untraced, [(1e-9, 1, "ambiguous")])

    def test_two_outputs_before_the_next_launch_are_ambiguous(self):
        for name, trace in tracers():
            with self.subTest(name):
                edges, untraced = trace.follow([0, 1e-9], [[0.3e-9, 0.6e-9, 1.2e-9]])
                self.assertEqual(edges, [(1e-9, 1.2e-9 - 1e-9)])
                self.assertEqual(untraced, [(0, 0, "ambiguous")])

    def test_per_stage_period_limit_allows_a_long_complete_line(self):
        for name, trace in tracers():
            with self.subTest(name):
                r = [0, 1e-9, 2e-9]
                taps = [[1e-9, 1.6e-9], [2.2e-9]]
                edges, untraced = trace.follow(r, taps)
                self.assertEqual(edges, [(r[1], taps[1][0] - r[1])])
                self.assertEqual(untraced, [(r[0], 0, "missing"), (r[2], 0, "missing")])

    def test_lost_edge_keeps_the_following_arrival_disputed(self):
        # T0 0.9 -> T1 1.6 and 1.4 -> 2.1 is as admissible as dropping 0.9,
        # so the launch behind the T8 arrival at 2.8 ns is unknown.
        ref = [0, 1e-9, 2e-9]
        taps = [[0.9e-9, 1.4e-9, 2.05e-9], [1.6e-9, 2.1e-9]]
        for i in range(1, 8):
            taps.append([x + 0.1e-9 for x in taps[-1]])
        for name, trace in tracers():
            with self.subTest(name):
                edges, untraced = trace.follow(ref, taps)
                self.assertEqual(edges, [])
                self.assertEqual([u[2] for u in untraced], ["ambiguous"] * 3)

    def test_replay_rejects_unlisted_changed_and_duplicate_waveforms(self):
        for name, trace in tracers():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                listing = Path(tmp) / "waveform.sha256"
                argv = ["trace.py", RESULTS / name / "manifest.json", listing, tmp]
                unit = "mos_tt_vic0p000_vtonn1p000_vtdis100000p000_vtre100000p000_vtclkn1p000"
                names = [f"f100/{job}/{unit}/waveform.raw" for job in ("a", "b")]
                for rel in names:
                    path = Path(tmp) / rel
                    path.parent.mkdir(parents=True)
                    path.write_text(rel)
                digests = [hashlib.sha256(n.encode()).hexdigest() for n in names]

                listing.write_text("")
                with self.assertRaisesRegex(SystemExit, "no waveform.raw"):
                    trace.main(argv)
                listing.write_text(f"{digests[1]}  ./{names[0]}\n")
                with self.assertRaisesRegex(SystemExit, "sha256 mismatch"):
                    trace.main(argv)
                listing.write_text("".join(f"{d}  ./{n}\n" for d, n in zip(digests, names)))
                with self.assertRaisesRegex(SystemExit, "two listed waveforms"):
                    trace.main(argv)

    def test_events_and_trajectory_before_clock_and_during_a_lost_launch(self):
        for name, trace in tracers():
            with self.subTest(name):
                # Time in 0.1 ns steps. Launch at 50.05 ns, arrival at 50.95 ns.
                # The second REF launch has no taps. OVER asserts before REF,
                # while T8 is in flight, and once after the lost launch.
                times = [i * 1e-10 for i in range(601)]

                def pulse(*indices, high=1):
                    return [high if i in indices else 0 for i in range(len(times))]

                corner = "mos_ss" if name.endswith("-ss") else "mos_tt"
                waveform = {
                    "time": times,
                    "v(inn)": pulse(501, 511),
                    # EN is a fraction of VDD: it crosses 0.5 at 0.05 ns.
                    "v(enn)": [0] + [1] * (len(times) - 1),
                    "v(vc)": [0.42] * len(times),
                    "v(lockn)": pulse(),
                    "v(xdut.xdut.rst)": pulse(0, high=trace.VDD[corner]),
                    "v(xdut.xdut.xsup.over)": pulse(1, 505, 515, high=trace.VDD[corner]),
                    "v(xdut.xdut.xsup.pt)": pulse(),
                }
                for tap in range(9):
                    waveform[f"v(tn{tap})"] = pulse(502 + tap)
                with tempfile.TemporaryDirectory() as tmp:
                    tag = Path(tmp) / "f100"
                    unit = tag / (corner + "_vic0p000_vtonn1p000_vtdis100000p000"
                                  "_vtre100000p000_vtclkn1p000")
                    unit.mkdir(parents=True)
                    with (unit / "waveform.raw").open("w") as raw:
                        raw.write("Variables:\n")
                        for i, signal in enumerate(waveform):
                            raw.write(f"{i} {signal} {('time' if i == 0 else 'voltage')}\n")
                        raw.write("Values:\n")
                        for i, row in enumerate(zip(*waveform.values())):
                            print(i, *row, file=raw)

                    listing = Path(tmp) / "waveform.sha256"
                    digest = hashlib.sha256((unit / "waveform.raw").read_bytes()).hexdigest()
                    listing.write_text(f"{digest}  ./f100/{unit.name}/waveform.raw\n")
                    record = RESULTS / name
                    output = subprocess.check_output([
                        sys.executable, "-I", record / "trace.py", record / "manifest.json", listing, tmp
                    ])
                    result = json.loads(output)["f100/s2_max_rail"]
                self.assertEqual(result["edge_pairing_status"], "one-to-one")
                self.assertEqual(result["first_ref_ns"], 50.05)
                self.assertEqual(result["en"]["rise_ns"], [0.05])
                self.assertEqual(result["first_rst_ns"], 0)
                self.assertIsNone(result["delay_at_first_rst_ns"])
                self.assertEqual(result["vctrl_at_first_rst_v"], 0.42)
                self.assertEqual(result["delay_at_over_rise_ns"], [None, 0.9, None])
                self.assertEqual(result["delay_at_over_rise_range_ns"], [0.9, 0.9])
                self.assertTrue(all(p["delay_ns"] is None for p in result["trajectory"]))
                self.assertEqual(result["ref_edges"], result["traced_edges"] + result["untraced_edges"])
                self.assertEqual(result["untraced_launches"], [
                    {"ref_ns": 51.05, "tap": "T0", "reason": "missing"}
                ])
