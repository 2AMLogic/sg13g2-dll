"""The vmov_cmp trip-threshold probe (issue #542): deck, request and evaluation. Nothing simulates."""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(os.path.dirname(HERE))
BENCH = os.path.join(SIM, "lock-detector-smoke")
NETLIST = os.path.join(SIM, "..", "design", "netlist", "lock_detector.spice")
# The #539 export: its sensor still buffers the flags with inv_lv.
OLD = os.path.join(
    BENCH, "results", "20261231T220452Z-rampfix", "decks", "flat.spice"
)

sys.path.insert(0, BENCH)
_SPEC = importlib.util.spec_from_file_location(
    "lock_detector_thr_probe", os.path.join(BENCH, "thr_probe.py")
)
probe = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(probe)

REDUCED_SET = [("mos_tt", 1.2, 27), ("mos_ss", 1.08, 125), ("mos_ff", 1.32, -40)]


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def envelope(deck, names, trip=lambda name, bias: 3e-3, drop=3e-3):
    meas = []
    for name in names:
        for bias in probe.BIASES:
            t = probe.tag(name, bias)
            for key, value in (
                ("thp", trip(name, bias)),
                ("thn", -trip(name, bias)),
                ("irt", drop),
                ("irb", drop),
                ("vsal", bias - 0.3),
            ):
                meas.append({"name": f"{key}_{t}", "value": value, "unit": "V", "status": "pass"})
    return {
        "status": "pass",
        "environment": {
            "netlist_sha256": hashlib.sha256(deck).hexdigest(),
            "remote": {"job_id": "klt-sim-000000000000"},
        },
        "corners": [
            {
                "corner_id": f"{p}/{v:.3f}V/{t}C",
                "process": p,
                "supply_v": {"Vdd": v},
                "temperature_c": t,
                "status": "pass",
                "measurements": meas,
            }
            for p, v, t in REDUCED_SET
        ],
    }


class Deck(unittest.TestCase):
    def test_the_low_pass_becomes_an_offset_source_and_nothing_else_changes(self):
        netlist = read(NETLIST)
        body = probe.probe_subckt("after", netlist)
        self.assertTrue(
            body.startswith(".subckt vmov_after VCTRL STILL VDD VSS vsah vsa vsal del\n")
        )
        self.assertNotIn("XRL", body)
        self.assertNotIn("XCL", body)
        self.assertEqual(body.count("Edel vsb vsb0 del 0 1\n"), 1)
        original = netlist[netlist.index(".subckt vmov_cmp") :]
        original = original[: original.index(".ends") + len(".ends")]
        kept = [ln for ln in original.splitlines()[1:] if not ln.startswith(("XRL", "XCL"))]
        self.assertEqual(
            [ln for ln in body.splitlines()[1:] if not ln.startswith("Edel")], kept
        )

    def test_a_sensor_without_the_expected_filter_is_refused(self):
        netlist = read(NETLIST).replace("XCL vsb VSS", "XCX vsb VSS")
        with self.assertRaises(ValueError):
            probe.probe_subckt("x", netlist)
        with self.assertRaises(ValueError):
            probe.probe_subckt("x", ".subckt other A B\n.ends\n")

    def test_one_copy_per_dut_and_bias_on_a_shared_sweep_source(self):
        duts = {"before": ("old.spice", read(OLD)), "after": ("new.spice", read(NETLIST))}
        text = probe.deck(duts)
        self.assertEqual(text.count("Vdel del 0 0\n"), 1)
        for name in duts:
            for bias in probe.BIASES:
                t = probe.tag(name, bias)
                self.assertIn(f"Vc_{t} c_{t} 0 {bias:.3f}\n", text)
                self.assertIn(
                    f"X{t} c_{t} st_{t} vdd 0 h_{t} m_{t} l_{t} del vmov_{name}\n", text
                )
        # The #539 sensor instantiates inv_lv; the leaf is copied once.
        self.assertEqual(text.count(".subckt inv_lv "), 1)
        self.assertEqual(
            [(n, p) for n, p, _ in probe.deck_duts(text)],
            [("before", "old.spice"), ("after", "new.spice")],
        )
        digest = hashlib.sha256(read(NETLIST).encode("utf-8")).hexdigest()
        self.assertEqual(probe.deck_duts(text)[1][2], digest)
        self.assertEqual(probe.deck_from_archive(text, list(duts)), text)
        self.assertEqual(probe.deck_from_archive(text + "R1 a b 1\n", list(duts)), "")

    def test_tags_name_the_bias_in_millivolts(self):
        self.assertEqual(probe.tag("after", 0.895), "after_0895")
        self.assertEqual(probe.tag("after", 1.0), "after_1000")


class Request(unittest.TestCase):
    def test_a_settled_sweep_at_the_reduced_set_with_five_readings_per_copy(self):
        req = probe.request(["before", "after"], "/osdi")
        self.assertEqual(req["analysis"], {"kind": "dc", "args": "Vdel -8m 8m 0.02m"})
        self.assertEqual(req["netlist"], "../decks/thr.spice")
        self.assertEqual(
            [(u["process"]["name"], u["supply_v"]["Vdd"], u["temperature_c"])
             for u in req["corners"]["units"]],
            REDUCED_SET,
        )
        names = [m["name"] for m in req["measurements"]]
        self.assertEqual(len(names), 2 * len(probe.BIASES) * 5)
        self.assertEqual(len(set(names)), len(names))
        by_name = {m["name"]: m["spice"] for m in req["measurements"]}
        self.assertEqual(
            by_name["thp_after_0895"], ".meas dc thp_after_0895 when v(x_after_0895)=0 fall=1"
        )
        self.assertEqual(
            by_name["thn_after_0895"], ".meas dc thn_after_0895 when v(x_after_0895)=0 rise=1"
        )
        self.assertEqual(
            by_name["irt_before_0600"], ".meas dc irt_before_0600 find v(dt_before_0600) at=0"
        )

    def test_run_settings_are_the_bench_defaults_and_no_ramp_request_is_built(self):
        """Issue #552: the sweep's request is its own, not an edited flat-ramp request."""
        rp = probe.rp
        ramp = rp.request("flat", "/osdi")
        with contextlib.ExitStack() as stack:
            for name in ("request", "pwl", "violation_edges"):
                stack.enter_context(
                    mock.patch.object(
                        rp, name, side_effect=AssertionError(f"ramp_probe.{name} was used")
                    )
                )
            req = probe.request(["before", "after"], "/osdi")
        self.assertEqual(list(req), list(ramp))
        for key in ("engine", "netlist_source", "models", "options", "corners"):
            with self.subTest(key=key):
                self.assertEqual(req[key], ramp[key])
        self.assertFalse([m["name"] for m in req["measurements"] if "crossings" in m])


class MakeAndEvaluate(unittest.TestCase):
    def cli(self, *argv):
        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            return probe.main(list(argv))

    def staged(self, tmp, **kw):
        out = os.path.join(tmp, "thr")
        self.assertEqual(
            self.cli("make", out, "--osdi-dir", "/osdi", "--dut", f"before={OLD}",
                     "--dut", f"after={NETLIST}"),
            0,
        )
        with open(os.path.join(out, "decks", "thr.spice"), "rb") as fh:
            deck = fh.read()
        with open(os.path.join(out, "thr.envelope.json"), "w", encoding="utf-8") as fh:
            json.dump(envelope(deck, ["before", "after"], **kw), fh)
        return out

    def test_make_refuses_to_overwrite_and_needs_named_duts(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.staged(tmp)
            self.assertEqual(
                self.cli("make", out, "--osdi-dir", "/osdi", "--dut", f"after={NETLIST}"), 2
            )
            self.assertEqual(
                self.cli("make", os.path.join(tmp, "b"), "--osdi-dir", "/osdi",
                         "--dut", f"Bad-Name={NETLIST}"),
                2,
            )

    def test_evaluate_writes_one_record_per_dut_corner_and_bias_and_the_spread(self):
        def trip(name, bias):
            return 3e-3 * (1 + (bias - 0.6) if name == "before" else 1.0)

        with tempfile.TemporaryDirectory() as tmp:
            out = self.staged(tmp, trip=trip)
            self.assertEqual(self.cli("evaluate", out), 0)
            result = json.loads(read(os.path.join(out, "thresholds.json")))
            self.assertEqual(len(result["records"]), 2 * 3 * len(probe.BIASES))
            self.assertEqual([d["name"] for d in result["duts"]], ["before", "after"])
            spread = {(s["dut"], s["corner_id"]): s for s in result["spread_over_bias"]}
            self.assertAlmostEqual(
                spread[("before", "mos_tt/1.200V/27C")]["trip_max_over_min"], 1.4
            )
            self.assertAlmostEqual(
                spread[("after", "mos_ss/1.080V/125C")]["trip_max_over_min"], 1.0
            )
            first = result["records"][0]
            self.assertEqual(first["vctrl_v"], 0.6)
            self.assertAlmostEqual(first["trip_vctrl_falling_v"], 3e-3)
            self.assertAlmostEqual(first["trip_vctrl_rising_v"], -3e-3)
            # Append-only.
            self.assertEqual(self.cli("evaluate", out), 2)
            self.assertEqual(self.cli("evaluate", out, "--output", "again.json"), 0)

    def test_evaluate_rejects_another_deck_a_missing_corner_or_a_missing_reading(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.staged(tmp)
            path = os.path.join(out, "thr.envelope.json")
            good = json.loads(read(path))
            for label, edit in (
                ("deck", lambda e: e["environment"].update(netlist_sha256="0" * 64)),
                ("corner", lambda e: e["corners"].pop()),
                ("reading", lambda e: e["corners"][0]["measurements"][0].update(value=None)),
                ("card", lambda e: e["corners"][1]["measurements"].pop()),
            ):
                with self.subTest(case=label):
                    env = json.loads(json.dumps(good))
                    edit(env)
                    with open(path, "w", encoding="utf-8") as fh:
                        json.dump(env, fh)
                    self.assertEqual(self.cli("evaluate", out), 2)
                    self.assertFalse(os.path.exists(os.path.join(out, "thresholds.json")))


if __name__ == "__main__":
    unittest.main()
