"""Simulator-free checks for the five-bias VCTRL step probe."""

import importlib.util
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from pathlib import Path

BENCH = Path(__file__).resolve().parents[2] / "lock-detector-smoke"
SIM = BENCH.parent
ADR = SIM.parent / "spec/decisions/0019-vmov-cmp-replica-threshold.md"
SPEC = importlib.util.spec_from_file_location("step_probe", BENCH / "step_probe.py")
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)
RESULTS = BENCH / "results"
BASELINE = RESULTS / "20261205T145942Z-biasstep"
REPEAT = RESULTS / "20261206T150748Z-biasstep-post340"
REPEAT_CONTROL = RESULTS / "20261205T155120Z-stepprobe"


class BiasEvidenceTests(unittest.TestCase):
    @staticmethod
    def ss_delays_ps(archive, measurement):
        envelope = json.loads((SIM / archive).read_bytes())
        return {
            corner["supply_v"]["VC"]: reading["value"] * 1e12
            for corner in envelope["corners"]
            if corner["status"] == "pass"
            for reading in corner["measurements"]
            if reading["name"] == measurement
        }

    def test_ss_bias_rationale_distinguishes_the_older_line_from_the_candidates(self):
        record = (BENCH / "results/20261206T150748Z-biasstep-post340/record.md").read_text()
        corners = record.split("**Corners.**", 1)[1].split("**Control.**", 1)[0]
        older = "delay-sanity/results/20261105T080322Z"
        sizing = "delay-sizing/results/20261114T071858Z-full"
        self.assertIn(f"{older}/record.md", corners)
        self.assertIn(f"{sizing}/record.md", corners)

        fastest = min(self.ss_delays_ps(f"{older}/1GHz_ss.envelope.json", "d8").values())
        self.assertGreater(fastest, 1000)
        self.assertIn(f"{fastest:.1f} ps", corners)

        for variant, start_v, end_v in (("a", 0.70, 0.80), ("b", 0.80, 0.90)):
            with self.subTest(variant=variant):
                sweep = self.ss_delays_ps(f"{sizing}/{variant}_1GHz_ss.envelope.json", "dr8")
                start_ps, end_ps = sweep[start_v], sweep[end_v]
                self.assertGreater(start_ps, 1000)
                self.assertLess(end_ps, 1000)
                crossing_v = start_v + (end_v - start_v) * (start_ps - 1000) / (start_ps - end_ps)
                self.assertIn(f"{crossing_v:.2f} V ({variant})", corners)

    def test_candidate_voltages_cite_unlocked_loop_runs(self):
        candidate = ADR.read_text().split("**Candidate lock voltages.**", 1)[1].split("\n- ", 1)[0]
        for bench in ("false-lock", "lock-time"):
            with self.subTest(bench=bench):
                archive = f"{bench}/results/20261207T145221Z"
                self.assertIn(f"{archive}/record.md", candidate)
                envelope = json.loads((SIM / archive / "f100.envelope.json").read_bytes())
                values = {
                    corner["process"]: {reading["name"]: reading.get("value") for reading in corner["measurements"]}
                    for corner in envelope["corners"]
                }
                self.assertEqual(set(values), {"mos_tt", "mos_ss", "mos_ff"})
                for corner in values.values():
                    self.assertGreater(corner["perr"], 0.02)
                ss = values["mos_ss"]
                self.assertIn(f"{ss['vcmin']:.4f}", candidate)
                self.assertIn(f"{ss['vcmax']:.4f} V", candidate)


class StepProbeTests(unittest.TestCase):
    def test_translated_deck_keeps_quiet_interval_and_returns_to_centre(self):
        deck = probe.deck("0783", "* test netlist\n", "new")
        self.assertTrue(deck.startswith("* test netlist\n"))
        self.assertIn("PWL(0 0.7830 100n 0.7830 100.2n 0.7860", deck)
        self.assertIn("1300n 0.7830 1400n 0.7830 1400.2n 0.7840", deck)
        self.assertIn("2500.2n 0.7830 2600n 0.7830)", deck)
        self.assertIn("XGN vdd vdd stillg badg vdd 0 nand3_lv", deck)

    def test_request_inherits_control_and_adds_late_gate_cards(self):
        path = BENCH / "results/20261124T024845Z-stepprobe/requests/vmov_step.request.json"
        reference = json.loads(path.read_bytes())
        req = probe.request("0895", reference, "new")
        self.assertEqual(req["corners"], reference["corners"])
        self.assertEqual(req["netlist"], "../decks/vmov_step_0895.spice")
        self.assertEqual(req["analysis"]["args"], "20p 2600n")
        self.assertEqual(reference["analysis"]["args"], "20p 1300n")
        cards = {m["name"]: m for m in req["measurements"]}
        self.assertEqual(len(cards), 196)
        for card in reference["measurements"]:
            self.assertEqual(cards[card["name"]], card)
        crossing = cards["badg_x50_s24_up4mV"]["crossings"]
        self.assertEqual((crossing["from"], crossing["to"]), ("2501n", "2595n"))
        self.assertEqual(crossing["level"], {"frac_of": "Vdd", "fraction": 0.5})
        self.assertTrue(all(s.startswith("@OSDI_DIR@/") for s in req["options"]["osdi_preload"]))

    def test_record_tables_from_in_memory_envelopes(self):
        # Supply-scaled readings for a held edge, a partial swing at exactly 1 %,
        # and a full drop. The half-rail crossing times are in seconds.
        def envelope(first_min):
            corners = []
            for process, supply, temp in (("mos_tt", 1.20, 27), ("mos_ss", 1.08, 125), ("mos_ff", 1.32, -40)):
                values = {
                    "still_quiet_95n": supply,
                    "stillg_quiet_95n": supply,
                    "badg_quiet_95n": 0.0,
                    "goodg_quiet_95n": supply,
                }
                crossings = []
                for index, size in probe.EDGES:
                    edge = probe.step_tag(index, size)
                    fraction = {1: first_min, 2: 0.01, 3: 0.0}.get(index, 1.0)
                    dropped = index == 3
                    values.update(
                        {
                            f"still_min_{edge}": fraction * supply,
                            f"still_end_s{index:02d}": supply,
                            f"stillg_min_{edge}": fraction * supply,
                            f"badg_max_{edge}": supply if dropped else 0.0,
                            f"badg_end_s{index:02d}": 0.0,
                            f"goodg_min_{edge}": 0.1 * supply if dropped else supply,
                        }
                    )
                    for node in ("still", "badg"):
                        directions = ["fall", "rise"] if node == "still" else ["rise", "fall"]
                        crossings.append(
                            {
                                "name": f"{node}_x50_{edge}",
                                "status": "pass",
                                "value": 2 if dropped else 0,
                                "crossings": {
                                    "times": [303e-9, (308 if node == "still" else 307) * 1e-9]
                                    if dropped
                                    else [],
                                    "edges": directions if dropped else [],
                                    "truncated": False,
                                },
                            }
                        )
                corners.append(
                    {
                        "process": process,
                        "supply_v": {"Vdd": supply},
                        "temperature_c": temp,
                        "status": "pass",
                        "measurements": [
                            {"name": k, "value": v, "status": "pass"} for k, v in values.items()
                        ] + crossings,
                    }
                )
            return {
                "status": "pass",
                "environment": {
                    "remote": {"job_id": "example", "client_launched_at": "2026-12-01T12:00:00Z"},
                    "netlist_sha256": "digest",
                    "netlist_identity": "sensor",
                },
                "corners": corners,
            }

        env = envelope(0.99)
        run = {tag: probe.envelope_data(env) for tag, _, _ in probe.CENTRES}
        pre = {tag: probe.envelope_data(envelope(0.5)) for tag, _, _ in probe.CENTRES}
        control = deepcopy(env)
        names = {"still_quiet_95n"}
        for i, size in probe.EDGES[:12]:
            names.update((f"still_min_{probe.step_tag(i, size)}", f"still_end_s{i:02d}"))
        for corner in control["corners"]:
            corner["measurements"] = [m for m in corner["measurements"] if m["name"] in names]

        lines = probe.table_lines(run, control, pre, "346")
        self.assertIn(
            "| +3 mV (s01) | 99.0 H (pre-#340 P) | 99.0 H (pre-#340 P) | 99.0 H (pre-#340 P) |", lines
        )
        self.assertIn("| −3 mV (s02) | 1.0 P | 1.0 P | 1.0 P |", lines)
        self.assertIn("| −3 mV (s03) | <1 D · 5.0 ns | <1 D · 5.0 ns | <1 D · 5.0 ns |", lines)
        self.assertIn("| 0.783 V | ss | 3 mV | 1 / 4 | 3.0 | 5.0 | 1.00 |", lines)
        self.assertTrue(any("15 of 360 edges (pre-#340 15)" in line and "P→H 15" in line for line in lines))

    def test_crossing_cards_require_a_complete_pulse_of_the_expected_polarity(self):
        env = json.loads((REPEAT / "vmov_step_0600.envelope.json").read_bytes())
        tt = env["corners"][0]
        cards = {m["name"]: m for m in tt["measurements"]}
        for node, times_ns, directions, diagnostic in (
            ("still", [102, 111, 114], ["rise", "fall", "rise"], "unsupported pulse sequence"),
            ("still", [102, 111], ["rise", "fall"], "unsupported pulse sequence"),
            ("badg", [102, 111], ["fall", "rise"], "unsupported pulse sequence"),
            ("badg", [102], ["rise"], "unsupported pulse sequence"),
            ("badg", [102, 105, 111, 114], ["rise", "fall", "rise", "fall"], "unsupported pulse sequence"),
            ("still", [114, 111], ["fall", "rise"], "unordered crossing times"),
            ("still", [100.5, 111], ["fall", "rise"], "outside the capture window"),
            ("still", [102, 111], ["fall"], "invalid crossing times, directions or count"),
        ):
            with self.subTest(node=node, times_ns=times_ns, directions=directions):
                name = f"{node}_x50_s01_up3mV"
                card = cards[name]
                original = deepcopy(card)
                card["value"] = len(times_ns)
                card["crossings"].update(times=[t / 1e9 for t in times_ns], edges=directions)
                with self.assertRaisesRegex(ValueError, f"mos_tt: {name} .*{diagnostic}"):
                    probe.envelope_data(env)
                card.update(original)

    def test_envelope_and_unit_status_are_required_even_with_complete_measurements(self):
        env = json.loads((REPEAT / "vmov_step_0600.envelope.json").read_bytes())
        for record, diagnostic in ((env, "envelope status"), (env["corners"][0], "mos_tt: corner status")):
            with self.subTest(diagnostic=diagnostic):
                record["status"] = "error"
                with self.assertRaisesRegex(ValueError, diagnostic):
                    probe.envelope_data(env)
                record["status"] = "pass"

    def test_archive_checks_and_stale_evidence(self):
        control = RESULTS / "20261124T024845Z-stepprobe"
        digest = "5bb219ec885d7159f3b736f7d31b9fd43408bd1713161f5583974dbaebf9f627"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            netlist = root / "lock_detector.spice"
            # The original single-centre control embeds the exact pre-#340 netlist.
            raw = (control / "decks/vmov_step.spice").read_bytes()
            netlist.write_bytes(raw.split(b"\n* vmov_cmp VCTRL step probe body ", 1)[0])
            args = [
                "--reference",
                str(control),
                "--netlist",
                str(netlist),
                "--sha256",
                digest,
                "--archive-format",
                "276",
            ]
            with redirect_stdout(io.StringIO()):
                self.assertEqual(probe.main([str(BASELINE), *args, "--check"]), 0)
                scratch = root / "generated"
                self.assertEqual(probe.main([str(scratch), *args]), 0)
            for path in scratch.glob("*/*"):
                self.assertEqual(path.read_bytes(), (BASELINE / path.relative_to(scratch)).read_bytes())

            # Exercise the repeat on *only* its data, independent of the working design netlist.
            netlist.write_bytes(
                (REPEAT / "decks/vmov_step_0600.spice")
                .read_bytes()
                .split(b"\n* vmov_cmp VCTRL step probe body ", 1)[0]
            )
            shutil.copytree(
                REPEAT, root / "repeat", ignore=shutil.ignore_patterns("artifacts", "*.py", "__pycache__")
            )
            args = [
                str(root / "repeat"),
                "--reference",
                str(REPEAT_CONTROL),
                "--compare",
                str(BASELINE),
                "--netlist",
                str(netlist),
                "--archive-format",
                "346",
                "--sha256",
                "1ee0e3e6da1f4f9f94c22eff667975d307bca933349aa9bc46d785347508de36",
                "--check",
            ]
            with redirect_stdout(io.StringIO()):
                self.assertEqual(probe.main(args), 0)
            for rel, original, changed in (
                ("record.md", b"| +3 mV (s01) |", b"| +3 mV (s03) |"),
                ("requests/vmov_step_0783.request.json", b"20p 2600n", b"10p 2600n"),
                ("vmov_step_1000.envelope.json", b'"netlist_sha256": "', b'"netlist_sha256": "wrong'),
                ("decks/vmov_step_0600.spice", b"Cl still 0 20f", b"Cl still 0 21f"),
            ):
                with self.subTest(rel=rel):
                    path = root / "repeat" / rel
                    data = path.read_bytes()
                    altered = data.replace(original, changed, 1)
                    self.assertNotEqual(data, altered)
                    path.write_bytes(altered)
                    with redirect_stderr(io.StringIO()):
                        self.assertEqual(probe.main(args), 3)
                    self.assertEqual(path.read_bytes(), altered)
                    path.write_bytes(data)

            for option, archive, filename, card_name in (
                (None, REPEAT, "vmov_step_0600.envelope.json", "still_x50_s01_up3mV"),
                ("--compare", BASELINE, "vmov_step_0600.envelope.json", "still_x50_s01_up3mV"),
                ("--reference", REPEAT_CONTROL, "vmov_step.envelope.json", "still_min_s01_up3mV"),
            ):
                with self.subTest(input=option or "repeat"):
                    bad_args = args.copy()
                    directory = root / "repeat"
                    if option:
                        directory = root / option[2:]
                        shutil.copytree(archive, directory, ignore=shutil.ignore_patterns("artifacts"))
                        bad_args[bad_args.index(option) + 1] = str(directory)
                    path = directory / filename
                    original = path.read_bytes()
                    env = json.loads(original)
                    corner = env["corners"][0]
                    card = next(m for m in corner["measurements"] if m["name"] == card_name)
                    self.assertEqual(card["status"], "pass")
                    if "x50" in card_name:
                        self.assertEqual(card.pop("crossings")["times"], [])
                        path.write_text(json.dumps(env))
                        with redirect_stderr(io.StringIO()) as err:
                            self.assertEqual(probe.main(bad_args), 3)
                        self.assertIn(f"mos_tt: {card_name} is missing crossing data", err.getvalue())
                    env.update(status="error", passed=2, errored=1)
                    corner["status"] = "error"
                    card.update(status="error", value=None)
                    path.write_text(json.dumps(env))
                    with redirect_stderr(io.StringIO()) as err:
                        self.assertEqual(probe.main(bad_args), 3)
                    self.assertIn(f"mos_tt: {card_name} has measurement status 'error'", err.getvalue())
                    path.write_bytes(original)

            netlist.write_bytes(b"unverified design\n")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(probe.main(args), 3)
