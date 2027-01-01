"""Issue #557, mixed loop comparison. No simulator or PDK required."""

import contextlib
import gzip
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BENCH = Path(__file__).resolve().parents[2] / "lock-assert"
PARTIAL = BENCH / "results/20270101T183116Z-bypass"
sys.path.insert(0, str(BENCH))
sys.path.insert(0, str(PARTIAL / "partial"))
import bypass_probe as bp  # noqa: E402
import loop_preview  # noqa: E402
import waveform  # noqa: E402

STAGED = BENCH / "results/20270101T134232Z-bypass-staged"


class StagedPair(unittest.TestCase):
    def setUp(self):
        # Preserve replay when the design moves beyond decision 0035.
        self.enterContext(mock.patch.object(bp.probe, "DETECTOR", STAGED / "control/lock_detector.spice"))


class Pair(StagedPair):
    def test_only_bypass_changes_and_both_requests_keep_the_exact_grade(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            out = Path(tmp) / "pair"
            for name in bp.probe.OSDI:
                (Path(tmp) / f"{name}.osdi").touch()
            bp.make(out, tmp)
            with self.assertRaises(FileExistsError):
                bp.make(out, tmp)
            control = Path(bp.probe.DETECTOR).read_bytes()
            candidate = (out / "bypass/lock_detector.spice").read_bytes()
            self.assertEqual((out / "control/lock_detector.spice").read_bytes(), control)
            self.assertIn(b"XTRACK s1 s2_n track VDD VSS nand2_lv", candidate)
            self.assertIn(b"XMOV VCTRL still track VDD VSS vmov_cmp", candidate)
            self.assertIn(b"XSWN vsb0 TRACK vsb VSS sg13_lv_nmos", candidate)
            self.assertIn(b"XSWP vsb0 track_b vsb VDD sg13_lv_pmos", candidate)
            self.assertIn(b"XINVTR TRACK track_b VDD VSS inv_lv", candidate)
            self.assertEqual(bp.detectors(out), (control, candidate))
            self.assertEqual(bp.detectors(out), bp.detectors(STAGED))
            requests = []
            for variant, detector in zip(bp.VARIANTS, (control, candidate)):
                root = out / variant
                loop = root / "loop"
                self.assertEqual((loop / "decks/dut/mixed_lock.spice").read_bytes(),
                                 detector + (BENCH / "dll_mixed_loop.spice").read_bytes())
                deck = (root / "sensor/decks/slew.spice").read_bytes()
                self.assertTrue(deck.startswith(detector))
                pin = b"0 " if variant == "bypass" else b""
                self.assertIn(b"Xfast vc_fast still_fast " + pin + b"vdd 0 vmov_cmp", deck)
                req = json.loads((loop / "requests/f100.request.json").read_text())
                self.assertEqual(req["backend"], "batch")
                self.assertEqual(bp.probe.par_calls(req), 0)
                self.assertEqual(req["options"].pop("save_vectors"), bp.vectors(variant))
                self.assertTrue(req["options"]["waveforms"])
                requests.append(req)
            self.assertEqual(*requests)
            (out / "bypass/lock_detector.spice").write_bytes(candidate.replace(b"XCL ", b"XOTHER "))
            with self.assertRaises(ValueError):
                bp.detectors(out)

    def check_manifest_paths(self, side):
        detector, wrapper = json.loads((side / "loop/manifest.json").read_text())["dut_netlists"]
        # Only detectors outside the checkout have absolute paths.
        self.assertEqual(Path(bp.probe.ROOT) / detector["file"], side.resolve() / "lock_detector.spice")
        self.assertEqual(wrapper["file"], "sim/lock-assert/dll_mixed_loop.spice")

    def test_archived_manifest_paths(self):
        # Exercise repo-relative detector paths even when TMPDIR is outside the checkout.
        for variant in bp.VARIANTS:
            self.check_manifest_paths(STAGED / variant)

    def test_output_reached_through_a_symlink(self):
        # Loom workers symlink TMPDIR. The link is shallower than its target,
        # so ".." steps counted on the typed path end in the wrong directory.
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            base = Path(tmp).resolve()
            for name in bp.probe.OSDI:
                (base / f"{name}.osdi").touch()
            target = base / "a/b/c/d"
            target.mkdir(parents=True)
            (base / "link").symlink_to(target, target_is_directory=True)
            bp.make(base / "link/pair", str(base))
            wrapper = BENCH / "dll_mixed_loop.spice"
            for variant in bp.VARIANTS:
                side = base / "link/pair" / variant
                detector, loop = json.loads((side / "dut.json").read_text())["netlist"]
                self.assertTrue((side / loop).samefile(wrapper))
                self.assertEqual((side / "loop/decks/dut/mixed_lock.spice").read_bytes(),
                                 (side / detector).read_bytes() + wrapper.read_bytes())
                self.check_manifest_paths(side)


class Traces(unittest.TestCase):
    def test_step_is_signed_and_at_the_conductance_crossing(self):
        wave = {"time": [0, 1, 2], "v(m.vsa)": [0.4] * 3, "v(m.vsb)": [0.415, 0.412, 0.410],
                "v(m.vsah)": [0.404] * 3, "v(m.vsal)": [0.397] * 3}
        reading = bp.tap_reading(wave, "m", 1, 0.5, 1.5)
        self.assertAlmostEqual(reading["lag_mv"], -12.)
        self.assertAlmostEqual(reading["upper_mv"], 4.)
        self.assertAlmostEqual(reading["lower_mv"], 3.)
        self.assertAlmostEqual(reading["vsb_step_mv"], -2.5)

    def test_replay_must_follow_both_loops_and_the_analog_drive(self):
        control = {"time": [0, 1], "v(vc)": [1., 0.6643]}
        candidate = dict(control, **{bp.TRACK: [1., 0.]})
        loops = {"control": control, "bypass": candidate}
        replay = {"time": [0, 1], "v(vc_control)": [1., 0.6643], "v(vc_bypass)": [1., 0.6734], "v(track)": [1., 0.]}
        with self.assertRaisesRegex(ValueError, "vc_bypass"):
            bp.check_replay_inputs(replay, loops)
        replay["v(vc_bypass)"] = [1., 0.6643]
        replay["v(track)"] = [0., 0.]
        with self.assertRaisesRegex(ValueError, "track"):
            bp.check_replay_inputs(replay, loops)

    def test_quiet_requires_remaining_in_band_and_uses_each_acquisitions_own_tail(self):
        t = list(range(100))
        vc = [0.9, 0.7, 0.706, 0.704] + [0.7] * 96
        self.assertEqual(bp.quiet(t, vc, 0, 99), 3)

    def test_conductance_decides_pulse_response_even_when_it_lags_the_flag(self):
        t = [i * 1e-11 for i in range(28)]
        s2 = [1.2] * 3 + [0.] * 4 + [1.2] * 9 + [0.] * 2 + [1.2] * 10
        g = [0.] * 8 + [2 * bp.G_ON] * 5 + [0.] * 15
        spans, pulses = bp.conduction(t, s2, g, [1e-6] * len(t), 1.2)
        self.assertEqual(len(spans), 1)
        self.assertAlmostEqual(spans[0][1] * 1e12, 125)
        self.assertEqual(len(pulses), 2)
        self.assertAlmostEqual(pulses[0]["close_ns"][0], 0.075)
        self.assertFalse(pulses[1]["close_ns"])

    def test_pwl_bounds_error_and_keeps_narrow_rail_excursion(self):
        t = [i * 1e-11 for i in range(200)]
        v = [0.6 + i * 1e-7 for i in range(200)]
        v[78] = 1.08
        v[127] += 3e-6
        knots = list(bp.knots(t, v, 1e-5))
        self.assertLess(len(knots), 10)
        x, y = zip(*knots)
        for when, actual in zip(t, v):
            self.assertAlmostEqual(waveform.sample(x, y, when), actual, delta=1e-5)


class Archive(unittest.TestCase):
    def test_restored_gzip_waveform_is_enough_to_regrade(self):
        corner = {"process": "mos_tt", "temperature_c": 27, "supply_v": {"Vdd": 1.2}}
        corner["corner_id"] = bp.probe.evidence.pvt_id(corner)
        suffix = "artifacts/mos_tt/mos_tt_1p200V_27C/waveform.raw"
        corner["artifacts"] = {"raw": f"/submitting/host/{suffix}"}
        steps = round(bp.RUN / 10e-12)
        raw = f"Variables:\n 0 time time\n 1 v(vc) voltage\nNo. Points: {steps + 1}\nValues:\n"
        raw += "".join(f"{i} {i * 10e-12!r}\n 0.6643\n" for i in range(steps + 1))
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / f"{suffix}.gz"
            archive.parent.mkdir(parents=True)
            with gzip.open(archive, "wt", compresslevel=1) as stream:
                stream.write(raw)
            wave = bp.read_wave(Path(tmp), "mos_tt", corner, {"environment": {}}, ["v(vc)"])
        self.assertEqual(set(wave["v(vc)"]), {0.6643})


class PartialPreview(unittest.TestCase):
    def test_only_the_archived_partial_envelope_is_eligible(self):
        with tempfile.TemporaryDirectory() as tmp:
            loop = Path(tmp)
            (loop / "f100.envelope.json").write_text('{"later": true}')
            with self.assertRaises(FileNotFoundError):
                loop_preview.envelope(loop)
            with gzip.open(loop / "f100.partial.envelope.json.gz", "wt") as stream:
                json.dump({"original": True}, stream)
            self.assertEqual(loop_preview.envelope(loop), {"original": True})

    @staticmethod
    def path(loop, corner, env):
        view = loop_preview.waveform_env(corner, env)
        return bp.lock_history.waveform_path(loop, "f100", corner, view["environment"]["remote"])

    def test_both_layouts_rebase_to_the_four_manifest_entries(self):
        manifest = json.loads((PARTIAL / "waveforms.manifest.json").read_text())
        paths = []
        for variant in bp.VARIANTS:
            loop = PARTIAL / variant / "loop"
            env = loop_preview.envelope(loop)
            for corner in env["corners"]:
                if corner["status"] in ("pass", "fail"):
                    path = self.path(loop, corner, env).with_suffix(".raw.gz")
                    paths.append(str(path.relative_to(bp.probe.ROOT)))
        self.assertEqual(len(paths), 4)
        self.assertCountEqual(paths, [entry["name"] for entry in manifest["entries"]])

    def test_flat_waveform_requires_its_own_resumed_job_and_companions(self):
        loop = PARTIAL / "bypass/loop"
        env = loop_preview.envelope(loop)
        corners = {c["process"]: c for c in env["corners"]}
        tt, ss = corners["mos_tt"], corners["mos_ss"]
        fleet = env["environment"]["remote"]["fleet"]
        owner = next(w for w in fleet if w and w["job_id"] == tt["job_id"])
        with mock.patch.dict(tt, job_id=ss["job_id"]), self.assertRaisesRegex(ValueError, "shard"):
            self.path(loop, tt, env)
        with mock.patch.dict(owner, resumed=False), self.assertRaisesRegex(ValueError, "resumed"):
            self.path(loop, tt, env)
        for key in ("deck", "log", "waveform"):
            with self.subTest(key=key), mock.patch.dict(tt["artifacts"], {key: ss["artifacts"][key]}):
                with self.assertRaisesRegex(ValueError, key):
                    self.path(loop, tt, env)


class Replay(StagedPair):
    """Synthetic histories with known delays. Substitute only the raw-file reader."""

    @staticmethod
    def envelope(directory, tag, corners, *decks):
        for corner in corners:
            corner.update(corner_id=bp.probe.evidence.pvt_id(corner), status="pass")
            for m in corner["measurements"]:
                m["status"] = "pass"
        hashes = [{"sha256": bp.probe._sha((directory / "decks" / d).read_bytes())} for d in decks]
        env = {"corners": corners, "corner_count": len(corners), "passed": len(corners), "failed": 0,
               "status": "pass", "environment": {"backend": {"resolved": "batch"},
                                                "netlist_sha256": hashes[0]["sha256"], "netlist_closure": hashes}}
        (directory / f"{tag}.envelope.json").write_text(json.dumps(env))

    @staticmethod
    def raw(directory, tag, corner, env, signals):
        vdd = corner["supply_v"]["Vdd"]
        instants = [0., 800., 900., 1999., 2000.]
        for at in (2, 180, 901, 905, 960, 1150):
            instants.extend([at - 0.01, at + 0.01])
        t = sorted(x * 1e-9 for x in instants)
        wave = {"time": t, **{s: [0.] * len(t) for s in signals}}
        for s in signals:
            for node, val in zip(bp.probe.SENSOR_NODES, (0.4, 0.4, 0.404, 0.396)):
                if s.endswith(f".{node})"):
                    wave[s] = [val] * len(t)
        vc = [vdd if x == 0 or 900e-9 <= x < 905e-9 else 0.6643 for x in t]
        if tag != "f100":
            wave["v(vc_control)"] = wave["v(vc_bypass)"] = vc
            wave["v(track)"] = [vdd if 901e-9 <= x < 960e-9 else 0. for x in t]
            for sensor in bp.SENSORS:
                wave[f"v(still_{sensor})"] = [vdd] * len(t)
            return wave
        wave["v(vc)"] = vc
        wave["v(vrh)"] = [vdd - x for x in wave["v(vc)"]]
        for name, s in bp.FLAGS.items():
            edges = bp.probe.crossing_series(corner, bp.RUN)[name]["times"]
            wave[s] = [vdd * bp.probe.level_at(True, edges, x) for x in t]
        if bp.TRACK in signals:
            wave[bp.TRACK] = [vdd - x for x in wave[bp.FLAGS["t_s2n"]]]
            wave[bp.channel("n", "gds")] = [2 * bp.G_ON * x / vdd for x in wave[bp.TRACK]]
        return wave

    def setUp(self):
        super().setUp()
        self.tmp = self.enterContext(tempfile.TemporaryDirectory())
        for name in bp.probe.OSDI:
            (Path(self.tmp) / f"{name}.osdi").touch()

    def make_runs(self, root):
        import test_lock_assert_probe as baseline

        with contextlib.redirect_stdout(io.StringIO()):
            bp.make(root, self.tmp)
        for v in bp.VARIANTS:
            loop, sensor = root / v / "loop", root / v / "sensor"
            request = json.loads((loop / "requests/f100.request.json").read_text())
            results = []
            for unit in request["corners"]["units"]:
                corner = baseline.synthetic_corner(1216. if v == "control" else 1160., unit["supply_v"]["Vdd"])[0]
                corner.update(process=unit["process"]["name"], temperature_c=unit["temperature_c"])
                have = bp.probe.evidence.mvals(corner)
                corner["measurements"] += [{"name": m["name"], "value": 0.} for m in request["measurements"]
                                           if m["name"] not in have]
                results.append(corner)
            self.envelope(loop, "f100", results, "tb_f100.spice", "dut/mixed_lock.spice")
            units = json.loads((sensor / "requests/slew.request.json").read_text())["corners"]["units"]
            self.envelope(sensor, "slew", [baseline.sensor_unit(u) for u in units], "slew.spice")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(bp.probe.evaluate(root / v, "timings.json"), 0)
        return units

    def test_wrong_model_sections_block_replay_and_report(self):
        root = Path(self.tmp) / "pair"
        self.make_runs(root)
        for variant, bench, tag, index, wrong in (
                ("control", "sensor", "slew", 0, "mos_ff"),
                ("bypass", "sensor", "slew", 2, "cap_wcs"),
                ("control", "loop", "f100", 1, "res_wcs"),
                ("bypass", "loop", "f100", 0, "mos_ff")):
            path = root / variant / bench / "requests" / f"{tag}.request.json"
            original = path.read_text()
            request = json.loads(original)
            # Only the selection changes. The envelope still agrees with the label and PVT.
            ss = next(u["process"] for u in request["corners"]["units"] if u["process"]["name"] == "mos_ss")
            if index == 0:
                ss["sections"][0] = wrong
            else:
                ss["sections"][index]["section"] = wrong
            path.write_text(json.dumps(request))
            for stage, output in ((True, "loop-trace.json"), (False, "comparison.json")):
                with self.subTest(variant=variant, bench=bench, wrong=wrong, stage=stage):
                    with self.assertRaisesRegex(bp.probe.ProbeError, f"{bench}/{tag}: .*mos_ss"):
                        bp.compare(root, stage=stage, output=output)
                    self.assertFalse((root / "replay").exists())
                    self.assertFalse((root / output).exists())
            path.write_text(original)

    def test_replay_and_regrade_with_and_without_bad_evidence(self):
        for case, osdi in (("inherited", ""), ("explicit", self.tmp), ("trailing-slash", self.tmp + "/")):
            with self.subTest(case=case):
                self.check_replay(Path(self.tmp) / case, osdi)

    def check_replay(self, root, osdi):
        import test_lock_assert_probe as baseline

        units = self.make_runs(root)
        with mock.patch.object(bp, "read_wave", self.raw):
            bp.compare(root, stage=True, output="loop-trace.json", osdi=osdi)
            directory = root / "replay"
            for unit in units:
                tag = unit["process"]["name"]
                deck = directory / "decks" / f"{tag}.spice"
                self.assertIn("0.6643", deck.read_text())
                self.assertIn("Xmatched vc_bypass still_matched vdd 0 vmov_control", deck.read_text())
                cards = [{"name": "capture_end", "value": bp.RUN}]
                for name in bp.SENSORS:
                    vdd = unit["supply_v"]["Vdd"]
                    cards += [baseline.series(f"t_still_{name}", True, [], vdd),
                              {"name": f"start_{name}", "value": vdd}]
                self.envelope(directory, tag, [dict(unit, process=tag, measurements=cards)], deck.name)
            bp.compare(root)
            report = json.loads((root / "comparison.json").read_text())
            ss = report["corners"]["mos_ss"]
            self.assertEqual(ss["allowance_0031_mv"], 26)
            self.assertEqual(len(ss["samples"]), 5)
            opening, = [r for r in ss["samples"] if r["event"] == "open"]
            self.assertAlmostEqual(opening["ns"], 960.)
            self.assertAlmostEqual(opening["isolated"]["bypass"]["upper_mv"], 4.)
            self.assertLess(ss["assertions"]["control"]["reenable"]["signed_margin_ns"], 0)
            self.assertGreater(ss["assertions"]["bypass"]["reenable"]["signed_margin_ns"], 0)
            with self.assertRaisesRegex(ValueError, "append-only"):
                bp.compare(root)

            path = directory / "requests" / f"{tag}.request.json"
            original = path.read_text()
            request = json.loads(original)
            preload = request["options"]["osdi_preload"]
            preload[0] = preload[1]
            path.write_text(json.dumps(request))
            with self.assertRaisesRegex(ValueError, "replay request disagrees"):
                bp.compare(root, output="wrong-model.json")
            self.assertFalse((root / "wrong-model.json").exists())
            path.write_text(original)

            deck.write_text(deck.read_text().replace("0.6643", "0.6734"))
            with self.assertRaisesRegex(ValueError, "replay deck differs"):
                bp.compare(root, output="bad.json")
            self.assertFalse((root / "bad.json").exists())
