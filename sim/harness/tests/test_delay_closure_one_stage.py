"""delay-closure option-d staging writes both requests from the parsed smoke template.

The OSDI directory reaches `options.osdi_preload` whatever characters the path holds, each
saved request names the deck written beside it, and the open-loop request's shorter timeout
stays out of the smoke request. Staging runs from the archived candidate export in place of
the `klt netlist` render, so nothing here simulates.
"""
import contextlib
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SIM = HERE.parents[1]
SMOKE_REQ = SIM / "dll-top-smoke" / "requests" / "dll.base.request.json"
EXPORT = SIM / "delay-closure" / "results" / "20261211T002800Z" / "dll_top.spice"
MODELS = ("psp103.osdi", "psp103_nqs.osdi", "r3_cmc.osdi", "mosvar.osdi")
OSDI_DIRS = ("/opt/pdk/osdi", "/opt/pdk/a&b", '/opt/pdk/a"b')
_SPEC = importlib.util.spec_from_file_location("dc_one_stage", SIM / "delay-closure" / "one_stage.py")
one = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(one)
import refine_one_stage as refine  # noqa: E402  (one_stage.py puts sim/delay-closure on sys.path)


@contextlib.contextmanager
def staged(osdi_dir):
    """A staged candidate directory, the archived export standing in for the schematic render."""
    with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"SG13G2_OSDI_DIR": osdi_dir}), \
            mock.patch.object(one, "export_candidate", return_value=EXPORT.read_text()):
        out = Path(tmp) / "out"
        one.stage(out)
        yield out


def request(out, name):
    """The saved request, and the bytes its own netlist path resolves to."""
    req = json.loads((out / f"{name}.request.json").read_text())
    return req, out.joinpath(req["netlist"]).read_bytes()


def pvt(units):
    return {(u["process"]["name"], u["temperature_c"], u["supply_v"]["Vdd"]) for u in units}


class OneStageRequests(unittest.TestCase):
    def test_osdi_directory_reaches_the_preload_paths_and_each_request_names_its_deck(self):
        for osdi in OSDI_DIRS:
            with self.subTest(osdi=osdi), staged(osdi) as out:
                decks = {name: (out / f"{name}.spice").read_bytes() for name in ("open", "smoke")}
                for name in ("open", "smoke"):
                    req, deck = request(out, name)
                    self.assertEqual(req["netlist"], f"{name}.spice")
                    self.assertEqual(deck, decks[name])
                    self.assertEqual(req["options"]["osdi_preload"], [f"{osdi}/{m}" for m in MODELS])
                    self.assertNotIn("@OSDI_DIR@", (out / f"{name}.request.json").read_text())

    def test_smoke_keeps_the_template_and_open_keeps_its_own_options(self):
        template = json.loads(SMOKE_REQ.read_text())
        with staged(OSDI_DIRS[0]) as out:
            smoke, _ = request(out, "smoke")
            open_, _ = request(out, "open")
        self.assertEqual(smoke["measurements"], template["measurements"])
        self.assertEqual(smoke["analysis"], template["analysis"])
        self.assertEqual(smoke["options"], {**template["options"],
                                           "osdi_preload": [f"{OSDI_DIRS[0]}/{m}" for m in MODELS]})
        self.assertEqual(smoke["corners"], {"units": one.reduced_set_units(SIM / "corners.json")["units"]})
        self.assertEqual(open_["options"], {**smoke["options"], "timeout_s": 50})
        self.assertEqual(open_["analysis"], {"kind": "tran", "args": "20p 7n"})
        self.assertEqual(len(open_["measurements"]), 2 * (9 + len(one.BRANCHES)))
        self.assertEqual(pvt(open_["corners"]["units"]), pvt(smoke["corners"]["units"]))

    def test_open_grid_holds_both_exact_margin_endpoints_and_the_reset_rail(self):
        with staged(OSDI_DIRS[0]) as out:
            open_, _ = request(out, "open")
        grid = {}
        for u in open_["corners"]["units"]:
            grid.setdefault(round(1000 * u["supply_v"]["Vdd"]), []).append(round(1000 * u["supply_v"]["Vc"]))
        self.assertEqual(sorted(grid), [1080, 1200, 1320])
        for rail, biases in grid.items():
            with self.subTest(rail=rail):
                # The refiner's check, which the grader imports: the endpoints it admits are the ones staged.
                inside = refine.in_margin(biases, rail)
                self.assertEqual((inside[0], inside[-1]), (refine.MARGIN_MV, rail - refine.MARGIN_MV))
                self.assertEqual(sorted(set(biases) - set(inside)), [rail])  # only the reset rail is outside
                self.assertEqual(len(biases), len(set(biases)))


if __name__ == "__main__":
    unittest.main()
