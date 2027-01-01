"""Receiver-level classification and coverage of the #323 diagnostic (no simulator)."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "vmov-pvt-mismatch"))
import evaluate as ev
import probe


def held_unit():
    rows = {}
    for card in probe.measurements():
        name = card["name"]
        value = 1.2 if ("good" in name or "still" in name) else 0.0
        rows[name] = {"name": name, "value": value, "status": "pass"}
        if "crossings" in card:
            rows[name].update(value=0, crossings={"times": [], "edges": [], "level": 0.6, "truncated": False})
    rows["quiet_i"]["value"] = 1e-4
    unit = {"status": "pass", "engine_exit_code": 0, "supply_v": {"Vdd": 1.2},
            "measurements": list(rows.values())}
    return unit, rows


class CharacterizationTest(unittest.TestCase):
    def test_one_sided_partial_and_false_acceptance(self):
        unit, readings = held_unit()
        readings["up5_still"]["value"] = 0.65
        draw = ev.assess(unit, readings.keys())
        self.assertEqual(draw["brackets"]["up"]["status"], "lower bound only")
        self.assertTrue(draw["flags"]["missed_ge5"])
        self.assertTrue(draw["flags"]["partial"])
        self.assertTrue(draw["flags"]["stuck_high_over_ladder"])
        self.assertAlmostEqual(draw["sensor_P_W"], 1.2e-4)

    def test_non_monotonic_steps_and_pulse_width(self):
        unit, readings = held_unit()
        start = next(t for d, a, t in probe.events() if d == "up" and a == 3)
        readings["up3_good"]["value"] = 0.1
        readings["good_x"].update(value=2, crossings={
            "times": [(start+1)*1e-9, (start+4)*1e-9], "edges": ["fall", "rise"],
            "level": 0.6, "truncated": False})
        draw = ev.assess(unit, readings.keys())
        self.assertEqual(draw["brackets"]["up"]["status"], "non-monotonic")
        self.assertTrue(draw["flags"]["spurious_lt5"])
        step = next(s for s in draw["steps"] if s["direction"] == "up" and s["mV"] == 3)
        self.assertAlmostEqual(step["good_pulses"][0]["width_ns"], 3)
        self.assertFalse(draw["flags"]["stuck_high_over_ladder"])

    def test_quiet_failure_and_unsettled_recovery(self):
        unit, readings = held_unit()
        for op in ("min", "max"):
            readings[f"q0_good_{op}"]["value"] = 0
            readings[f"q0_bad_{op}"]["value"] = 1.2
            readings[f"q1_lag_{op}"]["value"] = 0.0002
        draw = ev.assess(unit, readings.keys())
        first, second = draw["steps"][:2]
        self.assertEqual(first["decision"], "quiet failure")
        self.assertFalse(first["recovered_at_centre"])
        self.assertEqual(second["decision"], "unsettled")
        self.assertEqual(draw["brackets"]["up"]["status"], "incomplete")

    def test_stuck_low_quiet_does_not_count_as_a_valid_trip(self):
        unit, readings = held_unit()
        for m in readings.values():
            if m["name"].startswith("q") and "_good_" in m["name"]:
                m["value"] = 0
            if m["name"].startswith("q") and "_bad_" in m["name"]:
                m["value"] = 1.2
        draw = ev.assess(unit, readings.keys())
        self.assertTrue(draw["flags"]["stuck_low_over_ladder"])
        self.assertIsNone(draw["flags"]["missed_ge5"])
        self.assertEqual(draw["brackets"]["up"]["status"], "incomplete")
        self.assertEqual(ev.fraction([draw, {"error": "lost draw"}], "missed_ge5"),
                         {"affected": 0, "classified": 0, "requested": 2})

    def test_all_drops_and_open_low_pulse(self):
        outcomes = [{"mV": m, "decision": "dropped"} for m in probe.LADDER]
        b = ev.bracket(outcomes)
        self.assertEqual((b["status"], b["largest_held_mV"], b["smallest_dropped_mV"]),
                         ("upper bound only", None, 1))
        pulse, = ev.pulse_widths([(10, "fall")], 700)
        self.assertIsNone(pulse["width_ns"])
        self.assertEqual(pulse["observed_low_ns"], 690)

    def test_solver_and_missing_measurements(self):
        unit, readings = held_unit()
        unit["diagnostics"] = [{"code": "convergence", "severity": "error", "message": "timestep too small"}]
        with self.assertRaisesRegex(ValueError, "timestep"):
            ev.assess(unit, readings.keys())
        unit["diagnostics"] = []
        unit["measurements"].pop()
        with self.assertRaisesRegex(ValueError, "missing"):
            ev.assess(unit, readings.keys())

    def test_missing_mc_envelope_keeps_each_draw(self):
        tag, units, mc = next(probe.stages("mismatch"))
        req = {"corners": {"units": units}, "monte_carlo": mc, "measurements": probe.measurements()}
        with TemporaryDirectory() as tmp:
            rows, problems = ev.collect(Path(tmp), tag, req, {"mode": "mismatch"})
        self.assertTrue(problems)
        self.assertEqual([r["sample_index"] for r in rows], list(range(32)))
        self.assertTrue(all("error" in r for r in rows))
        self.assertEqual(ev.summarize(rows)[0]["invalid_or_missing"], 32)

    def test_control_checks_every_observation(self):
        unit, readings = held_unit()
        one = ev.assess(unit, readings.keys())
        self.assertTrue(ev.control_verified([one, one]))
        readings["up5_good"]["value"] -= 0.001
        two = ev.assess(unit, readings.keys())
        self.assertFalse(ev.control_verified([one, two]))
        self.assertFalse(ev.control_verified([one, {"error": "timeout"}]))

    def test_expected_coverage_and_passive_extrema(self):
        for mode, count in {"smoke": 1, "nominal": 225, "passive": 120, "control": 12,
                            "mismatch": 192, "repeat": 12}.items():
            total = sum(len(us) * (mc or {}).get("n", 1) for _, us, mc in probe.stages(mode))
            self.assertEqual(total, count)
        extra = {("mos_sf", 1.32, 27, 895)}
        passive = {tag: units for tag, units, _ in probe.stages("passive", extra)}
        self.assertEqual(len(passive["passive895"]), 32)
        sections = next(probe.stages("mismatch"))[1][0]["process"]["sections"]
        self.assertEqual(sections[0], "mos_tt_mismatch")
        self.assertEqual([s["section"] for s in sections[1:]], ["res_typ_mismatch", "cap_typ_mismatch"])
