"""Exercise the pulse gate with known charges, independently of ngspice."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SIM = Path(__file__).resolve().parents[2]
BENCH = SIM / "cp-currents"
DELAY = SIM / "delay-sanity" / "results" / "20261105T080322Z"


class ChargeGrade(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.env = json.loads((BENCH / "results/20261106T182524Z/cp.envelope.json").read_text())
        for corner in self.env["corners"]:
            cards = corner["measurements"]
            cards[:] = [m for m in cards if not m["name"].startswith(("q_", "qw_"))]
            currents = {m["name"]: m["value"] for m in cards}
            leak = currents["i_leak"]
            cards.extend({"name": f"i_pulse_idle_{op}", "value": leak} for op in ("min", "max"))
            for leg in ("up", "dn", "both"):
                for width in (88, 131, 200, 208, 300, 500):
                    if leg == "both" and width > 208:
                        continue
                    # Exact affine response with a fixed signed switching contribution.
                    q = 0 if leg == "both" else currents["i_" + leg] * width * 1e-12 + 0.3e-15
                    for metric, value in (("q", q + leak * 5e-9), ("qtail", leak * 13e-9),
                                          ("min", leak), ("max", leak)):
                        cards.append({"name": f"{metric}_{leg}_{width}", "value": value})

            for width in (88, 131, 200, 208):
                for extension, offset in (("dn", -20), ("equal", 0), ("up", 20)):
                    q = leak * 1e-9 + 10e-6 * offset * 1e-12
                    for cycle in (32, 61, 62, 63, 64):
                        cards.append({"name": f"qcycle_{width}_{extension}_{cycle}", "value": q})

    def grade(self, *args):
        (self.out / "cp.envelope.json").write_text(json.dumps(self.env))
        p = subprocess.run([sys.executable, "-I", str(BENCH / "summarize.py"),
                            str(self.out), str(DELAY), "0", *args], capture_output=True, text=True, check=False)
        self.assertNotIn("Traceback", p.stderr)
        return p.returncode, (self.out / "record.md").read_text()

    def test_affine_charge_and_fixed_offset(self):
        rc, report = self.grade()
        self.assertEqual(rc, 0, report)
        self.assertIn("| UP | 200 | 2.127 | 1.827 |", report)
        for end in ("+4", "+17"):
            self.assertIn(f"| UP | {end} | 9.134 | 0.300 |", report)
            self.assertIn(f"| DN | {end} | 11.072 | -0.300 |", report)
        self.assertIn("K8", report)
        self.assertIn("RESULT: PASS", report)

    def test_each_charge_fault_is_detected(self):
        cards = self.env["corners"][0]["measurements"]
        for name, change, diagnostic in (("q_up_200", 1e-15, "K7 UP"),
                                         ("qcycle_208_equal_64", -1e-15, "K8"),
                                         ("max_dn_131", 1e-6, "late excursion")):
            with self.subTest(name=name):
                card = next(m for m in cards if m["name"] == name)
                prev = card["value"]
                card["value"] += change
                rc, report = self.grade()
                self.assertEqual(rc, 6, report)
                self.assertIn(diagnostic, report)
                card["value"] = prev

    def test_shared_dump_can_suppress_the_correction_from_either_leg(self):
        cards = {m["name"]: m for m in self.env["corners"][0]["measurements"]}
        leak = cards["i_leak"]["value"]
        # Isolated-leg gains pass and equal-width imbalance is below the old limit.
        # With both legs switching, advancing either pin delivers the same +0.1 fC.
        cards["q_both_200"]["value"] = 0.1e-15 + leak * 5e-9
        for key, card in cards.items():
            if key.startswith("qcycle_200_"):
                card["value"] = 0.1e-15
        rc, report = self.grade()
        self.assertEqual(rc, 6, report)
        self.assertIn("K8 200 ps: endpoints do not bracket zero", report)
        self.assertNotIn("K7 UP failed", report)

    def test_subthreshold_late_current_can_exceed_the_charge_allowance(self):
        corner = next(c for c in self.env["corners"] if c["process"] == "mos_ss")
        cards = {m["name"]: m for m in corner["measurements"]}
        # A 100 nA excess from +5 to +15 ns adds 1 fC. Its peak passes at ss.
        # A width-independent tail shifts only B and evades a fit-only check.
        for key, card in cards.items():
            if key.startswith("qtail_"):
                _, leg, width = key.split("_")
                sign = -1 if leg == "both" else 1
                card["value"] += sign * 100e-9 * 10e-9
                extremum = "min" if sign < 0 else "max"
                cards[f"{extremum}_{leg}_{width}"]["value"] += sign * 100e-9
        rc, report = self.grade()
        self.assertEqual(rc, 6)
        for leg, charge in (("up", 1), ("dn", -1), ("both", -1)):
            self.assertIn(f"{leg}_200 tail charge {charge} fC with ±0 fC", report)
        self.assertNotIn("late excursion beyond idle", report)
        self.assertNotIn("K7 UP failed", report)
        self.assertNotIn("K7 DN failed", report)

    def test_post_dn_recovery_cannot_cancel_isolated_tails(self):
        corner = next(c for c in self.env["corners"] if c["process"] == "mos_ss")
        cards = {m["name"]: m for m in corner["measurements"]}
        # The review's behavioral pump has zero quiescent leakage. Recovery
        # from the long DN pulse biases the historical K3 average to 11.5112 nA.
        # Subtracting that current for 13 ns would hide a +0.147 fC tail.
        old_leak = cards["i_leak"]["value"]
        cards["i_leak"]["value"] = 11.5112e-9
        cards["i_pulse_idle_min"]["value"] = cards["i_pulse_idle_max"]["value"] = 0
        for key, card in cards.items():
            if key.startswith("q_"):
                card["value"] -= old_leak * 5e-9
            elif key.startswith("qtail_"):
                card["value"] = 0.147e-15
            elif key.startswith("min_"):
                card["value"] = 5e-9
            elif key.startswith("max_"):
                card["value"] = 22e-9
        rc, report = self.grade()
        self.assertEqual(rc, 6, report)
        self.assertIn("up_200 tail charge 0.147 fC", report)
        self.assertNotIn("late excursion beyond idle", report)
        self.assertNotIn("K3 leakage", report)

        # K3 still grades the historical sample on its own.
        cards["i_leak"]["value"] = 120e-9
        _, report = self.grade()
        self.assertIn("K3 leakage 120.0 nA", report)

    def test_tail_needs_margin_for_idle_reference_uncertainty(self):
        corner = next(c for c in self.env["corners"] if c["process"] == "mos_ss")
        cards = {m["name"]: m for m in corner["measurements"]}
        cards["i_pulse_idle_min"]["value"] -= 4e-9
        cards["i_pulse_idle_max"]["value"] += 4e-9
        rc, report = self.grade()
        self.assertEqual(rc, 0, report)
        self.assertIn("±0.052 fC", report)

        # The nominal 0.075 fC tail fits. The worst-case 0.127 fC does not.
        cards["qtail_up_131"]["value"] += 0.075e-15
        cards["max_up_131"]["value"] += 10e-9
        rc, report = self.grade()
        self.assertEqual(rc, 6, report)
        self.assertIn("up_131 tail charge 0.075 fC with ±0.052 fC", report)
        self.assertNotIn("K7 UP failed", report)

    def test_missing_or_inverted_idle_range_is_incomplete(self):
        cards = self.env["corners"][0]["measurements"]
        high = next(m for m in cards if m["name"] == "i_pulse_idle_max")
        high["value"] -= 1e-9
        rc, report = self.grade("--up-open")
        self.assertEqual(rc, 6, report)
        self.assertIn("incomplete (K6)", report)
        self.assertIn("inverted pulse idle current range", report)
        cards.remove(high)
        rc, report = self.grade("--pulse-sweep")
        self.assertEqual(rc, 6, report)
        self.assertIn("incomplete (K6)", report)
        self.assertIn("i_pulse_idle_max", report)

    def test_single_leg_and_simultaneous_tail_allowances(self):
        corner = next(c for c in self.env["corners"] if c["process"] == "mos_tt")
        cards = {m["name"]: m for m in corner["measurements"]}
        # A uniform 0.200 fC tail fits the DN budget (0.221 fC) and shifts B.
        for width in (88, 131, 200, 208, 300, 500):
            cards[f"qtail_dn_{width}"]["value"] -= 0.2e-15
            cards[f"min_dn_{width}"]["value"] -= 20e-9
        rc, report = self.grade()
        self.assertEqual(rc, 0, report)
        self.assertIn("| DN | +17 | 11.072 | -0.100 |", report)

        # The same charge exceeds the weaker-leg budget (0.183 fC) for BOTH.
        cards["qtail_both_200"]["value"] -= 0.2e-15
        cards["min_both_200"]["value"] -= 20e-9
        rc, report = self.grade()
        self.assertEqual(rc, 6)
        self.assertIn("both_200 tail charge -0.2 fC with ±0 fC", report)

    def test_subbudget_tails_can_reverse_the_extended_fit(self):
        corner = next(c for c in self.env["corners"] if c["process"] == "mos_tt")
        cards = {m["name"]: m for m in corner["measurements"]}
        # The two DN tails are individually under its 0.221 fC allowance.
        # Together they change the endpoint charge difference by 0.24 fC.
        cards["qtail_dn_88"]["value"] += 0.12e-15
        cards["max_dn_88"]["value"] += 12e-9
        cards["qtail_dn_500"]["value"] -= 0.12e-15
        cards["min_dn_500"]["value"] -= 12e-9
        rc, report = self.grade()
        self.assertEqual(rc, 6)
        self.assertIn("K7 DN failed through +17 ns", report)
        self.assertNotIn("K7 DN failed through +4 ns", report)
        self.assertIn("| DN | +17 | 11.654 |", report)

        # The converse also fails: a tail cannot repair an out-of-budget short fit.
        cards["q_dn_88"]["value"] -= 0.12e-15
        cards["q_dn_500"]["value"] += 0.12e-15
        rc, report = self.grade()
        self.assertEqual(rc, 6)
        self.assertIn("K7 DN failed through +4 ns", report)
        self.assertNotIn("K7 DN failed through +17 ns", report)

    def test_endpoint_at_zero_requires_a_response_in_the_correcting_direction(self):
        cards = {m["name"]: m for m in self.env["corners"][0]["measurements"]}
        for dn, up, expected_rc in ((0, 0.1e-15, 0), (-0.1e-15, 0, 0), (0, 0, 6), (0.1e-15, -0.1e-15, 6)):
            with self.subTest(dn=dn, up=up):
                for cycle in (32, 61, 62, 63, 64):
                    cards[f"qcycle_200_dn_{cycle}"]["value"] = dn
                    cards[f"qcycle_200_up_{cycle}"]["value"] = up
                rc, report = self.grade()
                self.assertEqual(rc, expected_rc, report)

    def test_periodic_charge_includes_tail_below_late_current_threshold(self):
        cards = {m["name"]: m for m in self.env["corners"][0]["measurements"]}
        # A 100 nA tail from +5 to +15 ns is outside the single-event integral
        # and below the late-excursion threshold. Repetition adds 1 fC per cycle.
        tail_current = 100e-9
        cards["max_both_200"]["value"] += tail_current
        cards["qtail_both_200"]["value"] += tail_current * 10e-9
        for key, card in cards.items():
            if key.startswith("qcycle_200_"):
                card["value"] += tail_current * 10e-9
        rc, report = self.grade()
        self.assertEqual(rc, 6, report)
        self.assertIn("K8 200 ps: equal-width charge exceeds", report)
        self.assertNotIn("late excursion beyond idle", report)

    def test_periodic_charge_must_settle(self):
        cards = {m["name"]: m for m in self.env["corners"][0]["measurements"]}
        # All endpoint signs are correct, but charge drifts by 0.01 fC.
        cards["qcycle_88_up_32"]["value"] += 0.01e-15
        rc, report = self.grade()
        self.assertEqual(rc, 6, report)
        self.assertIn("K8 88 ps: unsettled", report)

    def test_single_events_alone_cannot_satisfy_the_pulse_gate(self):
        for corner in self.env["corners"]:
            cards = corner["measurements"]
            cards[:] = [m for m in cards if not m["name"].startswith("qcycle_")]
        rc, report = self.grade("--pulse-sweep")
        self.assertEqual(rc, 6, report)
        self.assertIn("incomplete (K6)", report)
        self.assertIn("qcycle_200_up_64", report)

    def test_absent_late_window_is_incomplete(self):
        cards = self.env["corners"][0]["measurements"]
        cards.remove(next(m for m in cards if m["name"] == "min_both_200"))
        rc, report = self.grade()
        self.assertEqual(rc, 6, report)
        self.assertIn("incomplete (K6)", report)
        self.assertIn("min_both_200", report)

    def test_missing_tail_integral_cannot_establish_a_dut_or_control_result(self):
        cards = self.env["corners"][0]["measurements"]
        cards.remove(next(m for m in cards if m["name"] == "qtail_up_200"))
        for mode in ("--pulse-sweep", "--up-open"):
            with self.subTest(mode=mode):
                rc, report = self.grade(mode)
                self.assertEqual(rc, 6)
                self.assertIn("incomplete (K6)", report)
                self.assertIn("qtail_up_200", report)
                self.assertNotIn("DETECTED", report)

    def test_missing_corner_is_incomplete(self):
        self.env["corners"].pop()
        rc, report = self.grade()
        self.assertEqual(rc, 6, report)
        self.assertIn("incomplete (K6)", report)

    def test_archive_uses_300_ps_reference_and_cannot_satisfy_new_gate(self):
        self.env = json.loads((BENCH / "results/20261106T182524Z/cp.envelope.json").read_text())
        rc, report = self.grade()
        self.assertEqual(rc, 0, report)
        self.assertIn("UP 2.43 fC (I × 300 ps = 2.74 fC)", report)
        rc, report = self.grade("--pulse-sweep")
        self.assertEqual(rc, 6, report)
        self.assertIn("incomplete (K6)", report)

    def test_control_requires_complete_up_failure_at_all_corners(self):
        rc, report = self.grade("--up-open")
        self.assertEqual(rc, 6, report)
        self.assertIn("control: MISSED", report)
        for corner in self.env["corners"]:
            cards = corner["measurements"]
            leak = next(m["value"] for m in cards if m["name"] == "i_leak")
            for m in cards:
                if m["name"].startswith("q_up_"):
                    m["value"] = leak * 5e-9
        rc, report = self.grade("--up-open")
        self.assertEqual(rc, 0, report)
        self.assertIn("RESULT: FAIL", report)
        self.assertIn("control: DETECTED", report)

        self.env["corners"].pop()
        rc, report = self.grade("--up-open")
        self.assertEqual(rc, 6)
        self.assertNotIn("DETECTED", report)


class PulseDeck(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name)
        (out / "decks").mkdir()
        (out / "requests").mkdir()
        deck = out / "decks/cp_bench.spice"
        deck.write_text((BENCH / "decks/cp_body.spice").read_text())
        req = out / "requests/cp.base.request.json"
        shutil.copy(BENCH / "requests" / req.name, req)
        subprocess.run([sys.executable, "-I", str(BENCH / "pulses.py"), str(out)], check=True)
        self.waveforms = {}
        for pin, points in re.findall(r"Vshort_(up|dn) [^\n]+\n((?:\+ [^\n]+\n)+)", deck.read_text()):
            # The final point holds the source low after the last pulse.
            events = {}
            for a, b, c, d in re.findall(r"\+ (\d+)p 0 (\d+)p 1 (\d+)p 1 (\d+)p 0", points):
                start, high, fall, end = map(int, (a, b, c, d))
                self.assertEqual((high - start, end - fall), (80, 80))
                events[start] = ((fall + end) - (start + high)) / 2
            self.waveforms[pin] = events
        self.request = json.loads(req.read_text())
        self.cards = {m["name"]: m["spice"] for m in self.request["measurements"]}

    def test_pulse_idle_range_uses_pre_drive_window_and_preserves_k3(self):
        for op in ("min", "max"):
            name = f"i_pulse_idle_{op}"
            self.assertEqual(self.cards[name], f".meas tran {name} {op} i(Vo) from=25n to=35n")
        self.assertEqual(self.cards["i_leak"], ".meas tran i_leak avg i(Vo) from=105n to=115n")

    def test_half_amplitude_widths_and_windows_on_the_generated_sources(self):
        for leg in ("up", "dn", "both"):
            widths = [88, 131, 200, 208] if leg == "both" else [88, 131, 200, 208, 300, 500]
            for width in widths:
                suffix = f"{leg}_{width}"
                window = re.search(r"from=(\d+)n to=(\d+)n", self.cards[f"q_{suffix}"])
                begin, end = map(int, window.groups())
                start_ns = begin + 1
                self.assertEqual(end, start_ns + 4)
                for pin in ("up", "dn"):
                    self.assertEqual(self.waveforms[pin].get(start_ns * 1000), width if leg in (pin, "both") else None)
                for op in ("min", "max"):
                    self.assertIn(f"{op} i(Vo) from={end}n to={start_ns + 17}n", self.cards[f"{op}_{suffix}"])
                self.assertEqual(self.cards[f"qtail_{suffix}"],
                                 f".meas tran qtail_{suffix} integ i(Vo) from={end}n to={start_ns + 17}n")

    def test_periodic_windows_and_offsets_on_the_generated_sources(self):
        # Read the actual measurement cards and PWL half-amplitude widths.
        # Every sampled integral must cover exactly one of 64 driven periods.
        for width in (88, 131, 200, 208):
            for extension, offset in (("dn", -20), ("equal", 0), ("up", 20)):
                prefix = f"qcycle_{width}_{extension}_"
                windows = {}
                for cycle in (32, 61, 62, 63, 64):
                    card = self.cards[prefix + str(cycle)]
                    window = re.fullmatch(r"\.meas tran \w+ integ i\(Vo\) from=(\d+)n to=(\d+)n", card)
                    self.assertIsNotNone(window, card)
                    begin, end = map(int, window.groups())
                    self.assertEqual(end - begin, 1)
                    windows[cycle] = begin
                train_start = windows[32] - 31
                self.assertTrue(all(begin == train_start + cycle - 1 for cycle, begin in windows.items()))
                for cycle in range(64):
                    begin_ps = (train_start + cycle) * 1000
                    rises = {}
                    for pin, advance in (("up", max(offset, 0)), ("dn", max(-offset, 0))):
                        events = [(t, w) for t, w in self.waveforms[pin].items() if begin_ps <= t < begin_ps + 1000]
                        self.assertEqual(len(events), 1)
                        t, w = events[0]
                        self.assertEqual(w, width + advance)
                        self.assertLess(t + w + 80, begin_ps + 1000)
                        rises[pin] = t
                    self.assertEqual(rises["dn"] - rises["up"], offset)
                stop_ns = int(self.request["analysis"]["args"].split()[1].removesuffix("n"))
                self.assertLessEqual(train_start + 64, stop_ns)
