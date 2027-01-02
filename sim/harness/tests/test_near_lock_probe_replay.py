"""The #477 probe replay selects units by identity and refuses partial traces."""

import copy
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SMOKE = Path(__file__).resolve().parents[2] / "dll-top-smoke"
REPLAY = SMOKE / "results" / "20261222T000300Z-near-lock-ttff"
ARCHIVE = SMOKE / "results" / "20261227T180000Z-near-lock-probe-ttff"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PROBE = load("near_lock_probe", SMOKE / "near_lock_probe.py")
MERGE = load("probe_merge", ARCHIVE / "probe_merge.py")
TRACE = load("probe_trace", ARCHIVE / "probe_trace.py")


class NearLockProbeReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((ARCHIVE / "manifest.json").read_text())
        cls.traces = json.loads((ARCHIVE / "probe_trace.json").read_text())
        cls.units = [
            json.loads((ARCHIVE / "requests" / f"{p['tag']}.request.json").read_text())["corners"]["units"][0]
            for p in cls.manifest["probes"]
        ]

    def test_selection_does_not_depend_on_unit_order(self):
        for units in (self.units, self.units[::-1]):
            for probe, unit in zip(self.manifest["probes"], self.units):
                index, found = PROBE.select_unit(units, probe["tag"])
                self.assertEqual((found, units[index]), (unit, unit))

    def test_another_corner_in_the_same_position_is_rejected(self):
        slow = copy.deepcopy(self.units)
        for unit in slow:
            if unit["process"]["name"] == "mos_ff":
                unit["process"]["name"] = "mos_ss"
                unit["temperature_c"] = 125
                unit["supply_v"]["Vdd"] = 1.08
        with self.assertRaises(SystemExit):
            PROBE.select_unit(slow, "ff_s3")
        with self.assertRaises(ValueError):
            TRACE.supply_of("mos_ss_Vdd1p080_vic0p500_125C")

    def test_probes_and_manifest_use_the_same_replay_snapshot(self):
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            replay = shutil.copytree(REPLAY, root / "replay")
            result = root / "probe"
            select_unit = PROBE.select_unit

            def replace_request(units, tag):
                (replay / "requests/f100.request.json").write_text("{}")
                return select_unit(units, tag)

            with mock.patch.object(PROBE, "select_unit", replace_request):
                PROBE.build(result, root, replay)

            self.assertEqual(json.loads((result / "manifest.json").read_text()), self.manifest)
            for probe in self.manifest["probes"]:
                path = f"requests/{probe['tag']}.request.json"
                self.assertEqual((result / path).read_bytes(), (ARCHIVE / path).read_bytes())

    def test_missing_ff_units_fail_before_creating_output(self):
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            replay = root / "replay"
            PROBE.near_lock_starts.build(replay, root, ("mos_tt",))
            result = root / "probe"
            with self.assertRaisesRegex(SystemExit, "mos_ff.*found 0"):
                PROBE.build(result, root, replay)
            self.assertFalse(result.exists())

    def test_restage_preserves_the_complete_result(self):
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            result = root / "probe"
            PROBE.build(result, root / "first-osdi")
            shutil.copy(ARCHIVE / "ff_s3.envelope.json", result)
            shutil.copy(ARCHIVE / "probe_trace.json", result)

            def contents():
                return {p.relative_to(result): p.read_bytes() for p in result.rglob("*") if p.is_file()}

            original = contents()
            with self.assertRaises(FileExistsError):
                PROBE.build(result, root / "different-osdi")
            self.assertEqual(contents(), original)

    def test_merge_needs_every_unit(self):
        with tempfile.TemporaryDirectory() as tempdir:
            result = Path(tempdir)
            (result / "manifest.json").write_text(json.dumps(self.manifest))
            paths = []
            for probe in self.manifest["probes"]:
                name = MERGE.unit_name(probe)
                paths.append(result / f"{probe['tag']}.trace.json")
                paths[-1].write_text(json.dumps({name: self.traces[name]}))
            self.assertEqual(MERGE.merge(result), self.traces)
            good = paths[-1].read_text()
            for bad in ("", paths[0].read_text()):
                paths[-1].write_text(bad)
                with self.assertRaises(SystemExit):
                    MERGE.merge(result)
            paths[-1].unlink()
            with self.assertRaises(SystemExit):
                MERGE.merge(result)
            paths[-1].write_text(good)


if __name__ == "__main__":
    unittest.main()
