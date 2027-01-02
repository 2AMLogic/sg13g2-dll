"""sim/mc-spacing: the record from manifest and envelopes, on synthetic draws (issue #173).

    python3 -I -m unittest discover -s sim/harness/tests -p test_mc_spacing_summarize.py

Nothing here simulates: the bench is built for real (requests and manifest), and
every envelope is written from a table of tap delays.
"""
import hashlib
import importlib.util
import json
import os
import stat
import statistics
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import dllbench  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
BENCH = os.path.join(ROOT, "sim", "mc-spacing")
SUMMARIZE = os.path.join(BENCH, "summarize.py")

_spec = importlib.util.spec_from_file_location("mc_spacing_summarize", SUMMARIZE)
summary = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(summary)

AXES = ("vic", "vton", "vtdis", "vtre", "vtclk")
# The two slow-corner control draws of sim/mc-spacing/results/20261210T100000Z: the
# line held at its minimum-delay preset, T8 3561 ps after REF.
PARKED = [274.0, 544.0, 804.0, 1065.0, 1433.0, 1587.0, 1848.0, 2109.0, 3561.0]
PARKED_VC = (1.07444, 1.08546, 0.0110244, 2.56775, -0.000190579)
LOCKED_VC = (0.84, 0.842, 0.002, 0.0, 1.0)
GDS_SHA = hashlib.sha256((Path(ROOT) / "layout/dll_top/dll_top.gds").read_bytes()).hexdigest()


def locked(i):
    """A locked draw: T0 at REF, T8 one period later, every adjacent spacing 125 ps + 0.1 ps x a_i."""
    a = (-1.5, -0.5, 0.5, 1.5)[i % 4]
    return ([k * 125.0 + a * k * 0.1 for k in range(9)],) + LOCKED_VC


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def envelope(out, tag, rows):
    """A `klt sim` Monte Carlo envelope for built request `tag`: one corner per row
    (taps in ps, vcmin, vcmax, vcpp, perr, lock_end[, {"absent": names, "drift": ps}]) of
    `rows`, and the per-measurement rollup klt writes over the draws."""
    req = load(os.path.join(out, "requests", f"{tag}.request.json"))
    grid = req["corners"]
    proc = grid["process"][0]["name"]
    temp = grid["temperature_c"][0]
    supply = {a: grid["supply_v"][a][0] for a in grid["supply_v"]}
    corners, names = [], None
    for i, row in enumerate(rows):
        taps, vcmin, vcmax, vcpp, perr, lock_end = row[:6]
        extra = row[6] if len(row) > 6 else {}
        s = {f"s{k}": taps[k] * 1e-12 for k in range(9)}
        v = dict(s)
        for k in range(8):
            v[f"sp{k}"] = s[f"s{k + 1}"] - s[f"s{k}"]
        v.update(perr=perr, vcmin=vcmin, vcmax=vcmax, vcpp=vcpp, lock_end=lock_end, ic_seen=supply["vic"],
                 tclk_edge=5e-11, rail_hi=supply["Vdd"] - vcmin, rail_lo=vcmin, d8_01=s["s8"], d8_64=s["s8"] + extra.get("drift", 0.0) * 1e-12)
        v.update({f"{a}_seen": supply[a] for a in AXES[1:]})
        names = sorted(v)
        corners.append({"corner_id": f"{proc}/{temp:g}C/mc{i}", "process": proc, "supply_v": supply, "temperature_c": temp,
                        "status": "pass", "runtime_s": 1000.0 + i, "diagnostics": [],
                        "monte_carlo": {"sample_index": i, "seed": 1119341404 + 34269255 * i, "seed_scope": "per_corner"},
                        "measurements": [{"name": n, "value": None if n in extra.get("absent", ()) else v[n],
                                          "status": "absent" if n in extra.get("absent", ()) else "pass"} for n in names]})
    measurements = []
    for n in names:
        xs = [m["value"] for c in corners for m in c["measurements"] if m["name"] == n and m["value"] is not None]
        measurements.append({"name": n, "unit": "", "status": "pass", "limits": None,
                             "monte_carlo": {"n": len(xs), "mean": statistics.mean(xs) if xs else None,
                                             "stddev": statistics.stdev(xs) if len(xs) > 1 else 0.0}})
    env = {"schema_version": 4, "status": "pass", "corner_count": len(corners), "passed": len(corners), "failed": 0,
           "errored": 0, "inconclusive": 0, "corners": corners, "measurements": measurements,
           "environment": {"engine": "ngspice", "engine_version": "47", "engine_host": "worker",
                           "backend": {"resolved": "batch", "source": "env", "requested": "batch"},
                           "monte_carlo": dict(req["monte_carlo"]),
                           "remote": {"job_ids": [f"klt-sim-{i:012x}" for i in range(len(corners))],
                                      "fleet": [{"provider": "aws-batch-fleet", "job_id": f"klt-sim-{i:012x}",
                                                 "instance_type": "m7i.4xlarge", "lifecycle": "spot"}
                                                for i in range(len(corners))]}}}
    with open(os.path.join(out, f"{tag}.envelope.json"), "w", encoding="utf-8") as fh:
        json.dump(env, fh)


class Record(unittest.TestCase):
    def run_record(self, mc, envelopes, strip_extraction=False, edit_envelope=None):
        """(exit code, record text) of a bench built with `mc` overrides and `envelopes`."""
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "run")
            dllbench.build(BENCH, out, os.path.join(BENCH, "dut.json"), 1e9, 0.02, 5, "/osdi", mc=mc)
            if strip_extraction:
                path = os.path.join(out, "manifest.json")
                manifest = load(path)
                manifest.pop("dut_extracted_from")
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(manifest, fh)
            for tag, rows in envelopes.items():
                envelope(out, tag, rows)
                if edit_envelope:
                    path = os.path.join(out, f"{tag}.envelope.json")
                    env = load(path)
                    edit_envelope(env)
                    with open(path, "w", encoding="utf-8") as fh:
                        json.dump(env, fh)
            err = sys.stderr
            sys.stderr = open(os.devnull, "w")
            try:
                code = summary.main(out)
            finally:
                sys.stderr.close()
                sys.stderr = err
            with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
                return code, fh.read()

    def test_locked_draws_give_the_sigma_of_every_spacing_with_its_interval(self):
        envs = {}
        for c in ("ss", "tt", "ff"):
            envs[f"f100_{c}"] = [locked(i) for i in range(4)]
            envs[f"f100_{c}_ctl"] = [locked(0), locked(0)]
        code, text = self.run_record({"n": 4}, envs)
        self.assertEqual(code, 0, text[text.index("## Problems"):] if "## Problems" in text else "")
        self.assertIn("**Simulated, post-layout extracted.**", text)
        self.assertIn(f"`layout/dll_top/dll_top.gds` sha256 `{GDS_SHA}`", text)
        self.assertEqual(text.count("| sp0 | 125.00 | 0.129 | 0.073 .. 0.525 |"), 3)
        self.assertEqual(text.count("| worst abs error vs T/8 | 0.10 | 0.058 | 0.033 .. 0.235 |"), 3)
        self.assertEqual(text.count("; locked: 4; not locked: 0"), 3)
        self.assertEqual(text.count("negative control: 2 identical draws, spread exactly 0 over all"), 3)
        # The real staged extraction includes both CT8 and Ccc_T8_VSS.
        self.assertIn("T4 98.9, T5 9.6, T6 9.8, T7 9.9, T8 159.6 fF: the fan-out taps T4 and T8 carry 10.7x and 17.2x", text)

    def test_unlocked_draws_are_counted_listed_and_read(self):
        row = (PARKED,) + PARKED_VC
        code, text = self.run_record({"n": 2, "control_n": 2, "corners": ["ss"]}, {"f100_ss": [row, row], "f100_ss_ctl": [row, row]})
        self.assertEqual(code, 1)
        self.assertIn("draws: 2; locked: 0; not locked: 2 -- mc0 (perr 256.78 % > 2 %, vc pp 11.02 mV >= 5 mV); "
                      "mc1 (perr 256.78 % > 2 %, vc pp 11.02 mV >= 5 mV)", text)
        self.assertIn("| mc0 | 1119341404 | 3561.0 | 3.56 | 0.0 | 256.78 | 1.0744 | 1.0855 | 11.02 | yes | low | "
                      "270.0 / 260.0 / 261.0 / 368.0 / 154.0 / 261.0 / 261.0 / 1452.0 | 1000 |", text)
        self.assertIn("Every draw sat at its start preset through the window (VCTRL = 1.080 V, the rail selected by "
                      "s1_min_rail). T8 sits 3561 ps after REF, "
                      "3.56 periods of the 1000 ps period.", text)
        self.assertNotIn("| sp0 |", text)
        self.assertIn("- f100_ss: 0 locked draw(s): no sigma", text)
        self.assertIn("negative control: 2 identical draws, spread exactly 0 over all", text)
        self.assertIn("f100_ss_ctl: 0 of 2 control draws locked", text)
        self.assertNotIn("negative control sigma", text)
        self.assertIn("- f100_ss: mismatch-on Monte Carlo shows zero spread in every measurement", text)

    def test_a_draw_that_left_its_preset_is_not_read_as_parked(self):
        parked = (PARKED,) + PARKED_VC
        steering = (PARKED, 0.70, 0.76, 0.03, 2.5, -0.0002)
        code, text = self.run_record({"n": 2, "control": False, "corners": ["ss"]}, {"f100_ss": [parked, steering]})
        self.assertNotIn("Every draw sat at its start preset", text)
        self.assertIn("| mc1 | 1153610659 | 3561.0 | 3.56 | 0.0 | 250.00 | 0.7000 | 0.7600 | 30.00 | no | low |", text)

    def test_draws_that_left_the_preset_are_read_as_steered(self):
        tt = ([185.859, 356.772, 510.572, 656.353, 922.108, 994.925, 1164.05, 1340.08, 1635.26], 0.97588, 0.986032, 0.0101525, 0.635259,
              0.00054, {"drift": -12.5})
        code, text = self.run_record({"n": 1, "control": False, "corners": ["tt"]}, {"f100_tt": [tt]})
        self.assertIn("| mc0 | 1119341404 | 1635.3 | 1.64 | -12.5 | 63.53 | 0.9759 | 0.9860 | 10.15 | no | low | "
                      "170.9 / 153.8 / 145.8 / 265.8 / 72.8 / 169.1 / 176.0 / 295.2 | 1000 |", text)
        self.assertIn("No draw sat at its start preset: VCTRL ended at 0.9759..0.9860 V against the 1.200 V preset, and T8 sits 1635 ps "
                      "after REF, 1.64 periods, in the final window of the 2 us run.", text)
        self.assertNotIn("Every draw sat at its start preset", text)

    def test_a_mixed_request_gets_neither_reading(self):
        parked = (PARKED,) + PARKED_VC
        steering = (PARKED, 0.70, 0.76, 0.03, 2.5, -0.0002)
        code, text = self.run_record({"n": 2, "control": False, "corners": ["ss"]}, {"f100_ss": [parked, steering]})
        self.assertNotIn("sat at its start preset", text)

    def test_a_one_draw_probe_states_that_it_has_no_sigma(self):
        code, text = self.run_record({"n": 1, "control": False, "corners": ["tt"]}, {"f100_tt": [locked(0)]})
        self.assertEqual(code, 1)
        self.assertIn("draws: 1; locked: 1; not locked: 0", text)
        self.assertIn("No spacing sigma for this request: 1 locked draw(s)", text)
        self.assertIn("- f100_tt: 1 locked draw(s): no sigma", text)
        self.assertNotIn("zero spread in every measurement", text)

    def test_partial_or_wrong_draws_cannot_qualify_spacing(self):
        mc = {"n": 4, "control": False, "corners": ["tt"]}
        rows = {"f100_tt": [locked(i) for i in range(4)]}
        for name, edit, expected in (
            ("empty", lambda cs: cs.clear(), "missing requested unit"),
            ("short", lambda cs: cs.pop(), "missing requested unit"),
            ("duplicate index", lambda cs: cs[0]["monte_carlo"].update(sample_index=1), "duplicate unit"),
            ("unknown index", lambda cs: cs[0]["monte_carlo"].update(sample_index=4), "unexpected unit"),
            ("wrong supply", lambda cs: cs[0]["supply_v"].update(Vdd=1.08), "unexpected unit"),
            ("wrong process", lambda cs: cs[0].update(process="mos_ss_mismatch"), "unexpected unit"),
            ("wrong temperature", lambda cs: cs[0].update(temperature_c=125), "unexpected unit"),
        ):
            with self.subTest(name=name):
                def truncate_or_replace(env):
                    edit(env["corners"])
                    env["passed"] = env["corner_count"] = len(env["corners"])
                    env["environment"]["monte_carlo"]["n"] = len(env["corners"])
                code, text = self.run_record(mc, rows, edit_envelope=truncate_or_replace)
                self.assertEqual(code, 1)
                self.assertIn(expected, text)
                self.assertIn("missing requested unit", text)
                self.assertNotIn("| sp0 |", text)

    def test_unlocked_identical_control_fails_alongside_valid_mismatch_draws(self):
        parked = (PARKED,) + PARKED_VC
        code, text = self.run_record({"n": 4, "corners": ["tt"]},
                                     {"f100_tt": [locked(i) for i in range(4)], "f100_tt_ctl": [parked, parked]})
        self.assertEqual(code, 1)
        self.assertIn("| sp0 |", text)
        self.assertIn("f100_tt_ctl: 0 of 2 control draws locked", text)
        self.assertIn("negative control: 2 identical draws, spread exactly 0", text)

    def test_a_draw_missing_a_spacing_is_not_locked(self):
        code, text = self.run_record({"n": 2, "control": False, "corners": ["tt"]},
                                     {"f100_tt": [locked(0), locked(1) + ({"absent": ("sp3", "s4")},)]})
        self.assertIn("draws: 2; locked: 1; not locked: 1 -- mc1 (spacings not all measured)", text)
        self.assertIn("- f100_tt: 1 locked draw(s): no sigma", text)

    def test_two_locked_draws_have_a_sigma_but_no_stated_interval(self):
        code, text = self.run_record({"n": 2, "control": False, "corners": ["tt"]}, {"f100_tt": [locked(0), locked(1)]})
        self.assertIn("| sp0 | 124.90 | 0.071 | n/a |", text)
        self.assertIn("- f100_tt: sigma interval of sp0 not statable at n = 2", text)

    def test_a_control_with_spread_is_a_problem(self):
        code, text = self.run_record({"n": 2, "control_n": 2, "corners": ["tt"]},
                                     {"f100_tt": [locked(0), locked(1)], "f100_tt_ctl": [locked(0), locked(1)]})
        self.assertIn("- f100_tt_ctl: negative control sigma(sp0)=", text)
        self.assertIn(", expected exactly 0", text)
        self.assertIn("negative control: 2 draws, spread up to", text)

    def test_without_an_extraction_the_record_is_not_post_layout(self):
        code, text = self.run_record({"n": 2, "control": False, "corners": ["tt"]}, {"f100_tt": [locked(0), locked(1)]},
                                     strip_extraction=True)
        self.assertIn("**Simulated.**", text)
        self.assertNotIn("post-layout extracted", text)
        self.assertIn("- the DUT descriptor records no extraction: not a post-layout result", text)
        self.assertNotIn("Capacitance to the substrate net", text)

    def test_a_request_without_an_envelope_is_a_problem(self):
        code, text = self.run_record({"n": 2, "control": False, "corners": ["tt"]}, {})
        self.assertIn("- f100_tt: no envelope (not submitted, or klt sim failed before reporting; see f100_tt.stderr)", text)


class Capacitance(unittest.TestCase):
    def test_tap_capacitance_sums_the_taps_capacitors_to_the_substrate_net(self):
        with tempfile.TemporaryDirectory() as tmp:
            deck = os.path.join(tmp, "dut.spice")
            with open(deck, "w") as fh:
                fh.write("CT0 T0 vsubs 8.767376e-15\n"
                         "Ccc_T0_VDD T0 VDD 8.067e-18\n"
                         "CT4 T4 vsubs 9.5898998e-14\n"
                         "CT8 T8 VSS 1.53441013e-13\n"
                         "C_101 $101 vsubs 2.415455e-14\n")
            cap = summary.tap_capacitance(deck)
        self.assertAlmostEqual(cap["T0"], 8.767376)
        self.assertAlmostEqual(cap["T4"], 95.898998)
        self.assertAlmostEqual(cap["T8"], 153.441013)
        self.assertEqual(cap["T1"], 0.0)


def make_stub_pdk(tmp):
    pin = load(os.path.join(ROOT, "sim", "pdk.json"))
    pdk_root = os.path.join(tmp, "pdk")
    base = os.path.join(pdk_root, pin["variant"])
    os.makedirs(base, exist_ok=True)
    with open(os.path.join(base, ".fetched-version"), "w", encoding="utf-8") as fh:
        fh.write(pin["release_tag"] + "\n")
    for rel in pin["installed_tree_must_contain"]:
        target = os.path.join(base, rel)
        if os.path.splitext(rel)[1]:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb"):
                pass
        else:
            os.makedirs(target, exist_ok=True)
    return pdk_root


def make_stub_klt(tmp):
    bin_dir = os.path.join(tmp, "bin")
    os.makedirs(bin_dir, exist_ok=True)
    log_path = os.path.join(tmp, "klt.log")
    script = os.path.join(bin_dir, "klt")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(
            "#!/usr/bin/env python3\n"
            "import json, os, sys\n"
            "with open(os.environ['STUB_KLT_LOG'], 'a', encoding='utf-8') as log:\n"
            "    log.write(' '.join(sys.argv[1:]) + '\\n')\n"
            "args = sys.argv[1:]\n"
            "if '--report-out' in args:\n"
            "    report = args[args.index('--report-out') + 1]\n"
            "    os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)\n"
            "    with open(report, 'w', encoding='utf-8') as out:\n"
            "        json.dump({'schema_version': 4, 'status': 'pass', 'corner_count': 0, 'passed': 0, "
            "'corners': [], 'measurements': [], 'environment': {}}, out)\n"
        )
    os.chmod(script, os.stat(script).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return bin_dir, log_path


def make_two_state_bench(tmp):
    repo_dir = os.path.join(tmp, "repo")
    sim_dir = os.path.join(repo_dir, "sim")
    bench_dir = os.path.join(sim_dir, "mc-spacing")
    os.makedirs(bench_dir)
    os.symlink(os.path.join(ROOT, "reuse.lock.json"), os.path.join(repo_dir, "reuse.lock.json"))
    os.symlink(os.path.join(ROOT, "layout"), os.path.join(repo_dir, "layout"))
    for name in ("harness", "dut", "check-pins.sh", "pdk.json", "corners.json"):
        os.symlink(os.path.join(ROOT, "sim", name), os.path.join(sim_dir, name))
    for name in ("run.sh", "summarize.py", "delay_range.py", "dut.json"):
        os.symlink(os.path.join(BENCH, name), os.path.join(bench_dir, name))
    cfg = load(os.path.join(BENCH, "bench.json"))
    cfg["start_states"] = ["s1_min_rail", "s3_mid"]
    with open(os.path.join(bench_dir, "bench.json"), "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=2)
    return bench_dir


class RequestUnits(unittest.TestCase):
    def test_scheduled_units_matches_coverage_across_grid_shapes(self):
        with tempfile.TemporaryDirectory() as tmp:
            defaults_out = os.path.join(tmp, "defaults")
            dllbench.build(BENCH, defaults_out, os.path.join(BENCH, "dut.json"), 1e9, 0.02, 5, "/osdi")
            self.assertEqual(summary.scheduled_units(defaults_out), 102)

            probe_out = os.path.join(tmp, "probe")
            dllbench.build(
                BENCH,
                probe_out,
                os.path.join(BENCH, "dut.json"),
                1e9,
                0.02,
                5,
                "/osdi",
                mc={"n": 1, "corners": ["tt", "ff"], "control": False},
            )
            self.assertEqual(summary.scheduled_units(probe_out), 2)

            two_state_bench = make_two_state_bench(tmp)
            two_state_out = os.path.join(tmp, "two_state")
            dllbench.build(
                two_state_bench,
                two_state_out,
                os.path.join(two_state_bench, "dut.json"),
                1e9,
                0.02,
                5,
                "/osdi",
                mc={"n": 32, "corners": ["tt"], "control": False},
            )
            self.assertEqual(summary.scheduled_units(two_state_out), 64)
            empty_env = {"corners": [], "environment": {}}
            missing = [
                p for p in summary.request_coverage(two_state_out, "f100_tt", empty_env)
                if "missing requested unit" in p
            ]
            self.assertEqual(len(missing), 64)

            two_state_ctl_out = os.path.join(tmp, "two_state_ctl")
            dllbench.build(
                two_state_bench,
                two_state_ctl_out,
                os.path.join(two_state_bench, "dut.json"),
                1e9,
                0.02,
                5,
                "/osdi",
                mc={"n": 30, "corners": ["tt"]},
            )
            self.assertEqual(summary.scheduled_units(two_state_ctl_out), 64)

            proc = subprocess.run(
                [sys.executable, "-I", SUMMARIZE, "--count-units", two_state_out],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout.strip(), "64")

            units_req = {
                "corners": {
                    "units": [
                        {"process": "mos_tt", "temperature_c": 27, "supply_v": {"Vdd": 1.2}},
                        {"process": "mos_ss", "temperature_c": 125, "supply_v": {"Vdd": 1.08}},
                    ]
                },
            }
            self.assertEqual(len(summary.request_units(units_req)), 2)
            units_req["monte_carlo"] = {"n": 4}
            self.assertEqual(len(summary.request_units(units_req)), 8)

            empty_out = os.path.join(tmp, "empty")
            os.makedirs(os.path.join(empty_out, "requests"))
            with self.assertRaises(FileNotFoundError):
                summary.scheduled_units(empty_out)
            bad = subprocess.run(
                [sys.executable, "-I", SUMMARIZE, "--count-units", empty_out],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bad.returncode, 1)


class FleetGuard(unittest.TestCase):
    def run_runner(self, bench_dir, extra_env):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        pdk_root = make_stub_pdk(tmp.name)
        bin_dir, log_path = make_stub_klt(tmp.name)
        out = os.path.join(tmp.name, "results")
        env = {k: v for k, v in os.environ.items() if not k.startswith("MCSPACING_")}
        env.update(
            {
                "PDK": "ihp-sg13g2",
                "PDK_ROOT": pdk_root,
                "PATH": bin_dir + os.pathsep + env.get("PATH", ""),
                "STUB_KLT_LOG": log_path,
                "MCSPACING_RESULTS_DIR": out,
            }
        )
        env.update(extra_env)
        proc = subprocess.run(
            ["bash", os.path.join(bench_dir, "run.sh")],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        calls = []
        if os.path.isfile(log_path):
            with open(log_path, encoding="utf-8") as fh:
                calls = [line.strip() for line in fh if line.strip()]
        record_path = os.path.join(out, "record.md")
        record = Path(record_path).read_text(encoding="utf-8") if os.path.isfile(record_path) else ""
        return proc, calls, record

    def test_two_start_states_refuses_64_units_before_submit_and_accepts_exact_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench_dir = make_two_state_bench(tmp)
            base_env = {
                "MCSPACING_MC_CORNERS": "tt",
                "MCSPACING_MC_N": "32",
                "MCSPACING_MC_NO_CONTROL": "1",
            }
            refused, calls, _ = self.run_runner(bench_dir, base_env)
            self.assertEqual(refused.returncode, 2, refused.stderr)
            self.assertIn("REFUSED -- 64 extracted-netlist units", refused.stderr)
            self.assertIn("Set MCSPACING_CONFIRM_UNITS=64.", refused.stderr)
            self.assertEqual(calls, [])

            wrong, calls, _ = self.run_runner(bench_dir, {**base_env, "MCSPACING_CONFIRM_UNITS": "32"})
            self.assertEqual(wrong.returncode, 2, wrong.stderr)
            self.assertIn("REFUSED -- 64 extracted-netlist units", wrong.stderr)
            self.assertEqual(calls, [])

            cleared, calls, record = self.run_runner(bench_dir, {**base_env, "MCSPACING_CONFIRM_UNITS": "64"})
            self.assertNotEqual(cleared.returncode, 2, cleared.stderr)
            self.assertNotIn("REFUSED", cleared.stderr)
            self.assertEqual(len(calls), 1)
            self.assertIn("f100_tt.request.json", calls[0])
            self.assertEqual(record.count("missing requested unit"), 64)

    def test_two_start_states_counts_control_draws_in_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench_dir = make_two_state_bench(tmp)
            base_env = {"MCSPACING_MC_CORNERS": "tt", "MCSPACING_MC_N": "30"}
            refused, calls, _ = self.run_runner(bench_dir, base_env)
            self.assertEqual(refused.returncode, 2, refused.stderr)
            self.assertIn("REFUSED -- 64 extracted-netlist units", refused.stderr)
            self.assertIn("Set MCSPACING_CONFIRM_UNITS=64.", refused.stderr)
            self.assertEqual(calls, [])

            cleared, calls, record = self.run_runner(bench_dir, {**base_env, "MCSPACING_CONFIRM_UNITS": "64"})
            self.assertNotEqual(cleared.returncode, 2, cleared.stderr)
            self.assertNotIn("REFUSED", cleared.stderr)
            self.assertEqual(len(calls), 2)
            self.assertEqual(record.count("missing requested unit"), 64)

    def test_results_dir_is_literal_not_a_glob_pattern(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench_dir = make_two_state_bench(tmp)
            sibling = os.path.join(tmp, "run1")
            literal = os.path.join(tmp, "run[1]")
            built, calls, _ = self.run_runner(
                bench_dir,
                {
                    "MCSPACING_RESULTS_DIR": sibling,
                    "MCSPACING_BUILD_ONLY": "1",
                    "MCSPACING_MC_CORNERS": "tt",
                    "MCSPACING_MC_N": "1",
                    "MCSPACING_MC_NO_CONTROL": "1",
                },
            )
            self.assertEqual(built.returncode, 0, built.stderr)
            self.assertEqual(summary.scheduled_units(sibling), 2)
            refused, calls, _ = self.run_runner(
                bench_dir,
                {
                    "MCSPACING_RESULTS_DIR": literal,
                    "MCSPACING_MC_CORNERS": "tt",
                    "MCSPACING_MC_N": "32",
                    "MCSPACING_MC_NO_CONTROL": "1",
                },
            )
            self.assertEqual(refused.returncode, 2, refused.stderr)
            self.assertIn("REFUSED -- 64 extracted-netlist units", refused.stderr)
            self.assertEqual(calls, [])

    def test_threshold_of_60_units_clears_without_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench_dir = make_two_state_bench(tmp)
            proc, calls, _ = self.run_runner(
                bench_dir,
                {
                    "MCSPACING_MC_CORNERS": "tt",
                    "MCSPACING_MC_N": "30",
                    "MCSPACING_MC_NO_CONTROL": "1",
                },
            )
            self.assertNotEqual(proc.returncode, 2, proc.stderr)
            self.assertNotIn("REFUSED", proc.stderr)
            self.assertEqual(len(calls), 1)

    def test_committed_defaults_require_102_unit_confirmation(self):
        refused, calls, _ = self.run_runner(BENCH, {})
        self.assertEqual(refused.returncode, 2, refused.stderr)
        self.assertIn("REFUSED -- 102 extracted-netlist units", refused.stderr)
        self.assertIn("Set MCSPACING_CONFIRM_UNITS=102.", refused.stderr)
        self.assertEqual(calls, [])

        cleared, calls, record = self.run_runner(BENCH, {"MCSPACING_CONFIRM_UNITS": "102"})
        self.assertNotEqual(cleared.returncode, 2, cleared.stderr)
        self.assertNotIn("REFUSED", cleared.stderr)
        self.assertEqual(len(calls), 6)
        self.assertEqual(record.count("missing requested unit"), 102)

    def test_two_unit_probe_clears_without_confirmation(self):
        proc, calls, record = self.run_runner(
            BENCH,
            {
                "MCSPACING_MC_N": "1",
                "MCSPACING_MC_CORNERS": "tt,ff",
                "MCSPACING_MC_NO_CONTROL": "1",
            },
        )
        self.assertNotEqual(proc.returncode, 2, proc.stderr)
        self.assertNotIn("REFUSED", proc.stderr)
        self.assertEqual(len(calls), 2)
        self.assertEqual(record.count("missing requested unit"), 2)

    def test_open_loop_delay_range_path_remains_unchanged(self):
        proc, calls, _ = self.run_runner(
            BENCH,
            {
                "MCSPACING_DELAY_RANGE": "1",
                "MCSPACING_DELAY_RANGE_CORNERS": "mos_tt",
                "MCSPACING_DELAY_RANGE_NO_CONTROL": "1",
            },
        )
        self.assertNotEqual(proc.returncode, 2, proc.stderr)
        self.assertNotIn("REFUSED", proc.stderr)
        self.assertEqual(len(calls), 1)
        self.assertIn("delay_range.request.json", calls[0])


class PicosecondCells(unittest.TestCase):
    """The draw table's picosecond cells are the harness's dllbench.fmt_ps, not a copy kept here (issue #540)."""

    def cells(self, vals):
        head = [c.strip() for c in summary.DRAW_HEAD[0].split("|")[1:-1]]
        return dict(zip(head, summary.draw_row(1e-9, {"ic": {"vic": 0.5}}, {"corner_id": "c0"}, vals), strict=True))

    def test_the_draw_row_renders_missing_zero_and_fractional_delays(self):
        cells = self.cells({"s8": 125.06e-12, "sp1": 0.0, **{f"sp{k}": 125.06e-12 for k in range(2, summary.SPACINGS)}})
        self.assertEqual(cells["T8 after REF (ps)"], "125.1")
        self.assertEqual(cells["sp0 .. sp7 (ps)"], " / ".join(["-", "0.0"] + ["125.1"] * (summary.SPACINGS - 2)))
        self.assertEqual(self.cells({})["T8 after REF (ps)"], "-")

    def test_every_picosecond_cell_of_the_draw_row_follows_the_harness_formatter(self):
        with mock.patch.object(dllbench, "fmt_ps", lambda x: "PS"):
            cells = self.cells({})
        self.assertEqual(cells["T8 after REF (ps)"], "PS")
        self.assertEqual(cells["sp0 .. sp7 (ps)"], " / ".join(["PS"] * summary.SPACINGS))
        self.assertFalse(hasattr(summary, "_ps"))


if __name__ == "__main__":
    unittest.main()
