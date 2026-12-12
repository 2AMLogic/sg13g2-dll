"""dll_top smoke gates are graded from the envelope, in order, with attribution.

`sim/dll-top-smoke/summarize.py` grades the closed-loop start-up of `dll_top`
(issue #58) from min/max/avg measurements that always exist, so a corner where
nothing happens still grades: the gates were fixed here before the first
recorded run, and a gate that fails names the first stage that stopped the
loop. The grader is pure (measurement dict in, verdict out), so it is checked
on synthetic corners without a simulator.
"""

import importlib.util
import os
import unittest

SIM = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SUMMARIZE = os.path.join(SIM, "dll-top-smoke", "summarize.py")

_spec = importlib.util.spec_from_file_location("dll_top_smoke_summarize", SUMMARIZE)
smoke = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(smoke)

T = 1e-9

# A corner that starts, locks and reports LOCK: every gate's passing values.
LOCKED = {
    "rst_min_a": 0.0, "rst_min_b": 0.0, "rst_min_c": 0.0, "rst_min_late": 0.0, "rst_max_late": 0.0,
    "rst_max_20_60": 0.0, "rst_max_60_120": 0.0, "rst_max_120_300": 0.0,
    "over_max_early": 0.0, "b_up_max_early": 0.0, "a_up_max_early": 1.0, "a_dn_max_early": 0.0,
    "over_max_late": 0.0, "refm_min_late": 0.0, "refm_max_late": 1.0,
    "t8_max_late": 1.0, "t8_min_late": 0.0, "vc_max_late": 0.621, "vc_min_late": 0.620,
    "vcn_min_late": 0.620 / 1.2, "vcn_max_late": 0.621 / 1.2,
    "lock_min_late": 1.0, "lock_max_all": 1.0, "i_vdd_late": 1.5e-3,
}
for n in (5, 10, 20, 40, 60, 80, 90, 100, 150, 200, 250, 297):
    LOCKED[f"d8_c{n}"] = T


def corner(**override):
    values = dict(LOCKED)
    values.update(override)
    return values


class Gates(unittest.TestCase):
    def test_a_locked_corner_passes_every_gate(self):
        result = smoke.grade(corner())
        self.assertEqual([g["id"] for g in result["gates"] if not g["passed"]], [])
        self.assertEqual(result["verdict"], "PASS")
        self.assertIsNone(result["first_failure"])

    def test_every_gate_can_fail_on_its_own(self):
        # one override per gate: each must fail exactly that gate
        cases = {
            "S1": {"rst_min_a": 1.0, "rst_min_b": 1.0, "rst_min_c": 1.0},
            "S2": {"rst_max_late": 1.0},
            "S3": {"over_max_early": 1.0},
            "S4": {"refm_max_late": 0.0},
            "S5": {"d8_c297": 1.03 * T},
            "S6": {"vcn_min_late": 0.05, "vc_min_late": 0.05, "vc_max_late": 0.052, "vcn_max_late": 0.052 / 1.2},
            "S7": {"vc_max_late": 0.625, "vc_min_late": 0.615},
            "S8": {"t8_max_late": 0.0},
            "S9": {"lock_min_late": 0.0},
        }
        for gate, override in cases.items():
            with self.subTest(gate=gate):
                failed = [g["id"] for g in smoke.grade(corner(**override))["gates"] if not g["passed"]]
                self.assertEqual(failed, [gate])

    def test_a_measurement_without_a_value_is_not_graded(self):
        result = smoke.grade(corner(d8_c297=None))
        self.assertEqual(result["verdict"], "NOT-GRADED")
        self.assertIn("d8_c297", result["first_failure"]["detail"])

    def test_every_measurement_the_grader_reads_is_a_gate_input(self):
        # the grader must not read a name the request does not measure
        import json
        with open(os.path.join(SIM, "dll-top-smoke", "requests", "dll.base.request.json"), encoding="utf-8") as fh:
            measured = {m["name"] for m in json.load(fh)["measurements"]}
        self.assertEqual(sorted(smoke.MEASUREMENTS) , sorted(measured))


class Attribution(unittest.TestCase):
    def test_over_at_power_up_is_the_first_failure(self):
        result = smoke.grade(corner(rst_min_a=1.0, rst_min_b=1.0, rst_min_c=1.0, rst_min_late=1.0, over_max_early=1.0,
                                    b_up_max_early=1.0, a_up_max_early=1.0, a_dn_max_early=0.0,
                                    refm_max_late=0.0, lock_min_late=0.0, lock_max_all=0.0,
                                    vcn_min_late=0.999, vcn_max_late=1.0, vc_min_late=1.199, vc_max_late=1.2,
                                    **{f"d8_c{n}": 0.76 * T for n in (5, 10, 20, 40, 60, 80, 90, 100, 150, 200, 250, 297)}))
        self.assertEqual(result["verdict"], "FAIL")
        failure = result["first_failure"]
        self.assertEqual(failure["stage"], "supervisor.win_det")
        self.assertIn("b_up=1", failure["detail"])
        self.assertIn("a_up=1", failure["detail"])
        self.assertIn("a_dn=0", failure["detail"])

    def test_a_reset_during_acquisition_names_the_window_and_the_delay(self):
        result = smoke.grade(corner(rst_max_late=1.0, rst_max_60_120=1.0, over_max_late=1.0, lock_min_late=0.0,
                                    lock_max_all=0.0, d8_c80=0.74 * T, d8_c90=0.76 * T, d8_c100=0.52 * T,
                                    vcn_min_late=0.2, vcn_max_late=1.0, vc_min_late=0.24, vc_max_late=1.2,
                                    d8_c297=0.52 * T))
        failure = result["first_failure"]
        self.assertEqual(failure["stage"], "supervisor.win_det")
        self.assertIn("released between 5 and 6 ns", failure["detail"])
        self.assertIn("re-asserted between 60 and 120 ns", failure["detail"])
        self.assertIn("0.760 ns at cycle 90", failure["detail"])
        self.assertNotIn("ns ns", failure["detail"])

    def test_a_line_that_cannot_reach_one_period_is_named(self):
        result = smoke.grade(corner(**{f"d8_c{n}": 1.16 * T for n in (5, 10, 20, 40, 60, 80, 90, 100, 150, 200, 250)},
                                    d8_c297=1.20 * T, lock_min_late=0.0, lock_max_all=0.0,
                                    vc_min_late=0.875, vc_max_late=0.876, vcn_min_late=0.81, vcn_max_late=0.811))
        self.assertEqual(result["first_failure"]["stage"], "delay_line")
        self.assertIn("one period", result["first_failure"]["detail"])

    def test_a_rail_timeout_is_told_from_the_window_detector(self):
        result = smoke.grade(corner(rst_max_late=1.0, rst_max_20_60=1.0, over_max_late=0.0, lock_min_late=0.0,
                                    lock_max_all=0.0, d8_c297=0.9 * T))
        failure = result["first_failure"]
        self.assertEqual(failure["stage"], "supervisor.rail_timeout")
        self.assertIn("OVER", failure["detail"])


def envelope(diagnostics, values):
    """A one-corner `klt sim` envelope carrying `values` and `diagnostics`."""
    return {
        "status": "pass", "corner_count": 1, "passed": 1,
        "environment": {"engine": "ngspice", "engine_version": "47"},
        "corners": [{"corner_id": "mos_tt/1.200V/27C", "process": "mos_tt", "supply_v": {"Vdd": 1.2},
                     "temperature_c": 27, "status": "pass", "diagnostics": list(diagnostics),
                     "measurements": [{"name": k, "value": v, "status": "pass"} for k, v in values.items()]}],
    }


class Record(unittest.TestCase):
    def setUp(self):
        # the provenance block reads the PDK pin and git; neither is under test here
        self._provenance = smoke.evidence.provenance_lines
        smoke.evidence.provenance_lines = lambda root, items: ["- provenance: stub"]

    def tearDown(self):
        smoke.evidence.provenance_lines = self._provenance

    def test_no_envelope_is_a_harness_fault_not_a_failed_gate(self):
        lines, code = smoke.build_record("/nonexistent", 1)
        self.assertEqual(code, 1)
        self.assertIn("RESULT: NOT-RUN", lines)

    def test_record_says_simulated_and_names_the_gates_file(self):
        lines, _ = smoke.build_record("/nonexistent", 1)
        self.assertTrue(any("Simulated, never measured" in ln for ln in lines))

    def run_envelope(self, env):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "decks"))
            with open(os.path.join(tmp, "decks", "dll_1GHz.spice"), "w", encoding="utf-8") as fh:
                fh.write("* deck\n")
            with open(os.path.join(tmp, "dll.envelope.json"), "w", encoding="utf-8") as fh:
                json.dump(env, fh)
            return smoke.build_record(tmp, 0)

    def test_an_envelope_without_corners_is_a_harness_fault(self):
        lines, code = self.run_envelope({"status": "pass", "corner_count": 0, "passed": 0, "corners": []})
        self.assertEqual(code, 1)
        self.assertIn("RESULT: NOT-RUN", lines)
        self.assertTrue(any("no corners" in line for line in lines))

    def test_a_locked_envelope_passes_and_names_its_corner(self):
        lines, code = self.run_envelope(envelope([], LOCKED))
        self.assertEqual(code, 0)
        self.assertIn("RESULT: PASS", lines)
        self.assertTrue(any("mos_tt, Vdd 1.2 V, 27 C" in ln for ln in lines))

    def test_a_recovered_operating_point_warning_is_disclosed_not_withheld(self):
        notice = {"severity": "warning", "code": "nonconvergence", "message": "Warning: Dynamic gmin stepping failed"}
        lines, code = self.run_envelope(envelope([notice], LOCKED))
        self.assertEqual(code, 0)
        self.assertTrue(any("Dynamic gmin stepping failed" in ln for ln in lines))

    def test_an_error_diagnostic_is_a_harness_fault(self):
        error = {"severity": "error", "code": "timestep", "message": "timestep too small"}
        warning = {"severity": "warning", "code": "nonconvergence", "message": "gmin stepping failed"}
        lines, code = self.run_envelope(envelope([error, warning], LOCKED))
        self.assertEqual(code, 1)
        self.assertIn("RESULT: NOT-RUN", lines)
        self.assertTrue(any("timestep too small" in ln for ln in lines))
        self.assertTrue(any("gmin stepping failed" in ln for ln in lines))

    def test_an_unlabelled_diagnostic_is_a_harness_fault(self):
        unlabelled = {"code": "mystery", "message": "no severity recorded"}
        lines, code = self.run_envelope(envelope([unlabelled], LOCKED))
        self.assertEqual(code, 1)
        self.assertIn("RESULT: NOT-RUN", lines)
        self.assertTrue(any("no severity recorded" in ln for ln in lines))

    def test_an_info_diagnostic_is_disclosed_not_faulted(self):
        info = {
            "severity": "info",
            "code": "dc_homotopy_recovery",
            "message": "DC operating point recovered via source stepping",
            "recovered_via": "source_stepping",
        }
        lines, code = self.run_envelope(envelope([info], LOCKED))
        self.assertEqual(code, 0)
        self.assertIn("RESULT: PASS", lines)
        self.assertTrue(any("(recovered via source_stepping)" in ln for ln in lines))

    def test_an_envelope_level_error_is_a_harness_fault(self):
        lines, code = self.run_envelope({"error": {"code": "batch_no_capacity", "message": "no capacity"}})
        self.assertEqual(code, 1)
        self.assertIn("RESULT: NOT-RUN", lines)
        self.assertTrue(any("batch_no_capacity" in ln for ln in lines))


if __name__ == "__main__":
    unittest.main()
