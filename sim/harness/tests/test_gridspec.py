"""Unit tests for sim/harness/gridspec.py and evidence.py (stdlib unittest).

    python3 -I -m unittest discover -s sim/harness/tests

Nothing here simulates; it checks request construction and envelope grading.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(HARNESS))
sys.path.insert(0, HARNESS)

import evidence  # noqa: E402
import gridspec  # noqa: E402

BASE = {
    "engine": "ngspice",
    "netlist": "decks/x.spice",
    "models": {"pdk": "ihp-sg13g2", "lib": "libs.tech/ngspice/models/cornerMOSlv.lib"},
    "analysis": {"kind": "tran", "args": "5p 6n uic"},
    "measurements": [],
}
CORNERS = {"process": ["mos_tt", "mos_ss"], "temperature_c": [27, 85]}


class CornersFileBase(unittest.TestCase):
    def write(self, data):
        fd, path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        self.addCleanup(os.unlink, path)
        with open(path, "w") as fh:
            json.dump(data, fh)
        return path


class CornersFile(CornersFileBase):
    def test_committed_set_is_the_spec_cross_product(self):
        # sim/corners.json is filled by the target spec (issue #2): 5 MOS x
        # 3 supply x 3 temperature = 45 corners, the 1.2 V lv rail at +/-10 %
        # (spec/decisions/0007-rail-1p2v-thin-oxide.md).
        got = gridspec.load_corners(os.path.join(HARNESS, "..", "corners.json"))
        self.assertEqual(got["process"], ["mos_tt", "mos_ss", "mos_ff", "mos_sf", "mos_fs"])
        self.assertEqual(got["temperature_c"], [-40, 27, 125])
        self.assertEqual(got["supply_v"], {"Vdd": [1.08, 1.20, 1.32]})
        n = len(got["process"]) * len(got["temperature_c"]) * len(got["supply_v"]["Vdd"])
        self.assertEqual(n, 45)

    def test_empty_set_is_refused(self):
        # Either required axis, or both, missing or empty.
        for axes in (("process",), ("temperature_c",), ("process", "temperature_c")):
            kept = {k: v for k, v in CORNERS.items() if k not in axes}
            for state, blank in (("missing", {}), ("empty", {a: [] for a in axes})):
                with self.subTest(axes=axes, state=state):
                    path = self.write({"schema": 1, **kept, **blank})
                    with self.assertRaisesRegex(gridspec.GridError, "corner set is empty"):
                        gridspec.load_corners(path)

    def test_filled_set_passes_through(self):
        path = self.write({"schema": 1, **CORNERS, "supply_v": {"vdd": [1.08, 1.32]}})
        got = gridspec.load_corners(path)
        self.assertEqual(got, {**CORNERS, "supply_v": {"vdd": [1.08, 1.32]}})
        self.assertEqual(gridspec.load_corners(self.write({"schema": 1, **CORNERS})), CORNERS)

    def test_bad_schema_and_ragged_supply(self):
        with self.assertRaises(gridspec.GridError):
            gridspec.load_corners(self.write({"schema": 2, **CORNERS}))
        with self.assertRaises(gridspec.GridError):
            gridspec.load_corners(
                self.write({"schema": 1, **CORNERS, "supply_v": {"a": [1], "b": [1, 2]}})
            )


REDUCED = {
    "schema": 1,
    "process": ["mos_tt", "mos_ss"],
    "temperature_c": [27, 85],
    "reduced_set": {
        "corners": [
            {"process": "mos_tt", "Vdd": 1.20, "temperature_c": 27},
            {"process": "mos_ss", "Vdd": 1.08, "temperature_c": 125},
        ]
    },
}


class ReducedSet(CornersFileBase):
    """The reduced_set selector: one reader for the fast-iteration corners.

    Before issue #76 each bench kept its own corners.<c>.json copy of these
    values, and nothing checked that the copies still matched sim/corners.json.
    """

    def test_committed_reduced_set_is_the_spec_three(self):
        # The three fast-iteration corners of sim/corners.json
        # (spec/decisions/0001: never a recorded result), re-derived for the
        # 1.2 V rail of spec/decisions/0007-rail-1p2v-thin-oxide.md.
        path = os.path.join(HARNESS, "..", "corners.json")
        self.assertEqual(
            gridspec.load_reduced_set(path),
            {"units": [
                {"process": "mos_tt", "temperature_c": 27, "supply_v": {"Vdd": 1.20}},
                {"process": "mos_ss", "temperature_c": 125, "supply_v": {"Vdd": 1.08}},
                {"process": "mos_ff", "temperature_c": -40, "supply_v": {"Vdd": 1.32}},
            ]},
        )

    def test_reduced_set_corners_are_in_the_full_set(self):
        # A reduced-set corner the full 45-corner grade does not contain would
        # mean the two had drifted apart.
        path = os.path.join(HARNESS, "..", "corners.json")
        full = gridspec.load_corners(path)
        for unit in gridspec.load_reduced_set(path)["units"]:
            self.assertIn(unit["process"], full["process"])
            self.assertIn(unit["temperature_c"], full["temperature_c"])
            self.assertIn(unit["supply_v"]["Vdd"], full["supply_v"]["Vdd"])

    def test_single_corner_is_a_one_row_cross_product(self):
        path = self.write(REDUCED)
        self.assertEqual(
            gridspec.load_reduced_corner(path, "mos_ss"),
            {"process": ["mos_ss"], "temperature_c": [125], "supply_v": {"Vdd": [1.08]}},
        )

    def test_section_outside_the_reduced_set_is_refused(self):
        # mos_ff is in the file's full process list but NOT in its reduced_set:
        # a bench may not quietly run at a corner the spec no longer names.
        path = self.write(REDUCED)
        with self.assertRaises(gridspec.GridError) as cm:
            gridspec.load_reduced_corner(path, "mos_ff")
        self.assertIn("not in reduced_set.corners", str(cm.exception))
        with self.assertRaises(gridspec.GridError):
            gridspec.load_reduced_corner(path, "mos_ss_mismatch")

    def test_malformed_reduced_set_is_refused(self):
        for bad in (
            {"schema": 1},
            {"schema": 1, "reduced_set": {"corners": []}},
            {"schema": 1, "reduced_set": {"corners": [{"process": "mos_tt", "Vdd": 1.2}]}},
            {"schema": 1, "reduced_set": {"corners": [{"temperature_c": 27, "Vdd": 1.2}]}},
            {"schema": 1, "reduced_set": {"corners": [{"process": "mos_tt", "temperature_c": 27}]}},
        ):
            with self.assertRaises(gridspec.GridError):
                gridspec.load_reduced_set(self.write(bad))
        with self.assertRaises(gridspec.GridError):
            gridspec.load_reduced_set(self.write({"schema": 2, **REDUCED["reduced_set"]}))

    def test_duplicate_section_is_refused(self):
        dup = dict(REDUCED, reduced_set={"corners": REDUCED["reduced_set"]["corners"] * 2})
        with self.assertRaises(gridspec.GridError):
            gridspec.load_reduced_corner(self.write(dup), "mos_tt")

    def test_units_cannot_carry_a_start_state_axis(self):
        # `units` is a corner LIST, not axes: there is no supply_v row to cross.
        units = gridspec.load_reduced_set(self.write(REDUCED))
        with self.assertRaises(gridspec.GridError):
            gridspec.build_request(BASE, units, ic={"VC": [0.3, 0.6]})


PASSIVES = [
    {"lib": "libs.tech/ngspice/models/cornerRES.lib", "section": "res_typ"},
    {"lib": "libs.tech/ngspice/models/cornerCAP.lib", "section": "cap_typ"},
]


class ReducedSetUnits(CornersFileBase):
    """The reduced set as `corners.units`, the typical passive sections beside each MOS section.

    Before issue #361 the edgedet-srlatch-ss runner and the lock-detector ramp
    probe each carried its own copy of this adapter, and the copies already
    differed where no test pinned them: one submitted an empty units list when
    its filter matched nothing, the other had no filter at all.
    """

    def test_typical_passives_beside_every_corner_in_file_order(self):
        path = self.write(REDUCED)
        self.assertEqual(
            gridspec.reduced_set_units(path),
            {"units": [
                {
                    "process": {"name": "mos_tt", "sections": ["mos_tt", *PASSIVES]},
                    "temperature_c": 27,
                    "supply_v": {"Vdd": 1.20},
                },
                {
                    "process": {"name": "mos_ss", "sections": ["mos_ss", *PASSIVES]},
                    "temperature_c": 125,
                    "supply_v": {"Vdd": 1.08},
                },
            ]},
        )

    def test_section_filter_keeps_file_order_and_refuses_no_match(self):
        path = self.write(REDUCED)
        every = gridspec.reduced_set_units(path)["units"]
        # The file's order (tt, ss), not the filter's.
        both = gridspec.reduced_set_units(path, ["mos_ss", "mos_tt"])["units"]
        self.assertEqual([u["process"]["name"] for u in both], ["mos_tt", "mos_ss"])
        self.assertEqual(gridspec.reduced_set_units(path, ["mos_ss"])["units"], [every[1]])
        # A filter that matches nothing is refused, never submitted as "units": [].
        for processes in ([], ["mos_ff"], ["mos_ff", "mos_sf"]):
            with self.assertRaises(gridspec.GridError, msg=repr(processes)) as cm:
                gridspec.reduced_set_units(path, processes)
            self.assertIn("none of", str(cm.exception))
        # One bare string is a typo, not a one-section filter (a substring match
        # would accept it).
        with self.assertRaises(gridspec.GridError) as cm:
            gridspec.reduced_set_units(path, "mos_ss")
        self.assertIn("list of sections", str(cm.exception))


class BuildRequest(unittest.TestCase):
    def test_corner_sweep_only(self):
        req = gridspec.build_request(BASE, CORNERS)
        self.assertEqual(req["corners"], CORNERS)
        self.assertNotIn("monte_carlo", req)
        self.assertNotIn("corners", BASE, "base must not be mutated")

    def test_ic_axis_rides_supply_v(self):
        req = gridspec.build_request(BASE, CORNERS, ic={"vic": [0.0, 0.6, 1.2]})
        self.assertEqual(req["corners"]["supply_v"], {"vic": [0.0, 0.6, 1.2]})
        self.assertNotIn("params", req["corners"])
        self.assertEqual(req["corners"]["process"], CORNERS["process"])

    def test_ic_crosses_corner_supply_rows(self):
        corners = {**CORNERS, "supply_v": {"vdd": [1.08, 1.32]}}
        req = gridspec.build_request(BASE, corners, ic={"vic": [0.0, 0.6, 1.2]})
        sv = req["corners"]["supply_v"]
        self.assertEqual(sv["vdd"], [1.08, 1.08, 1.08, 1.32, 1.32, 1.32])
        self.assertEqual(sv["vic"], [0.0, 0.6, 1.2, 0.0, 0.6, 1.2])
        self.assertEqual(corners["supply_v"], {"vdd": [1.08, 1.32]}, "input must not be mutated")

    def test_ic_source_clash_with_corner_supply(self):
        with self.assertRaises(gridspec.GridError):
            gridspec.build_request(BASE, {**CORNERS, "supply_v": {"vic": [1]}}, ic={"vic": [0, 1]})

    def test_ic_rows_must_be_equal_length_numbers(self):
        for bad in ({}, {"a": []}, {"a": [1], "b": [1, 2]}, {"a": ["x"]}, {"a": [True]}):
            with self.assertRaises(gridspec.GridError, msg=str(bad)):
                gridspec.ic_axis(bad)

    def test_monte_carlo_records_seed_n_vary(self):
        mc = dict(n=8, seed=20261018, vary="mismatch", seed_scope="point")
        req = gridspec.build_request(BASE, CORNERS, mc=mc)
        self.assertEqual(
            req["monte_carlo"], {"n": 8, "seed": 20261018, "vary": "mismatch", "seed_scope": "point"}
        )
        # MC is orthogonal to the corner matrix, not a replacement for it.
        self.assertEqual(req["corners"], CORNERS)

    def test_monte_carlo_validation(self):
        for kw in (
            dict(n=0, seed=1, vary="mismatch"),
            dict(n=True, seed=1, vary="mismatch"),
            dict(n=3, seed=None, vary="mismatch"),
            dict(n=3, seed=1.5, vary="mismatch"),
            dict(n=3, seed=1, vary="noise"),
            dict(n=3, seed=1, vary="both", seed_scope="nope"),
        ):
            with self.assertRaises(gridspec.GridError, msg=str(kw)):
                gridspec.monte_carlo_block(**kw)

    def test_base_may_not_own_a_grid_axis(self):
        for key in ("corners", "monte_carlo"):
            with self.assertRaises(gridspec.GridError):
                gridspec.build_request({**BASE, key: {}}, CORNERS)

    def test_build_is_deterministic(self):
        a = gridspec.build_request(BASE, CORNERS, ic={"v": [0, 1]}, mc=dict(n=2, seed=7, vary="both"))
        b = gridspec.build_request(BASE, CORNERS, ic={"v": [0, 1]}, mc=dict(n=2, seed=7, vary="both"))
        self.assertEqual(json.dumps(a), json.dumps(b))

    def test_negative_control_swaps_sections_and_keeps_seed(self):
        mc = gridspec.build_request(BASE, CORNERS, mc=dict(n=8, seed=5, vary="mismatch"))
        ctl = gridspec.negative_control(mc, ["mos_tt"])
        self.assertEqual(ctl["corners"]["process"], ["mos_tt"])
        self.assertEqual(ctl["monte_carlo"], mc["monte_carlo"])
        self.assertEqual(ctl["corners"]["temperature_c"], CORNERS["temperature_c"])
        self.assertEqual(mc["corners"]["process"], CORNERS["process"], "source request must not be mutated")
        with self.assertRaises(gridspec.GridError):
            gridspec.negative_control(mc, [])

    def test_negative_control_refuses_a_units_corner_list(self):
        # Each unit names its own process section, so there is no single
        # process axis to swap for the quiet one.
        req = {**BASE, "corners": {"units": [
            {"process": "mos_tt_mismatch", "temperature_c": 27, "supply_v": {"Vdd": 1.2}}]},
            "monte_carlo": {"n": 4, "seed": 1, "vary": "mismatch"}}
        with self.assertRaises(gridspec.GridError):
            gridspec.negative_control(req, ["mos_tt"])

    def test_negative_control_needs_mc(self):
        with self.assertRaises(gridspec.GridError):
            gridspec.negative_control(gridspec.build_request(BASE, CORNERS), ["mos_tt"])

    def test_rebase_netlist(self):
        req = gridspec.rebase_netlist(dict(BASE), "/a/base", "/a/out/req.json")
        self.assertEqual(req["netlist"], os.path.join("..", "base", "decks", "x.spice"))


class Cli(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = tmp.name
        self.base = self.write_json("b.json", BASE)

    def write_json(self, name, data):
        path = os.path.join(self.d, name)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        return path

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-I", os.path.join(HARNESS, "gridspec.py"), *args],
            capture_output=True,
            text=True,
        )

    def test_unfilled_corners_refused_with_exit_2(self):
        empty = self.write_json("empty.json", {"schema": 1, "process": [], "temperature_c": []})
        out = os.path.join(self.d, "o.json")
        r = self.run_cli(self.base, "-o", out, "--corners", empty)
        self.assertEqual(r.returncode, 2)
        self.assertIn("empty", r.stderr)
        self.assertFalse(os.path.exists(out))

    def test_full_grid_and_control_files(self):
        corners = self.write_json("c.json", {"schema": 1, **CORNERS})
        out = os.path.join(self.d, "o.request.json")
        r = self.run_cli(
            self.base, "-o", out, "--corners", corners, "--mc-n", "4", "--mc-seed", "9",
            "--mc-vary", "mismatch", "--control-process", "mos_tt",
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        req = evidence.load(out)
        ctl = evidence.load(os.path.join(self.d, "o.request.control.json"))
        self.assertEqual(req["monte_carlo"], {"n": 4, "seed": 9, "vary": "mismatch"})
        self.assertEqual(ctl["corners"]["process"], ["mos_tt"])

    def test_reduced_corner_matches_a_hand_written_corner_file(self):
        # Issue #76: the per-bench corners.<c>.json files were deleted in favour
        # of --reduced-corner. The grid request must come out byte-identical to
        # what the deleted file produced, or a recorded bench changed silently.
        hand = self.write_json(
            "corners.ss.json",   # the deleted file, verbatim
            {"schema": 1, "process": ["mos_ss"], "temperature_c": [125],
             "supply_v": {"Vdd": [1.08]}},
        )
        src = self.write_json("corners.json", REDUCED)
        vc = "VC=0.3,0.4,0.5"
        old_out = os.path.join(self.d, "old.request.json")
        new_out = os.path.join(self.d, "new.request.json")
        r = self.run_cli(self.base, "-o", old_out, "--corners", hand, "--ic", vc)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_cli(self.base, "-o", new_out, "--corners", src,
                         "--reduced-corner", "mos_ss", "--ic", vc)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(old_out, encoding="utf-8") as fh:
            old = fh.read()
        with open(new_out, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), old)

    def test_reduced_set_writes_units(self):
        src = self.write_json("corners.json", REDUCED)
        out = os.path.join(self.d, "o.request.json")
        r = self.run_cli(self.base, "-o", out, "--corners", src, "--reduced-set")
        self.assertEqual(r.returncode, 0, r.stderr)
        req = evidence.load(out)
        self.assertEqual([u["process"] for u in req["corners"]["units"]],
                         ["mos_tt", "mos_ss"])
        self.assertEqual(req["corners"]["units"][1]["supply_v"], {"Vdd": 1.08})

    def test_unknown_reduced_corner_exits_2_and_writes_nothing(self):
        src = self.write_json("corners.json", REDUCED)
        out = os.path.join(self.d, "o.json")
        r = self.run_cli(self.base, "-o", out, "--corners", src, "--reduced-corner", "mos_ff")
        self.assertEqual(r.returncode, 2)
        self.assertIn("not in reduced_set.corners", r.stderr)
        self.assertFalse(os.path.exists(out))

    def test_reduced_set_passives_writes_the_selected_units(self):
        # The call sim/edgedet-srlatch-ss/run.sh makes: the ss corner plus its
        # tt control, in the file's order, the passive sections beside each.
        src = self.write_json("corners.json", REDUCED)
        out = os.path.join(self.d, "o.request.json")
        r = self.run_cli(
            self.base, "-o", out, "--corners", src, "--reduced-set-passives", "mos_ss,mos_tt"
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(
            evidence.load(out)["corners"],
            gridspec.reduced_set_units(src, ["mos_ss", "mos_tt"]),
        )
        r = self.run_cli(self.base, "-o", out, "--corners", src, "--reduced-set-passives")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(evidence.load(out)["corners"], gridspec.reduced_set_units(src))

    def test_reduced_set_passives_matching_nothing_exits_2_and_writes_nothing(self):
        src = self.write_json("corners.json", REDUCED)
        out = os.path.join(self.d, "o.json")
        for selection in (
            ("--reduced-set-passives", "mos_ff"),
            ("--reduced-set-passives", ""),
            ("--reduced-set-passives=",),
        ):
            with self.subTest(selection=selection):
                r = self.run_cli(self.base, "-o", out, "--corners", src, *selection)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("none of", r.stderr)
                self.assertFalse(os.path.exists(out))

    def test_corner_selectors_are_mutually_exclusive(self):
        out = os.path.join(self.d, "o.json")
        for extra in (("--no-corners",), ("--reduced-set",), ("--reduced-set-passives",)):
            r = self.run_cli(self.base, "-o", out, "--reduced-corner", "mos_ss", *extra)
            self.assertEqual(r.returncode, 2)
            self.assertFalse(os.path.exists(out))

    def test_partial_mc_flags_are_an_error(self):
        r = self.run_cli(self.base, "-o", os.path.join(self.d, "o.json"), "--no-corners", "--mc-n", "4")
        self.assertEqual(r.returncode, 2)


def mc_env(sigmas, seed=7, n=4):
    return {
        "status": "pass",
        "corner_count": 4,
        "passed": 4,
        "environment": {"monte_carlo": {"seed": seed, "n": n, "vary": "mismatch"}},
        "measurements": [{"name": k, "monte_carlo": {"stddev": v}} for k, v in sigmas.items()],
        "corners": [],
    }


def corner(cid, supply, **vals):
    return {
        "corner_id": cid,
        "supply_v": supply,
        "measurements": [{"name": k, "value": v} for k, v in vals.items()],
    }


class Evidence(unittest.TestCase):
    def _provenance_root(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = tmp.name
        os.makedirs(os.path.join(root, "sim", "harness", "common"))
        with open(os.path.join(root, "sim", "pdk.json"), "w", encoding="utf-8") as fh:
            json.dump({"release_tag": "vX"}, fh)
        os.symlink(os.path.join(ROOT, "sim", "harness", "common", "build-osdi.sh"),
                   os.path.join(root, "sim", "harness", "common", "build-osdi.sh"))
        return root

    def test_provenance_reads_openvaf_tag_from_script_pins(self):
        tag = evidence.openvaf_tag(ROOT)
        lines = evidence.provenance_lines(self._provenance_root(), [])
        self.assertTrue(any("OpenVAF-Reloaded " + tag in ln for ln in lines))
        self.assertEqual(tag, "v24.0.1mob")

    def test_provenance_klt_line_degrades_without_klt_on_path(self):
        """No klt installed -> the record still writes, with `- klt: not on PATH`.

        The simulator-free unit job (CI) has no klt on PATH by contract; the
        OSDI-build line above it must not depend on klt either. Forcing the
        absent-klt branch keeps this deterministic on a developer host that
        does have klt.
        """
        with mock.patch("evidence.shutil.which", return_value=None):
            lines = evidence.provenance_lines(self._provenance_root(), [])
        self.assertIn("- klt: not on PATH", lines)

    def test_negative_control_requires_exact_zero(self):
        self.assertEqual(evidence.check_negative_control("c", mc_env({"a": 0.0, "b": 0})), [])
        bad = evidence.check_negative_control("c", mc_env({"a": 0.0, "b": 1e-15}))
        self.assertEqual(len(bad), 1)
        self.assertIn("expected exactly 0", bad[0])
        self.assertTrue(evidence.check_negative_control("c", mc_env({"a": None})))

    def test_mc_must_record_seed_and_n(self):
        env = mc_env({"a": 1.0})
        del env["environment"]["monte_carlo"]["seed"]
        self.assertTrue(any("seed" in p for p in evidence.check_mc_recorded("e", env)))

    def test_mismatch_on_run_must_show_spread(self):
        self.assertTrue(evidence.check_signal_present("e", mc_env({"a": 0.0})))
        self.assertEqual(evidence.check_signal_present("e", mc_env({"a": 0.0, "b": 2e-12})), [])

    def test_pooled_sigma_across_corners_is_not_mc_variation(self):
        env = mc_env({})
        env["measurements"] = [{"name": "m", "monte_carlo": {
            "stddev": 5e-9, "by_corner": [{"corner_id": "tt", "stddev": 0.0}, {"corner_id": "ss", "stddev": 0.0}]}}]
        self.assertEqual(evidence.check_negative_control("c", env), [])
        env["measurements"][0]["monte_carlo"]["by_corner"][1]["stddev"] = 1e-12
        self.assertEqual(len(evidence.check_negative_control("c", env)), 1)

    def test_reproducible(self):
        a = {"corners": [corner("x", None, m=1.0)]}
        self.assertEqual(evidence.check_reproducible("r", a, json.loads(json.dumps(a))), [])
        b = {"corners": [corner("x", None, m=1.0000001)]}
        self.assertTrue(evidence.check_reproducible("r", a, b))
        self.assertTrue(evidence.check_reproducible("r", a, {"corners": []}))

    def test_sample_count(self):
        """Distinct corner IDs off the `corners` array: a stale `corner_count`
        rollup and an ID that appears twice do not add samples."""
        two = {"corners": [corner("x", None, m=1.0), corner("y", None, m=1.0)]}
        self.assertEqual(evidence.check_sample_count("c", two, 2), [])
        self.assertEqual(evidence.check_sample_count("c", {"corners": []}, 2),
                         ["c: expected 2 distinct Monte Carlo samples, got 0"])
        short = ["c: expected 3 distinct Monte Carlo samples, got 2"]
        self.assertEqual(evidence.check_sample_count("c", two, 3), short)
        self.assertEqual(evidence.check_sample_count("c", dict(two, corner_count=3), 3), short)
        same_id_twice = {"corners": [corner("x", None, m=1.0), corner("x", None, m=1.0)]}
        self.assertEqual(evidence.check_sample_count("c", same_id_twice, 1), [])
        self.assertEqual(evidence.check_sample_count("c", same_id_twice, 2),
                         ["c: expected 2 distinct Monte Carlo samples, got 1"])

    def test_sample_ids(self):
        """Each sample needs a nonempty ID, unique within its envelope."""
        ok = {"corners": [corner("x", None, m=1.0), corner("y", None, m=1.0)]}
        self.assertEqual(evidence.check_sample_ids("c", ok), [])
        dup = {"corners": [corner("x", None, m=1.0), corner("x", None, m=2.0)]}
        self.assertEqual(evidence.check_sample_ids("c", dup), ["c: corner_id 'x' appears 2 times"])
        bad = {"corners": [{"measurements": []}, corner("", None, m=1.0)]}
        self.assertEqual(evidence.check_sample_ids("c", bad),
                         ["c: sample 0 has no corner_id", "c: sample 1 has no corner_id"])
        self.assertEqual(evidence.check_sample_count("c", bad, 0), [])

    def test_measurement_names(self):
        """A sample names each measurement once: `mvals` would keep only the last row."""
        ok = {"corners": [corner("x", None, m=1.0), corner("y", None, m=2.0, n=3.0)]}
        self.assertEqual(evidence.check_measurement_names("c", ok), [])
        dup = {"corners": [{"corner_id": "x", "measurements": [{"name": "m", "value": 1.0}, {"name": "m", "value": 2.0}]}]}
        self.assertEqual(evidence.check_measurement_names("c", dup), ["c: x duplicate measurement 'm'"])
        anon = {"corners": [{"measurements": [{"name": "m", "value": 1.0}, {"name": "m", "value": 1.0}]}]}
        self.assertEqual(evidence.check_measurement_names("c", anon), ["c: sample 0 duplicate measurement 'm'"])

    def test_duplicate_measurements_follow_sample_and_first_name_order(self):
        env = {"corners": [
            {"corner_id": "x", "measurements": [{"name": n} for n in ("n", "m", "m", "n", "n")]},
            {"measurements": [{"name": "m"}, {"name": "m"}]},
        ]}
        self.assertEqual(evidence.check_measurement_names("c", env), [
            "c: x duplicate measurement 'n'",
            "c: x duplicate measurement 'm'",
            "c: sample 1 duplicate measurement 'm'",
        ])

    def test_sample_coverage(self):
        """`n` samples in every PVT group, and the groups together are the rolled-up
        `corner_count` (issue #382). `n` is per group: the harness example's control
        runs two model sections, so the array holds 2n corners."""
        def group(process, *ids):
            return [dict(corner(i, None, m=1.0), process=process, temperature_c=27) for i in ids]

        def env(corners, n, corner_count):
            return dict(mc_env({"a": 0.0}, n=n), corners=corners, corner_count=corner_count)

        one = env(group("a", "a1", "a2"), 2, 2)
        two = env(one["corners"] + group("b", "b1", "b2"), 2, 4)
        self.assertEqual(evidence.check_sample_coverage("c", one), [])
        self.assertEqual(evidence.check_sample_coverage("c", two), [])
        # cut inside a group: named only when the envelope has more than one
        self.assertEqual(evidence.check_sample_coverage("c", env(one["corners"][:1], 2, 2)),
                         ["c: expected 2 distinct Monte Carlo samples, got 1"])
        self.assertEqual(evidence.check_sample_coverage("c", env(two["corners"][:3], 2, 4)),
                         ["c (b/27 C): expected 2 distinct Monte Carlo samples, got 1"])
        # a whole group gone: the rest are complete, so the rollup is what counts
        self.assertEqual(evidence.check_sample_coverage("c", env(two["corners"][:2], 2, 4)),
                         ["c: expected 4 distinct Monte Carlo samples, got 2"])
        self.assertEqual(evidence.check_sample_coverage("c", env(two["corners"][:2], None, 4)),
                         ["c: expected 4 distinct Monte Carlo samples, got 2"])
        self.assertEqual(evidence.check_sample_coverage("c", env(group("a", "a1", "a2", "a3"), 2, 3)),
                         ["c: expected 2 distinct Monte Carlo samples, got 3"])
        # no sample at all, rollups edited to agree: no group is short and the
        # rollup reads 0 == 0, so the declared n is read against the empty
        # array (issue #394); without a declared n the missing fact is
        # check_mc_recorded's to name
        self.assertEqual(evidence.check_sample_coverage("c", env([], 2, 0)),
                         ["c: expected 2 distinct Monte Carlo samples, got 0"])
        self.assertEqual(evidence.check_sample_coverage("c", env([], None, 0)), [])

    def test_ic_applied(self):
        ok = {"corners": [corner("a", {"vic": 0.0}, v0=0.0), corner("b", {"vic": 1.2}, v0=1.2)]}
        self.assertEqual(evidence.check_ic_applied("i", ok, "vic", "v0"), [])
        stuck = {"corners": [corner("a", {"vic": 0.0}, v0=0.6), corner("b", {"vic": 1.2}, v0=0.6)]}
        self.assertEqual(len(evidence.check_ic_applied("i", stuck, "vic", "v0")), 2)
        one = {"corners": [corner("a", {"vic": 0.0}, v0=0.0)]}
        self.assertTrue(evidence.check_ic_applied("i", one, "vic", "v0"))
        # a caller that declares a one-state sweep: the arity leg is satisfied,
        # the per-row read-back leg still bites (issue #92).
        self.assertEqual(evidence.check_ic_applied("i", one, "vic", "v0", min_states=1), [])
        off = {"corners": [corner("a", {"vic": 0.0}, v0=0.6)]}
        self.assertEqual(len(evidence.check_ic_applied("i", off, "vic", "v0", min_states=1)), 1)

    def test_expected_count(self):
        ok = {"corner_count": 3, "passed": 3}
        self.assertEqual(evidence.check_expected_count("inv_lv.envelope.json", ok, 3), [])
        self.assertTrue(evidence.check_expected_count("x", {"corner_count": 3, "passed": 2}, 3))
        self.assertTrue(evidence.check_expected_count("x", ok, 1))
        self.assertEqual(evidence.tag_of("/a/b/inv_lv.envelope.json"), "inv_lv")

    def test_samples_present(self):
        """At least one sample off the `corners` array, whatever the kind: the
        rollups and `status` are not consulted (issue #396)."""
        gone = ["c: corners array holds no sample"]
        self.assertEqual(evidence.check_samples_present("c", {"corners": [corner("x", None, m=1.0)]}), [])
        self.assertEqual(evidence.check_samples_present("c", dict(mc_env({"a": 0.0}), corners=[corner("x", None, m=1.0)])), [])
        # emptied with the rollups edited to agree; emptied with them intact
        # (`mc_env` rolls 4/4 up over an empty array); no array at all
        self.assertEqual(evidence.check_samples_present("c", {"corners": [], "status": "pass", "corner_count": 0, "passed": 0}), gone)
        self.assertEqual(evidence.check_samples_present("c", mc_env({"a": 0.0})), gone)
        self.assertEqual(evidence.check_samples_present("c", {"status": "pass"}), gone)

    def test_measurement_rows(self):
        env = {"corners": [dict(corner(c, None, v=v), status="pass") for c, v in (("tt", 1.5), ("ss", None))]}
        rows = evidence.measurement_rows([("d/inv_lv.envelope.json", env)])
        self.assertEqual(len(rows), 4)
        self.assertIn("| inv_lv | tt |", rows[2])
        self.assertIn("v=1.5", rows[2])
        self.assertIn("v=none", rows[3])

    def test_environment_lines_read_the_envelope(self):
        # Backend, simulator version and host are facts of the run, not
        # constants of the writer (issue #99). A local run on ngspice 46 must
        # not be recorded as "batch fleet" on an ngspice the host no longer has.
        local = {"ld": {"engine": "ngspice", "engine_version": "46", "engine_host": "local",
                        "backend": {"resolved": "local", "requested": "local"}}}
        self.assertEqual(evidence.environment_lines(local), [
            "- ngspice (as run): ngspice 46; engine host: local",
            "- backend: local",
        ])
        batch = {"g": {"engine": "ngspice", "engine_version": "46", "engine_host": "worker",
                       "backend": {"resolved": "batch", "requested": "batch"},
                       "remote": {"job_id": "klt-sim-1", "instance_type": "c7i.2xlarge"}}}
        lines = evidence.environment_lines(batch)
        self.assertEqual(lines[1], "- backend: batch")
        self.assertIn("engine host: worker", lines[0])
        # The jobs line appears only when an envelope carries environment.remote.
        self.assertIn("klt-sim-1", lines[2])
        self.assertEqual(len(evidence.environment_lines(local)), 2)
        # klt 0.8.0 (the pin) writes environment.backend at a single site,
        # always the provenance dict {"resolved", ...}, so the dict shape is
        # the only one the schema produces; a bare string cannot occur and
        # backend_of deliberately does not handle it.
        self.assertEqual(evidence.backend_of({"backend": {"resolved": "local"}}), "local")
        self.assertIsNone(evidence.backend_of({}))
        with self.assertRaises(AttributeError):
            evidence.backend_of({"backend": "local"})
        self.assertEqual(evidence.environment_lines({"x": {}})[1], "- backend: unrecorded")

    def test_corners_of_renders_each_distinct_corner(self):
        # A record quotes the corners the run used, each paired with its own
        # supply and temperature (issue #119). A per-axis reducer would render a
        # cross-product range here; run_conditions() would elide to (+2 more).
        env = {"corners": [
            {"process": "mos_tt", "supply_v": {"Vdd": 1.2}, "temperature_c": 27},
            {"process": "mos_ss", "supply_v": {"Vdd": 1.08}, "temperature_c": 125},
            {"process": "mos_ff", "supply_v": {"Vdd": 1.32}, "temperature_c": -40.0},
        ]}
        self.assertEqual(evidence.corners_of(env),
                         "mos_tt/1.2 V/27 C, mos_ss/1.08 V/125 C, mos_ff/1.32 V/-40 C")
        # distinct-preserving and order-preserving: a repeated corner collapses.
        env["corners"].append(dict(env["corners"][0]))
        self.assertEqual(evidence.corners_of(env).count("mos_tt"), 1)

    def test_corners_of_collapses_to_one_group_per_pvt_point(self):
        # A 32-sample Monte Carlo at one PVT point is ONE corner, not 32; a
        # Vc sweep varies supply_v.VC, which is not part of a PVT corner and
        # must never appear in the line.
        mc = {"corners": [{"process": "mos_ss_mismatch", "supply_v": {"Vdd": 1.08, "VC": 1.0},
                           "temperature_c": 125} for _ in range(32)]}
        self.assertEqual(evidence.corners_of(mc), "mos_ss_mismatch/1.08 V/125 C")
        sweep = {"corners": [{"process": "mos_tt", "supply_v": {"Vdd": 1.2, "VC": v}, "temperature_c": 27}
                             for v in (0.4, 0.6, 0.8)]}
        self.assertEqual(evidence.corners_of(sweep), "mos_tt/1.2 V/27 C")

    def test_corners_of_degrades_on_missing_fields(self):
        # No envelope (the NOT-RUN path) reads as "corner not recorded", the
        # fallback every record writer shares -- never a raise.
        self.assertEqual(evidence.corners_of(None), "corner not recorded")
        self.assertEqual(evidence.corners_of({}), "corner not recorded")
        self.assertEqual(evidence.corners_of({"corners": []}), "corner not recorded")
        # A corner missing a component omits only that component.
        partial = {"corners": [
            {"supply_v": {"Vdd": 1.2}, "temperature_c": 27},
            {"process": "mos_ss", "temperature_c": 125},
            {"process": "mos_tt", "supply_v": {}},
            {"process": None, "supply_v": {"Vdd": 1.32}, "temperature_c": -40},
        ]}
        self.assertEqual(evidence.corners_of(partial),
                         "1.2 V/27 C, mos_ss/125 C, mos_tt, 1.32 V/-40 C")

    def test_kind_and_basic_problems(self):
        self.assertEqual(evidence.kind(mc_env({"a": 1})), "mc")
        self.assertEqual(evidence.kind({"corners": [corner("a", {"vic": 1})]}, "vic"), "ic")
        self.assertEqual(evidence.kind({"corners": [corner("a", {"vic": 1})]}), "corners")
        self.assertEqual(evidence.kind({"corners": [corner("a", None)]}, "vic"), "corners")
        err = {"error": {"code": "batch_no_capacity", "message": "no capacity"}}
        self.assertIn("batch_no_capacity", evidence.basic_problems("e", err)[0])
        self.assertTrue(evidence.basic_problems("e", {"status": "fail", "corners": []}))

    def test_basic_problems_default_notice_policy(self):
        warn = {"severity": "warning", "code": "nonconvergence", "message": "Warning: Dynamic gmin stepping failed"}
        info = {
            "severity": "info",
            "code": "dc_homotopy_recovery",
            "message": "DC operating point recovered via source stepping",
            "recovered_via": "source_stepping",
        }
        err = {"severity": "error", "code": "model_load", "message": "model load failed"}
        unlabelled = {"code": "mystery", "message": "no severity"}

        env_notices = {
            "status": "pass",
            "corner_count": 1,
            "passed": 1,
            "corners": [{"corner_id": "tt/1.2V/27C", "diagnostics": [warn, info]}],
        }
        self.assertEqual(evidence.basic_problems("e", env_notices), [])
        notices = evidence.diagnostic_notices("e", env_notices)
        self.assertEqual(len(notices), 2)
        self.assertIn("e tt/1.2V/27C: [nonconvergence] Warning: Dynamic gmin stepping failed", notices[0])
        self.assertIn("(recovered via source_stepping)", notices[1])
        self.assertEqual(len(evidence.basic_problems("e", env_notices, notice_severity=())), 2)

        for diag in (err, unlabelled):
            env_bad = {
                "status": "pass",
                "corner_count": 1,
                "passed": 1,
                "corners": [{"corner_id": "tt/1.2V/27C", "diagnostics": [warn, diag]}],
            }
            problems = evidence.basic_problems("e", env_bad)
            self.assertEqual(len(problems), 1)
            self.assertIn(diag["message"], problems[0])

    def test_evidence_cli_records_warnings_and_fails_on_errors(self):
        warn = {"severity": "warning", "code": "nonconvergence", "message": "Warning: Dynamic gmin stepping failed"}
        err = {"severity": "error", "code": "model_load", "message": "model load failed"}
        src = os.path.join(ROOT, "sim", "pdk-smoke", "results", "20261113T232046Z", "inv_lv.envelope.json")
        script = os.path.join(HARNESS, "evidence.py")
        with tempfile.TemporaryDirectory() as tmp:
            env_path = os.path.join(tmp, "inv_lv.envelope.json")
            out_path = os.path.join(tmp, "record.md")
            with open(src, encoding="utf-8") as fh:
                env = json.load(fh)
            env["corners"][0]["diagnostics"] = [warn]
            with open(env_path, "w", encoding="utf-8") as fh:
                json.dump(env, fh)
            p = subprocess.run(
                [sys.executable, "-I", script, "--out", out_path, "--expect", "inv_lv=3", env_path],
                capture_output=True, text=True,
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            with open(out_path, encoding="utf-8") as fh:
                rec = fh.read()
            self.assertIn("## Simulator notices", rec)
            self.assertIn("Warning: Dynamic gmin stepping failed", rec)
            self.assertIn("## Verdict: PASS", rec)

            env["corners"][0]["diagnostics"] = [warn, err]
            with open(env_path, "w", encoding="utf-8") as fh:
                json.dump(env, fh)
            p = subprocess.run(
                [sys.executable, "-I", script, "--out", out_path, "--expect", "inv_lv=3", env_path],
                capture_output=True, text=True,
            )
            self.assertEqual(p.returncode, 1)
            with open(out_path, encoding="utf-8") as fh:
                rec = fh.read()
            self.assertIn("## Simulator notices", rec)
            self.assertIn("Warning: Dynamic gmin stepping failed", rec)
            self.assertIn("## Verdict: FAIL", rec)
            self.assertIn("model load failed", rec)

    def test_evidence_cli_rejects_empty_envelope_with_null_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = Path(tmp) / "inv_lv.envelope.json"
            out = Path(tmp) / "record.md"
            env.write_text(json.dumps({
                "status": "pass", "error": None, "corner_count": 0, "passed": 0, "corners": [],
            }))
            proc = subprocess.run(
                [sys.executable, "-I", os.path.join(HARNESS, "evidence.py"), "--out", str(out),
                 "--expect", "inv_lv=3", str(env)],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 1, proc.stderr)
            record = out.read_text()
            self.assertIn("## Verdict: FAIL", record)
            self.assertIn("envelope error payload is null", record)

    def test_evidence_cli_records_the_repeat_warning_if_the_control_is_unusable(self):
        src = Path(ROOT) / "sim" / "harness-example" / "results" / "20261018T022831Z"
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            ctl = tmp / "ctl.envelope.json"
            rep = tmp / "ctl_repeat.envelope.json"
            env = evidence.load(src / rep.name)
            env["corners"][0]["diagnostics"].append(
                {"severity": "warning", "code": "nonconvergence", "message": "repeat gmin warning"}
            )
            rep.write_text(json.dumps(env))
            out = tmp / "record.md"
            for payload, problem in (
                ('{"error": {"code": "batch_no_capacity", "message": "no capacity"}}', "batch_no_capacity"),
                ("{invalid JSON", "unreadable envelope"),
            ):
                with self.subTest(problem=problem):
                    ctl.write_text(payload)
                    proc = subprocess.run(
                        [sys.executable, "-I", os.path.join(HARNESS, "evidence.py"), "--out", str(out),
                         "--control", str(ctl), "--control-repeat", str(rep), str(src / "mc.envelope.json")],
                        capture_output=True, text=True,
                    )
                    self.assertEqual(proc.returncode, 1, proc.stderr)
                    self.assertNotIn("Traceback", proc.stderr)
                    rec = out.read_text()
                    self.assertIn("## Verdict: FAIL", rec)
                    self.assertIn(problem, rec)
                    self.assertRegex(rec, r"(?m)^- .*ctl_repeat.*\[nonconvergence\] repeat gmin warning")

    def test_cp_currents_records_warnings_and_fails_on_errors(self):
        warn = {"severity": "warning", "code": "nonconvergence", "message": "Warning: Dynamic gmin stepping failed"}
        err = {"severity": "error", "code": "model_load", "message": "model load failed"}
        cp_src = os.path.join(ROOT, "sim", "cp-currents", "results", "20261106T182524Z", "cp.envelope.json")
        ds_dir = os.path.join(ROOT, "sim", "delay-sanity", "results", "20261105T080322Z")
        script = os.path.join(ROOT, "sim", "cp-currents", "summarize.py")
        with tempfile.TemporaryDirectory() as tmp:
            cp_path = os.path.join(tmp, "cp.envelope.json")
            with open(cp_src, encoding="utf-8") as fh:
                env = json.load(fh)
            env["corners"][0]["diagnostics"] = [warn]
            with open(cp_path, "w", encoding="utf-8") as fh:
                json.dump(env, fh)
            p = subprocess.run(
                [sys.executable, "-I", script, tmp, ds_dir, "0"],
                capture_output=True, text=True,
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            with open(os.path.join(tmp, "record.md"), encoding="utf-8") as fh:
                rec = fh.read()
            self.assertIn("## Simulator notices", rec)
            self.assertIn("Warning: Dynamic gmin stepping failed", rec)
            self.assertIn("RESULT: PASS", rec)

            env["corners"][0]["diagnostics"] = [err]
            with open(cp_path, "w", encoding="utf-8") as fh:
                json.dump(env, fh)
            p = subprocess.run(
                [sys.executable, "-I", script, tmp, ds_dir, "0"],
                capture_output=True, text=True,
            )
            self.assertEqual(p.returncode, 6)
            with open(os.path.join(tmp, "record.md"), encoding="utf-8") as fh:
                rec = fh.read()
            self.assertIn("RESULT: NOT-RUN or incomplete (K6)", rec)
            self.assertIn("model load failed", rec)

    def test_cp_currents_screens_the_delay_sanity_input_to_k4(self):
        sim = Path(ROOT) / "sim"
        ds_src = sim / "delay-sanity" / "results" / "20261105T080322Z"
        cp_src = sim / "cp-currents" / "results" / "20261106T182524Z" / "cp.envelope.json"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            ds = out / "delay-sanity"
            ds.mkdir()
            shutil.copy(cp_src, out)
            for path in ds_src.glob("1GHz_*.envelope.json"):
                shutil.copy(path, ds)
            tt = ds / "1GHz_tt.envelope.json"
            env = evidence.load(tt)
            corner = next(c for c in env["corners"] if c["supply_v"]["VC"] == 0.9)
            warning = {"severity": "warning", "code": "nonconvergence", "message": "gmin stepping failed"}
            fault = {"severity": "error", "code": "model_load", "message": "model load failed"}
            corner["diagnostics"].append(warning)
            for expected in (0, 6):
                with self.subTest(expected=expected):
                    if expected:
                        corner["diagnostics"].append(fault)
                    tt.write_text(json.dumps(env))
                    proc = subprocess.run(
                        [sys.executable, "-I", str(sim / "cp-currents" / "summarize.py"), tmp, str(ds), "0"],
                        capture_output=True, text=True,
                    )
                    self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
                    record = (out / "record.md").read_text()
                    cid = corner["corner_id"]
                    self.assertIn(f"{tt} {cid}: [nonconvergence] gmin stepping failed", record)
                    if expected:
                        self.assertIn(f"{tt} {cid}: [model_load] model load failed", record)
                    else:
                        self.assertIn("RESULT: PASS", record)


if __name__ == "__main__":
    unittest.main()
