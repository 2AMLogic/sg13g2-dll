"""The row and delay-range manifests must identify the bytes staged for the run."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SIM = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SIM / "harness"))
sys.path.insert(0, str(SIM / "mc-spacing"))
import delay_range  # noqa: E402
import dllbench  # noqa: E402


class DutStaging(unittest.TestCase):
    def test_source_replaced_after_staging(self):
        cases = (("phase", "standin/dut.json", "dll_standin.spice"),
                 ("phase", "dut/dll_top.json", "dll_top.spice"),
                 ("mc-spacing", "mc-spacing/dut.json", "dll_top_pex.spice"))
        for bench, descriptor, staged in cases:
            with self.subTest(descriptor=descriptor), tempfile.TemporaryDirectory() as tmp:
                self.check_build(bench, SIM / descriptor, staged, Path(tmp))

    def check_build(self, bench, descriptor, staged, tmp):
        dut = json.loads(descriptor.read_text())
        files = [Path(p).resolve() for p in dllbench.dut_files(dut, descriptor.parent)]
        original = [p.read_bytes() for p in files]
        source = tmp / files[0].name
        source.write_bytes(original[0])
        dut["netlist"] = source.name if len(files) == 1 else [source.name, *map(str, files[1:])]
        path = tmp / "dut.json"
        path.write_text(json.dumps(dut))
        stage = dllbench.stage_dut

        def replace_after_stage(*args):
            result = stage(*args)
            source.write_bytes(b"* replacement\n")
            return result

        out = tmp / "run"
        with mock.patch.object(dllbench, "stage_dut", replace_after_stage):
            if bench == "mc-spacing":
                delay_range.build(SIM / bench, out, path, SIM / "dut/dll_top.json", "/osdi", control_dut=False)
                entries = json.loads((out / "manifest.json").read_text())["requests"][0]["netlists"]
            else:
                dllbench.build(SIM / bench, out, path, 1e9, 0.02, 5.0, "/osdi", reduced=True)
                entries = json.loads((out / "manifest.json").read_text())["dut_netlists"]

        self.assertEqual(source.read_bytes(), b"* replacement\n")
        self.assertEqual((out / "decks/dut" / staged).read_bytes(), b"".join(original))
        self.assertEqual([SIM.parent / entry["file"] for entry in entries], [source.resolve(), *files[1:]])
        self.assertEqual([entry["sha256"] for entry in entries], [hashlib.sha256(b).hexdigest() for b in original])
