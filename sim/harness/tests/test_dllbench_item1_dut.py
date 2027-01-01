"""The item-1 DUT behind the row benches (issue #28, repoint): no simulator.

    python3 -I -m unittest discover -s sim/harness/tests -p 'test_dllbench_item1_dut.py'

The row benches' default DUT is design/netlist/dll_top.spice behind its bench
wrapper, described by sim/dut/dll_top.json. These tests pin what that repoint
changes in a built request set: the staged netlist and its identity, the
passive sections beside every MOS corner, the inverted control polarity and the
measured delay law that place the start states, the per-unit bound with its
batch split, presets that coincide running once, the reduced-set form, and the
absent-edge and simulator-notice paths a transistor-level DUT reaches and the
stand-in does not.
"""

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.dirname(HERE)
SIM = os.path.dirname(HARNESS)
ROOT = os.path.dirname(SIM)
sys.path.insert(0, HARNESS)

import dllbench  # noqa: E402
import evidence  # noqa: E402
import gridspec  # noqa: E402

DUT = os.path.join(SIM, "dut", "dll_top.json")
STANDIN = os.path.join(SIM, "standin", "dut.json")
EXTRACTED_DUT = os.path.join(SIM, "mc-spacing", "dut.json")
DESIGN_NETLIST = os.path.join(ROOT, "design", "netlist", "dll_top.spice")
WRAPPER = os.path.join(SIM, "dut", "dll_top_bench.spice")
PASSIVES = [{"lib": "libs.tech/ngspice/models/cornerRES.lib", "section": "res_typ"},
            {"lib": "libs.tech/ngspice/models/cornerCAP.lib", "section": "cap_typ"}]


def scratch(case):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    return tmp.name


def build(case, bench, dut=DUT, **kw):
    out = os.path.join(scratch(case), "o")
    dllbench.build(os.path.join(SIM, bench), out, dut, kw.get("f0", 1e9), 0.02, 5.0, "/osdi",
                   reduced=kw.get("reduced", False))
    return out


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def probe_of(axis):
    return "ic_seen" if axis == "vic" else f"{axis}_seen"


class Descriptor(unittest.TestCase):
    def test_the_descriptor_names_the_export_behind_its_wrapper(self):
        dut = evidence.load(DUT)
        self.assertFalse(dut["stand_in"])
        self.assertTrue(dut["supply_current"])
        self.assertEqual(dut["name"], "dll_top")
        self.assertEqual(dut["subckt"], "dll_top_bench")
        self.assertEqual(dut["netlist"], ["../../design/netlist/dll_top.spice", "dll_top_bench.spice"])
        self.assertEqual(dut["sections"], PASSIVES)
        for path in dllbench.dut_files(dut, os.path.dirname(DUT)):
            self.assertTrue(os.path.isfile(path), path)

    def test_the_wrapper_gives_the_export_the_testbench_port_contract(self):
        dut = evidence.load(DUT)
        with open(WRAPPER, encoding="utf-8") as fh:
            wrapper = fh.read()
        subckt = next(l for l in wrapper.splitlines() if l.startswith(".subckt dll_top_bench"))
        self.assertEqual(subckt.split()[2:], dut["ports"], "the wrapper's ports are the descriptor's, in order")
        self.assertEqual(dut["ports"], evidence.load(STANDIN)["ports"], "and the stand-in's: the testbench drives both alike")
        instance = next(l for l in wrapper.splitlines() if l.startswith("XDUT "))
        self.assertEqual(instance.split()[1:-1], dut["ports"] + ["0"])
        self.assertEqual(instance.split()[-1], "dll_top")
        with open(DESIGN_NETLIST, encoding="utf-8") as fh:
            top = next(l for l in fh if l.startswith(".subckt dll_top "))
        self.assertEqual(top.split()[2:], ["VDD", "REF", "EN", *[f"T{k}" for k in range(9)], "LOCK", "VCTRL", "VSS"])
        self.assertNotRegex(wrapper, r"(?mi)^BVBP")

    def test_the_wrapper_is_the_default_dut_and_the_stand_in_stays_selectable(self):
        self.assertEqual(dllbench.DEFAULT_DUT, DUT)
        self.assertTrue(os.path.isfile(STANDIN))
        with open(os.path.join(HARNESS, "bench-run.sh"), encoding="utf-8") as fh:
            self.assertIn('--dut "${BENCH_DUT:-${_BENCH_HARNESS_DIR}/../dut/dll_top.json}"', fh.read())


class DelayLaw(unittest.TestCase):
    def test_the_law_is_a_table_that_falls_with_the_control_voltage(self):
        dut = evidence.load(DUT)
        pts = dllbench.delay_law_points(dut)
        self.assertEqual(pts, sorted(pts))
        self.assertEqual(pts[-1][0], 1.0)
        self.assertEqual([d for _, d in pts], sorted((d for _, d in pts), reverse=True))

    def test_short_delay_is_at_the_high_rail_the_stand_in_s_opposite(self):
        self.assertEqual(dllbench.vc_at_min_delay(evidence.load(DUT)), 1.0)
        self.assertEqual(dllbench.vc_at_min_delay(evidence.load(STANDIN)), 0.0)
        for state, want in (("s1_min_rail", 1.0), ("s2_max_rail", 0.0), ("s3_mid", 0.5)):
            self.assertEqual(dllbench.state_axes(state, 1e-9, evidence.load(DUT))["vic"], want, state)
        self.assertEqual(dllbench.state_axes("s1_min_rail", 1e-9, evidence.load(STANDIN))["vic"], 0.0)

    def test_a_delay_inside_the_law_is_interpolated(self):
        dut = evidence.load(DUT)
        inside = 0.5 * (0.8100e-9 + 0.9014e-9)  # midway between two points at tt
        x = dllbench.vc_for_delay(dut, inside / 1.5, 1.5)
        self.assertAlmostEqual(x, 0.5 * (0.58333 + 0.66667), places=4)

    def test_a_boundary_the_line_cannot_reach_is_clipped_to_the_law_s_nearest_end(self):
        dut = evidence.load(DUT)
        for scale in (0.8, 0.9, 1.0, 1.1, 1.2):
            period = 1.0 / (1e9 * scale)
            # 0.5 T is under the line's minimum delay at every frequency of row 2
            self.assertLess(0.5 * period, dllbench.delay_law_points(dut)[-1][1])
            self.assertEqual(dllbench.vc_for_delay(dut, period, 0.5), 1.0, scale)
            # 1.5 T is over its largest tabulated delay: the lowest tabulated control voltage
            self.assertEqual(dllbench.vc_for_delay(dut, period, 1.5), 0.5, scale)
        self.assertEqual(dllbench.state_axes("s4a_half_T", 1e-9, dut)["vic"], 1.0)
        self.assertEqual(dllbench.state_axes("s4b_one_and_half_T", 1e-9, dut)["vic"], 0.5)

    def test_the_linear_law_still_reads_as_two_points(self):
        dut = evidence.load(STANDIN)
        law = dut["delay_law"]
        self.assertEqual(dllbench.delay_law_points(dut), [(0.0, law["min_s"]), (1.0, law["min_s"] + law["span_s"])])
        self.assertAlmostEqual(dllbench.vc_for_delay(dut, 1e-9, 1.5), (1.5e-9 - law["min_s"]) / law["span_s"])


class Built(unittest.TestCase):
    def test_request_source_follows_the_dut_descriptor(self):
        for dut, bench, source in ((DUT, "phase", "schematic"),
                                   (EXTRACTED_DUT, "mc-spacing", "extracted")):
            with self.subTest(dut=dut):
                out = build(self, bench, dut=dut)
                manifest = evidence.load(os.path.join(out, "manifest.json"))
                base = evidence.load(os.path.join(out, "base", "f100.base.request.json"))
                self.assertEqual(base["netlist_source"], source)
                for request in manifest["requests"]:
                    req = evidence.load(os.path.join(out, "requests", f"{request['tag']}.request.json"))
                    self.assertEqual(req["netlist_source"], source)

    def test_the_staged_netlist_is_the_export_then_the_wrapper_and_the_manifest_names_it(self):
        out = build(self, "phase")
        man = evidence.load(os.path.join(out, "manifest.json"))
        self.assertEqual([n["file"] for n in man["dut_netlists"]],
                         ["design/netlist/dll_top.spice", "sim/dut/dll_top_bench.spice"])
        self.assertEqual([n["sha256"] for n in man["dut_netlists"]], [sha256(DESIGN_NETLIST), sha256(WRAPPER)])
        with open(os.path.join(DESIGN_NETLIST), encoding="utf-8") as fh:
            first = fh.readline()
        with open(os.path.join(out, "decks", "dut", "dll_top.spice"), encoding="utf-8") as fh:
            staged = fh.read()
        self.assertTrue(staged.startswith(first))
        self.assertTrue(staged.rstrip().endswith(".ends dll_top_bench"))
        with open(os.path.join(out, "decks", "tb_f100.spice"), encoding="utf-8") as fh:
            deck = fh.read()
        self.assertIn(".include dut/dll_top.spice\nXdut vdd in en tap0 tap1 tap2 tap3 tap4 tap5 tap6 tap7 tap8 lock vc dll_top_bench", deck)
        self.assertIn("DUT: dll_top (item-1 netlist)", deck)

    def test_every_mos_corner_carries_the_passive_sections_and_checks_clean(self):
        for bench in ("phase", "lock-time", "false-lock", "power"):
            out = build(self, bench)
            self.assertEqual(dllbench.check(out), 0, bench)
            req = evidence.load(os.path.join(out, "requests", "f100.request.json"))
            self.assertEqual(req["corners"]["process"], [{"name": p, "sections": [p, *PASSIVES]}
                                                         for p in ("mos_tt", "mos_ss", "mos_ff", "mos_sf", "mos_fs")], bench)
            base = evidence.load(os.path.join(out, "base", "f100.base.request.json"))
            self.assertEqual(base["corners"] if "corners" in base else None, None, "the base request still owns no corner axis")

    def test_the_stand_in_keeps_bare_corners_and_no_per_unit_bound(self):
        out = build(self, "power", dut=STANDIN)
        req = evidence.load(os.path.join(out, "requests", "f100.request.json"))
        self.assertEqual(req["corners"]["process"], ["mos_tt", "mos_ss", "mos_ff", "mos_sf", "mos_fs"])
        self.assertNotIn("timeout_s", req["options"])
        self.assertNotIn("batch", req)
        self.assertEqual(req["analysis"]["args"].split()[3], dllbench.fnum(dllbench.TMAX_S))
        with open(os.path.join(out, "decks", "dut", "dll_standin.spice"), encoding="utf-8") as fh:
            self.assertIn("STAND-IN, not the item-1 netlist", fh.read())

    def test_the_per_unit_bound_rides_with_the_batch_split_and_the_deck_s_step(self):
        dut = evidence.load(DUT)
        for bench in ("phase", "false-lock"):
            out = build(self, bench)
            for req_path in sorted(os.listdir(os.path.join(out, "requests"))):
                req = evidence.load(os.path.join(out, "requests", req_path))
                self.assertEqual(req["options"]["timeout_s"], dut["timeout_s"])
                self.assertEqual(req["batch"], {"job_ceiling_check": "split"})
                self.assertEqual(req["analysis"]["args"].split()[3], dllbench.fnum(dut["tmax_s"]))
            man = evidence.load(os.path.join(out, "manifest.json"))
            self.assertEqual((man["timeout_s"], man["tmax_s"]), (dut["timeout_s"], dut["tmax_s"]))
            self.assertEqual(dllbench.check(out), 0)

    def test_a_unit_that_cannot_fit_one_fleet_job_is_refused_at_build(self):
        d = scratch(self)
        os.makedirs(os.path.join(d, "sim"))
        shutil.copytree(os.path.join(SIM, "dut"), os.path.join(d, "sim", "dut"))
        shutil.copytree(os.path.join(ROOT, "design"), os.path.join(d, "design"))
        path = os.path.join(d, "sim", "dut", "dll_top.json")
        dut = evidence.load(path)
        dut["timeout_s"] = dllbench.FLEET_JOB_CEILING_S - 120 + 1
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(dut, fh)
        with self.assertRaisesRegex(dllbench.BenchError, "job ceiling"):
            build(self, "power", dut=path)
        dut["timeout_s"] = dllbench.FLEET_JOB_CEILING_S - 120
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(dut, fh)
        self.assertEqual(dllbench.check(build(self, "power", dut=path)), 0)

    def test_start_state_presets_that_coincide_run_once_and_are_named(self):
        out = build(self, "false-lock")
        man = evidence.load(os.path.join(out, "manifest.json"))
        for req in man["requests"]:  # includes the late-clock request of 5d, which carries the same aliases
            names = [s["name"] for s in req["states"]]
            self.assertEqual(len(names), len(set(names)))
            self.assertEqual(req["state_aliases"], {"s4a_half_T": "s1_min_rail", "s4b_one_and_half_T": "s3_mid"}, req["tag"])
            self.assertNotIn("s4a_half_T", names)
        grid = evidence.load(os.path.join(out, "requests", "f100.request.json"))
        self.assertEqual(len(grid["corners"]["supply_v"]["vic"]), 3 * 6)
        self.assertEqual(dllbench.check(out), 0)

    def test_the_stand_in_s_own_half_t_boundary_is_the_rail_above_1_1_f0(self):
        """0.5 T at 1.1 and 1.2 f0 is under the stand-in's minimum delay too: its state 4a is state 1 there, and the build says so."""
        out = build(self, "false-lock", dut=STANDIN)
        man = evidence.load(os.path.join(out, "manifest.json"))
        for req in man["requests"]:
            alias = {"s4a_half_T": "s1_min_rail"} if req["tag"][:4] in ("f110", "f120") else {}
            self.assertEqual(req["state_aliases"], alias, req["tag"])
        for scale in sorted({r["tag"][:4] for r in man["requests"]}):
            n = sum(len(r["states"]) for r in man["requests"] if r["tag"][:4] == scale)
            self.assertEqual(n, 9 - len(man["requests"][[r["tag"] for r in man["requests"]].index(scale)]["state_aliases"]), scale)
        self.assertEqual(dllbench.check(out), 0)

    def test_the_record_names_the_netlist_the_step_and_the_aliases(self):
        out = build(self, "false-lock")
        man = evidence.load(os.path.join(out, "manifest.json"))
        man["requests"] = [man["requests"][2]]
        with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as fh:
            json.dump(man, fh)
        dllbench.grade(os.path.join(SIM, "false-lock"), out)
        with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertNotIn("STAND-IN", text)
        self.assertIn(f"- DUT netlist as run: `design/netlist/dll_top.spice` (`sha256:{sha256(DESIGN_NETLIST)}`)", text)
        self.assertIn(f"`sim/dut/dll_top_bench.spice` (`sha256:{sha256(WRAPPER)}`)", text)
        self.assertIn("VBP` is generated inside `dll_top` by `vbp_gen`", text)
        self.assertIn("transient max step 20 ps", text)
        self.assertIn("per-unit simulator bound 3000 s", text)
        self.assertIn("- start-state presets that coincide on this DUT (each run once): `s4a_half_T` = `s1_min_rail`, `s4b_one_and_half_T` = `s3_mid`", text)
        self.assertIn("no envelope (klt sim failed before reporting", text)
        self.assertIn("- harness: FAIL", text)


class ReducedSet(unittest.TestCase):
    def test_the_reduced_form_is_the_reduced_corners_from_the_bench_s_reduced_states(self):
        for bench in ("phase", "lock-time", "false-lock", "power"):
            out = build(self, bench, reduced=True)
            man = evidence.load(os.path.join(out, "manifest.json"))
            self.assertTrue(man["reduced_set"], bench)
            self.assertEqual(man["corners_per_state"], 3)
            self.assertEqual([r["tag"] for r in man["requests"]], ["f100"], bench)
            req = evidence.load(os.path.join(out, "requests", "f100.request.json"))
            self.assertEqual([s["name"] for s in man["requests"][0]["states"]], ["s5b_enable_while_running"], bench)
            self.assertEqual(len(req["corners"]["units"]), 3, bench)
            self.assertEqual(dllbench.check(out), 0, bench)
            for unit, corner in zip(req["corners"]["units"], evidence.load(os.path.join(SIM, "corners.json"))["reduced_set"]["corners"]):
                self.assertEqual(unit["process"], {"name": corner["process"], "sections": [corner["process"], *PASSIVES]})
                self.assertEqual((unit["supply_v"]["Vdd"], unit["temperature_c"]), (corner["Vdd"], corner["temperature_c"]))
                axes = man["requests"][0]["states"][0]["ic"]
                self.assertEqual({a: unit["supply_v"][a] for a in dllbench.AXES}, axes)
                self.assertEqual(axes["vton"], 200.0)
                self.assertEqual(axes["vic"], -1.0)

    def test_the_reduced_record_says_it_is_never_a_spec_result(self):
        out = build(self, "power", reduced=True)
        man = evidence.load(os.path.join(out, "manifest.json"))
        req = man["requests"][0]
        st = req["states"][0]
        corner = {"corner_id": "mos_tt/1.200V/27C", "status": "pass", "process": "mos_tt",
                  "supply_v": {"Vdd": 1.2, **st["ic"]}, "temperature_c": 27, "diagnostics": [],
                  "measurements": [{"name": "perr", "value": 0.5}, {"name": "vcpp", "value": 1e-3},
                                   {"name": "d8_64", "value": 0.74e-9}, {"name": "rail_hi", "value": 0.3},
                                   {"name": "rail_lo", "value": 0.9}, {"name": "lock_end", "value": 0.0},
                                   {"name": "pavg", "value": 1.5}]}
        corner["measurements"] += [{"name": probe_of(a), "value": st["ic"][a]} for a in dllbench.AXES]
        corner["measurements"].append({"name": "tclk_edge", "value": 5e-11})
        env = {"status": "fail", "passed": 0, "failed": 1, "errored": 0, "corner_count": 1,
               "environment": {"engine": "ngspice", "engine_version": "47"}, "corners": [corner]}
        with open(os.path.join(out, "f100.envelope.json"), "w", encoding="utf-8") as fh:
            json.dump(env, fh)
        self.assertEqual(dllbench.grade(os.path.join(SIM, "power"), out), 6)
        with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("**REDUCED SET.**", text)
        self.assertIn("never a recorded spec result (spec/decisions/0001)", text)
        self.assertIn("- harness: PASS", text)
        self.assertIn("| f100 | s5b_enable_while_running | 1 | 0 | 0 | 0 | 1 | 0 | - | 0 |", text)
        self.assertIn("rows 10 on this DUT: NOT all corners pass (1 corner(s) not locked in the window, so no figure "
                      "there is the row's; a result, not a harness fault)", text)


class ReducedSetReadOnce(unittest.TestCase):
    """One validated reduced set per build (issue #499).

    The builder read the reduced set for the manifest's `corners_per_state`
    and reopened the corner file for every request group. Row 8 emits a second
    group for the late-clock start, and sim/dll-top-smoke/near_lock_starts.py
    passes its own corner file through the build API, so the reads could
    disagree: with the set narrowing from three corners to one in between, the
    manifest expected 18 and 3 units over two requests of 6 and 1, and the
    structural checker rejected both. The count and every group now come from
    the one read.
    """

    def all_starts(self, corner_file=None):
        """Build the row-8 bench at 1 GHz from all nine start states on the
        reduced set, the grid near_lock_starts.py builds, and return OUT."""
        tmp = scratch(self)
        cfg = evidence.load(os.path.join(SIM, "false-lock", "bench.json"))
        cfg["freq_scales"] = [1.0]
        cfg["reduced_states"] = list(dllbench.STATES)
        with open(os.path.join(tmp, "bench.json"), "w", encoding="utf-8") as fh:
            json.dump(cfg, fh)
        out = os.path.join(tmp, "o")
        dllbench.build(tmp, out, DUT, 1e9, 0.02, 5.0, "/osdi", corners=corner_file, reduced=True)
        return out

    def test_the_count_and_every_group_come_from_one_read_of_the_corner_file(self):
        # A test hook: the reduced set answers with its three corners once,
        # then with its first corner only, as a corner file rewritten between
        # the count and the expansion would.
        reads = []
        real = gridspec.load_reduced_set

        def narrowing(path):
            reads.append(path)
            got = real(path)
            return got if len(reads) == 1 else {"units": got["units"][:1]}

        with mock.patch.object(gridspec, "load_reduced_set", narrowing):
            out = self.all_starts()
        man = evidence.load(os.path.join(out, "manifest.json"))
        self.assertEqual((man["corners_per_state"], man["reduced_set"]), (3, True))
        # six presets run at clock start 0 (4a and 4b alias 1 and 3 on this DUT); 5d is its own group
        self.assertEqual([(r["tag"], len(r["states"])) for r in man["requests"]], [("f100", 6), ("f100c200", 1)])
        for r in man["requests"]:
            req = evidence.load(os.path.join(out, "requests", f"{r['tag']}.request.json"))
            self.assertEqual(len(req["corners"]["units"]), 3 * len(r["states"]), r["tag"])
        self.assertEqual(dllbench.check(out), 0)
        self.assertEqual(len(reads), 1)

    def test_reduced_units_crosses_each_file_corner_with_every_state_in_the_file_s_order(self):
        corners = gridspec.load_reduced_set(os.path.join(SIM, "corners.json"))["units"]
        out = self.all_starts()
        for r in evidence.load(os.path.join(out, "manifest.json"))["requests"]:
            axes = [st["ic"] for st in r["states"]]
            units = evidence.load(os.path.join(out, "requests", f"{r['tag']}.request.json"))["corners"]["units"]
            self.assertEqual([(u["process"]["name"], u["temperature_c"], u["supply_v"]["Vdd"]) for u in units],
                             [(c["process"], c["temperature_c"], c["supply_v"]["Vdd"]) for c in corners for _ in axes], r["tag"])
            self.assertEqual([{a: u["supply_v"][a] for a in dllbench.AXES} for u in units],
                             [ax for _ in corners for ax in axes], r["tag"])
            for u in units:
                self.assertEqual(u["process"]["sections"], [u["process"]["name"], *PASSIVES])

    def test_a_full_grid_build_still_needs_no_reduced_set(self):
        # The read stays behind `reduced`: a corner file without a reduced_set
        # still builds the full grid, and is refused for the reduced form.
        tmp = scratch(self)
        spec = evidence.load(os.path.join(SIM, "corners.json"))
        spec.pop("reduced_set")
        corner_file = os.path.join(tmp, "corners.json")
        with open(corner_file, "w", encoding="utf-8") as fh:
            json.dump(spec, fh)
        out = os.path.join(tmp, "full")
        dllbench.build(os.path.join(SIM, "power"), out, DUT, 1e9, 0.02, 5.0, "/osdi", corners=corner_file)
        self.assertEqual(dllbench.check(out), 0)
        with self.assertRaises(gridspec.GridError):
            dllbench.build(os.path.join(SIM, "power"), os.path.join(tmp, "reduced"), DUT, 1e9, 0.02, 5.0, "/osdi",
                           corners=corner_file, reduced=True)


class AbsentEdges(unittest.TestCase):
    """A delay line parked where a tap has no edge: the figure is absent, not a simulator failure."""

    def cards(self, bench):
        req = evidence.load(os.path.join(build(self, bench), "requests", "f100.request.json"))
        return {m["name"]: m for m in req["measurements"]}

    def test_every_edge_triggered_card_is_optional_and_no_always_present_card_is(self):
        for bench in ("phase", "lock-time", "false-lock", "power"):
            cards = self.cards(bench)
            for name, m in cards.items():
                edge_based = bool(re.fullmatch(r"d\d_\d\d|c_\d\d|perr|s\d|sp\d|sperr\d|sterr|ds_\d+", name))
                self.assertEqual(bool(m.get("optional")), edge_based, f"{bench}:{name}")
            # The false-lock grader applies the tolerance to launch-traced
            # delays. Its ordinal perr card is only diagnostic.
            self.assertEqual("limits" in cards["perr"], bench != "false-lock")
            self.assertIn("limits", cards["vcpp"])

    def test_an_absent_predicate_reads_not_locked_and_fails_row_8(self):
        st = {"name": "s2_max_rail", "ic": {}, "ref_ns": 0.0}
        vals = {"vcpp": 1e-6, "rail_hi": 0.3, "rail_lo": 0.4, "lock_end": 0.0}
        f = dllbench.grade_corner("predicate", 1e-9, st, vals, 0.02)
        self.assertFalse(f["locked"])
        self.assertIsNone(f["delay_periods"])
        self.assertFalse(f["row8_pass"])
        self.assertTrue(f["lock_ok"])


class AbsentFigureVerdict(unittest.TestCase):
    """klt does not evaluate a limit on an absent optional measurement, so a corner whose edge-derived
    figures are all absent (vcpp and the rails still passing) must not let the limit rows read "all corners
    pass", nor exit 0: its predicate was never evaluated."""

    def graded(self, bench, absent, corner_ids=("x",)):
        out = build(self, bench, reduced=True)
        man = evidence.load(os.path.join(out, "manifest.json"))
        for req in man["requests"]:
            corners = []
            for st in req["states"]:
                v = {probe_of(a): st["ic"][a] for a in dllbench.AXES}
                v.update({"tclk_edge": 5e-11, "perr": 0.001, "vcpp": 1e-6, "d8_64": 1e-9, "rail_hi": 0.3,
                          "rail_lo": 0.9, "lock_end": 0.0, "pavg": 6.0, "sterr": 0.001,
                          **{f"sperr{k}": 0.001 for k in range(dllbench.TAPS - 1)}})
                for k in list(v):
                    if k in absent or re.fullmatch(r"d\d_\d\d|c_\d\d|s\d|sp\d|ds_\d+", k):
                        del v[k]
                for cid in corner_ids:
                    corners.append({"corner_id": cid, "status": "pass", "process": "mos_tt",
                                    "supply_v": {"Vdd": 1.2, **st["ic"]}, "temperature_c": 27, "diagnostics": [],
                                    "measurements": [{"name": k, "value": x, "status": "pass"} for k, x in v.items()]})
            env = {"status": "pass", "passed": len(corners), "failed": 0, "errored": 0, "corner_count": len(corners),
                   "environment": {"engine": "ngspice", "engine_version": "47"}, "corners": corners}
            with open(os.path.join(out, f"{req['tag']}.envelope.json"), "w", encoding="utf-8") as fh:
                json.dump(env, fh)
        rc = dllbench.grade(os.path.join(SIM, bench), out)
        with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
            return rc, fh.read()

    def test_false_lock_rows_do_not_pass_when_the_predicate_was_never_evaluated(self):
        rc, text = self.graded("false-lock", {"perr"})
        self.assertNotEqual(rc, 0)
        line = next(l for l in text.splitlines() if l.startswith("- rows 1, 2, 8 "))
        self.assertNotIn(": all corners pass", line)
        self.assertIn("NOT all corners pass", line)
        self.assertIn("limit was never evaluated", line)

    def test_phase_rows_do_not_pass_when_the_static_phase_figures_are_absent(self):
        rc, text = self.graded("phase", {"perr", "sterr", *(f"sperr{k}" for k in range(dllbench.TAPS - 1))})
        self.assertNotEqual(rc, 0)
        line = next(l for l in text.splitlines() if l.startswith("- rows 3, 4, 5 "))
        self.assertNotIn(": all corners pass", line)
        self.assertIn("limit was never evaluated", line)

    def test_the_verdict_names_each_unevaluated_corner_by_its_corner_id(self):
        ids = ("mos_tt/Vdd=1.200_vic=-1.000_vtclk=-1.000_vtdis=100000.000_vton=200.000_vtre=100000.000V/27C",
               "mos_ss/Vdd=1.080_vic=-1.000_vtclk=-1.000_vtdis=100000.000_vton=200.000_vtre=100000.000V/125C",
               "mos_ff/Vdd=1.320_vic=-1.000_vtclk=-1.000_vtdis=100000.000_vton=200.000_vtre=100000.000V/-40C")
        rc, text = self.graded("false-lock", {"perr"}, ids)
        self.assertNotEqual(rc, 0)
        line = next(l for l in text.splitlines() if l.startswith("- rows 1, 2, 8 "))
        self.assertEqual(line, "- rows 1, 2, 8 on this DUT: NOT all corners pass (3 corner(s) where a limit-bearing "
                         "figure was absent, so its limit was never evaluated: "
                         + "; ".join(f"f100/s5b_enable_while_running {cid}: perr absent" for cid in ids)
                         + "; a result, not a harness fault)")


class CornerTable(unittest.TestCase):
    """record.md carries one row per simulated corner with the figures the bench's rows grade."""

    def table(self, bench, **vals):
        out = build(self, bench, reduced=True)
        man = evidence.load(os.path.join(out, "manifest.json"))
        req = man["requests"][0]
        st = req["states"][0]
        v = {probe_of(a): st["ic"][a] for a in dllbench.AXES}
        v.update({"tclk_edge": 5e-11, "perr": 0.5, "vcpp": 1e-3, "d8_64": 0.74e-9, "rail_hi": 0.3, "rail_lo": 0.9,
                  "lock_end": 0.0, "vcmin": 0.7, "vcmax": 0.9})
        v.update(vals)
        corner = {"corner_id": "x", "status": "pass", "process": "mos_ff", "supply_v": {"Vdd": 1.32, **st["ic"]},
                  "temperature_c": -40, "diagnostics": [], "measurements": [{"name": k, "value": x} for k, x in v.items()]}
        env = {"status": "fail", "passed": 0, "failed": 1, "errored": 0, "corner_count": 1,
               "environment": {"engine": "ngspice", "engine_version": "47"}, "corners": [corner]}
        with open(os.path.join(out, "f100.envelope.json"), "w", encoding="utf-8") as fh:
            json.dump(env, fh)
        dllbench.grade(os.path.join(SIM, bench), out)
        with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
            text = fh.read()
        head = text.index("\nPer corner (SIMULATED;")
        return [l for l in text[head:].splitlines() if l.startswith("|")][2:]

    def test_every_profile_carries_the_predicate_figures_and_its_own(self):
        base = ["f100", "mos_ff / 1.32 V / -40 C", "s5b_enable_while_running", "740.0", "0.74", "50.00 %", "0.7000",
                "0.9000", "1.00", "no", "low"]
        self.assertEqual(self.table("false-lock"), ["| " + " | ".join(base) + " |"])
        self.assertEqual(self.table("lock-time"), ["| " + " | ".join(base[:4] + ["-", *base[4:]]) + " |"])
        row = self.table("power", pavg=1.234)[0]
        self.assertTrue(row.startswith("| " + " | ".join(base) + " |"), row)
        self.assertTrue(row.endswith(" | 1.234 |"), row)
        self.assertTrue(self.table("power")[0].endswith(" | - |"))
        phase = self.table("phase", **{f"s{k}": (k + 1) * 125e-12 for k in range(9)}, sperr0=0.01, sperr7=0.03, sterr=0.005)[0]
        self.assertTrue(phase.startswith("| " + " | ".join(base) + " |"), phase)
        self.assertTrue(phase.endswith(" | 125.0 / 250.0 / 375.0 / 500.0 / 625.0 / 750.0 / 875.0 / 1000.0 / 1125.0 | 3.00 % | 0.50 % |"), phase)

    def test_the_row_verdict_names_what_was_missed(self):
        def graded(bench, meas_status, **vals):
            out = build(self, bench, reduced=True)
            man = evidence.load(os.path.join(out, "manifest.json"))
            st = man["requests"][0]["states"][0]
            v = {probe_of(a): st["ic"][a] for a in dllbench.AXES}
            v.update({"tclk_edge": 5e-11, "perr": 0.001, "vcpp": 1e-6, "d8_64": 1e-9, "rail_hi": 0.3, "rail_lo": 0.9,
                      "lock_end": 1.0, "pavg": 6.0, "sterr": 0.001,
                      **{f"sperr{k}": 0.001 for k in range(dllbench.TAPS - 1)}})
            v.update(vals)
            corner = {"corner_id": "x", "status": "fail", "process": "mos_tt", "supply_v": {"Vdd": 1.2, **st["ic"]},
                      "temperature_c": 27, "diagnostics": [],
                      "measurements": [{"name": k, "value": x, "status": meas_status.get(k, "pass")} for k, x in v.items()]}
            env = {"status": "fail", "passed": 0, "failed": 1, "errored": 0, "corner_count": 1,
                   "environment": {"engine": "ngspice", "engine_version": "47"}, "corners": [corner]}
            with open(os.path.join(out, "f100.envelope.json"), "w", encoding="utf-8") as fh:
                json.dump(env, fh)
            self.assertEqual(dllbench.grade(os.path.join(SIM, bench), out), 6)
            with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
                return next(l for l in fh if l.startswith("- rows ")).rstrip("\n")

        line = graded("power", {"pavg": "fail"})
        self.assertIn("1 corner(s) over the power limit; a result, not a harness fault", line)
        line = graded("power", {}, perr=0.5)
        self.assertIn("1 corner(s) not locked in the window, so no figure there is the row's; a result", line)
        line = graded("power", {"pavg": "fail"}, perr=0.5)
        self.assertIn("1 corner(s) over the power limit; 1 corner(s) not locked in the window", line)
        line = graded("phase", {"sperr3": "fail"}, sperr3=0.05)
        self.assertIn("1 corner(s) over a phase-spacing or static-phase limit; a result, not a harness fault", line)

    def test_a_rail_park_and_a_missing_figure_read_as_they_are(self):
        row = self.table("power", rail_lo=0.01, vcmin=None, pavg=None)[0]
        self.assertEqual(row.split(" | ")[6:11], ["-", "0.9000", "1.00", "yes", "low"])
        self.assertTrue(row.endswith(" | - |"), row)
        self.assertEqual(self.table("false-lock", d8_64=None)[0].split(" | ")[3:6], ["-", "-", "50.00 %"])
        self.assertEqual(self.table("lock-time")[0].split(" | ")[4], "-")  # no lock time in a run that never locked


class Notices(unittest.TestCase):
    """A recovered operating point is quoted, not faulted; an error diagnostic still is."""

    def graded(self, diagnostics, **corner_over):
        out = build(self, "false-lock", reduced=True)
        man = evidence.load(os.path.join(out, "manifest.json"))
        req = man["requests"][0]
        st = req["states"][0]
        ic = st["ic"]
        vals = {probe_of(a): ic[a] for a in dllbench.AXES}
        vals.update({"tclk_edge": 5e-11, "perr": 0.5, "vcpp": 1e-6, "d8_64": 0.74e-9,
                     "d8_61": 0.5e-9, "d8_62": 0.5e-9,
                     "rail_hi": 0.3, "rail_lo": 1.19, "lock_end": 0.0})
        vals.update(corner_over)
        corner = {"corner_id": "mos_tt/1.200V/27C", "status": "pass", "process": "mos_tt",
                  "supply_v": {"Vdd": 1.2, **ic}, "temperature_c": 27, "diagnostics": diagnostics,
                  "measurements": [{"name": k, "value": v} for k, v in vals.items()]}
        env = {"status": "fail", "passed": 0, "failed": 1, "errored": 0, "corner_count": 1,
               "diagnostic_counts": {"by_severity": {d.get("severity", "none"): 1 for d in diagnostics}},
               "environment": {"engine": "ngspice", "engine_version": "47"}, "corners": [corner]}
        with open(os.path.join(out, "f100.envelope.json"), "w", encoding="utf-8") as fh:
            json.dump(env, fh)
        status = dllbench.grade(os.path.join(SIM, "false-lock"), out)
        with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
            return status, fh.read()

    def test_a_recovered_operating_point_is_a_notice_and_the_rows_still_get_a_verdict(self):
        rec = {"severity": "warning", "code": "nonconvergence", "message": "Warning: Dynamic gmin stepping failed",
               "recovered_via": "source stepping"}
        status, text = self.graded([rec])
        self.assertEqual(status, 6)
        self.assertIn("- harness: PASS", text)
        self.assertIn("Simulator notices the envelopes recorded (no error-severity diagnostic; graded anyway):", text)
        self.assertIn("- f100.envelope.json mos_tt/1.200V/27C: [nonconvergence] Warning: Dynamic gmin stepping failed (recovered via source stepping)", text)
        self.assertIn("row 12 end-of-run LOCK on this DUT: all corners pass", text)
        info = {"severity": "info", "code": "measurement_absent", "message": "optional measurement 'd8_01' produced no value"}
        status, text = self.graded([rec, info])
        self.assertEqual(status, 6)
        self.assertIn("- harness: PASS", text)
        self.assertIn("[measurement_absent] optional measurement 'd8_01'", text)

    def test_an_error_severity_or_unlabelled_diagnostic_is_a_harness_fault(self):
        for diag in ({"severity": "error", "code": "timestep_too_small", "message": "aborted"},
                     {"code": "mystery", "message": "no severity at all"}):
            status, text = self.graded([diag])
            self.assertEqual(status, 1, diag)
            self.assertIn("- harness: FAIL", text, diag)
            self.assertIn("NO VERDICT", text, diag)
            self.assertIn(f"[{diag['code']}]", text, diag)


class ExpensiveGrids(unittest.TestCase):
    """With a per-unit bound a grid is one fleet job per unit: the runner refuses a large one until it is acknowledged."""

    def test_units_counts_every_start_state_run_and_names_the_bound(self):
        bound = evidence.load(DUT)["timeout_s"]
        self.assertEqual(dllbench.units(build(self, "false-lock")), (315 * 5, bound))
        self.assertEqual(dllbench.units(build(self, "lock-time")), (315, bound))
        self.assertEqual(dllbench.units(build(self, "power")), (45, bound))
        self.assertEqual(dllbench.units(build(self, "lock-time", reduced=True)), (3, bound))
        self.assertEqual(dllbench.units(build(self, "power", dut=STANDIN)), (45, None))

    def test_the_runner_refuses_a_large_grid_before_the_first_submit(self):
        with open(os.path.join(HARNESS, "bench-run.sh"), encoding="utf-8") as fh:
            runner = fh.read()
        refusal = runner.index("read -r grid_units bound < <(python3 -I")
        submit = runner.index("sim_submit ")
        self.assertLess(refusal, submit)
        self.assertIn('"${bound}" != "-" && "${grid_units}" -gt "${BENCH_MAX_UNITS:-60}" && "${BENCH_CONFIRM_UNITS:-}" != "${grid_units}"', runner)
        self.assertIn("return 2", runner[refusal:submit])
        self.assertIn("BENCH_CONFIRM_UNITS=<n>", runner)


class ShardedBatchProvenance(unittest.TestCase):
    def remote(self):
        return {"job_ids": ["klt-sim-a", "klt-sim-b"], "runner_compatibility": "match",
                "fleet": [{"job_id": "klt-sim-a", "instance_type": "c7i.2xlarge", "lifecycle": "spot"}, None,
                          {"job_id": "klt-sim-b", "instance_type": "c7i.xlarge", "lifecycle": "spot"}]}

    def test_a_split_run_records_its_jobs_and_never_a_null_shard(self):
        facts = evidence.remote_facts(self.remote())
        self.assertEqual(facts, {"job_ids": ["klt-sim-a", "klt-sim-b"], "instance_types": ["c7i.2xlarge", "c7i.xlarge"],
                                 "lifecycles": ["spot"]})
        lines = evidence.environment_lines({"f100": {"engine": "ngspice", "engine_version": "47",
                                                     "backend": {"resolved": "batch"}, "remote": self.remote()}})
        self.assertEqual(lines[-1], '- batch jobs: {"f100": ' + json.dumps(facts) + "}")

    def test_a_one_job_run_keeps_its_single_block(self):
        single = {"job_id": "klt-sim-1", "instance_type": "c7i.2xlarge", "ami_id": "ami-1234", "lifecycle": "spot"}
        self.assertEqual(evidence.remote_facts(single), single)
        self.assertEqual(evidence.remote_facts({}), {k: None for k in ("job_id", "instance_type", "ami_id", "lifecycle")})
        self.assertEqual(evidence.remote_facts(None), {k: None for k in ("job_id", "instance_type", "ami_id", "lifecycle")})


class Bundle(unittest.TestCase):
    def test_a_bare_section_stays_bare_and_a_bundled_one_names_its_own_libraries(self):
        self.assertEqual(gridspec.process_bundle("mos_tt", []), "mos_tt")
        self.assertEqual(gridspec.process_bundle("mos_tt", PASSIVES), {"name": "mos_tt", "sections": ["mos_tt", *PASSIVES]})
        base = {"netlist": "d", "models": {"pdk": "ihp-sg13g2", "lib": "l"}}
        req = gridspec.build_request(base, {"process": ["mos_tt", "mos_ss"], "temperature_c": [27], "supply_v": {"Vdd": [1.2]}},
                                     sections=PASSIVES)
        self.assertEqual([p["name"] for p in req["corners"]["process"]], ["mos_tt", "mos_ss"])
        self.assertEqual(req["corners"]["process"][0]["sections"], ["mos_tt", *PASSIVES])
        self.assertEqual(gridspec.build_request(base, {"process": ["mos_tt"]}, sections=None)["corners"]["process"], ["mos_tt"])

    def test_sections_do_not_stack_on_a_bundle_twice(self):
        with self.assertRaises(gridspec.GridError):
            gridspec.build_request({"netlist": "d"}, {"process": [gridspec.process_bundle("mos_tt", PASSIVES)]}, sections=PASSIVES)


class ReviewRound(unittest.TestCase):
    """Cases a review of #384 reached on documented inputs: a partial klt rollup, a late-starting clock,
    manifests saved by the previous builder, and a column whose run cannot fit the fleet's job ceiling."""

    def partial_run(self, bench):
        out = build(self, bench, reduced=True)
        man = evidence.load(os.path.join(out, "manifest.json"))
        req = man["requests"][0]
        request = evidence.load(os.path.join(out, "requests", f"{req['tag']}.request.json"))
        # Match klt 0.10.0 with a DC-low tap: each optional card is present
        # with status "absent", including cards without limits.
        corners = []
        skipped = []
        for i, unit in enumerate(request["corners"]["units"]):
            cid = f"corner-{i}"
            v = {probe_of(a): unit["supply_v"][a] for a in dllbench.AXES}
            v.update(tclk_edge=5e-11, rail_lo=0.6, rail_hi=0.6, vcmin=0.6, vcmax=0.6)
            # The tap stays low, but the ideal REF train is still present.
            for j in range(dllbench.SAMPLE_STEP, req["window"]["j_end"] + 1, dllbench.SAMPLE_STEP):
                v[f"te_{j}"] = v["tclk_edge"] + (j - 1) * req["period_s"]
            measurements = []
            for card in request["measurements"]:
                name = card["name"]
                if card.get("optional"):
                    measurements.append({"name": name, "value": None, "status": "absent"})
                    skipped.append({"reason": "unavailable_measurement"})
                else:
                    measurements.append({"name": name, "value": v.get(name, 0.0), "status": "pass"})
            corners.append({"corner_id": cid, "status": "pass", "supply_v": unit["supply_v"],
                            "measurements": measurements})
        env = {"status": "pass_partial", "passed": len(corners), "failed": 0, "errored": 0, "inconclusive": 0,
               "corner_count": len(corners), "coverage": {"known": True, "skipped": skipped},
               "environment": {"engine": "ngspice", "engine_version": "47"}, "corners": corners}
        return out, req, env

    def grade_partial(self, out, req, env):
        with open(os.path.join(out, f"{req['tag']}.envelope.json"), "w", encoding="utf-8") as fh:
            json.dump(env, fh)
        rc = dllbench.grade(None, out)
        with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
            return rc, fh.read()

    def test_a_tap_with_no_edge_is_a_completed_run_with_a_failed_row_8(self):
        """klt rolls a corner whose only absent figures are optional into `pass_partial`."""
        for bench in ("false-lock", "lock-time", "phase", "power"):
            rc, text = self.grade_partial(*self.partial_run(bench))
            self.assertEqual(rc, 6, bench)
            self.assertIn("- harness: PASS", text, bench)
            self.assertNotIn("NO VERDICT", text, bench)
            self.assertIn("NOT all corners pass", text, bench)

    def test_optional_absence_does_not_mask_an_incomplete_run(self):
        for defect in ("required absent", "required omitted", "corner missing", "corner error",
                       "coverage skip", "optional error"):
            with self.subTest(defect=defect):
                out, req, env = self.partial_run("false-lock")
                corner = env["corners"][0]
                measures = {m["name"]: m for m in corner["measurements"]}
                if defect == "required absent":
                    measures["vcpp"].update(status="absent", value=None)
                elif defect == "required omitted":
                    corner["measurements"].remove(measures["tclk_edge"])
                elif defect == "corner missing":
                    env["corners"].pop()
                    env["passed"] = env["corner_count"] = len(env["corners"])
                elif defect == "corner error":
                    corner["status"] = "error"
                elif defect == "coverage skip":
                    env["coverage"]["skipped"].append({"reason": "unrecognized_limit_key"})
                elif defect == "optional error":
                    measures["perr"]["status"] = "error"
                rc, text = self.grade_partial(out, req, env)
                self.assertEqual(rc, 1)
                self.assertIn("- harness: FAIL", text)
                self.assertIn("NO VERDICT", text)

    def test_the_late_clock_state_is_windowed_on_its_own_clock(self):
        for bench in ("false-lock", "lock-time"):
            out = build(self, bench, dut=STANDIN)
            man = evidence.load(os.path.join(out, "manifest.json"))
            run = man["run_s"]
            self.assertEqual(dllbench.check(out), 0, bench)
            late = [r for r in man["requests"] if r["clock_start_s"] > 0]
            self.assertEqual(sorted(r["tag"] for r in late), sorted(f"{r['tag'][:4]}c200" for r in man["requests"]
                                                                      if r["clock_start_s"] == 0), bench)
            for r in man["requests"]:
                self.assertEqual([s["name"] for s in r["states"]] == ["s5d_clock_late"], r["clock_start_s"] > 0, bench)
                edges = int((run - r["clock_start_s"]) / r["period_s"])
                self.assertEqual(r["window"]["j_end"], edges - dllbench.TAIL_CYCLES, bench)
                req = evidence.load(os.path.join(out, "requests", f"{r['tag']}.request.json"))
                for m in req["measurements"]:
                    for j in re.findall(r"rise=(\d+)", m["spice"]):
                        self.assertLessEqual(int(j), edges, f"{bench} {r['tag']} {m['name']}")
                    for t in ([] if m["name"].endswith("_seen") else re.findall(r"(?:from|to|at)=([0-9.e+-]+)", m["spice"])):
                        self.assertLessEqual(float(t), run, f"{bench} {r['tag']} {m['name']}")
                    if m["name"] in ("vcmax", "vcmin"):
                        self.assertGreaterEqual(float(re.search(r"from=([0-9.e+-]+)", m["spice"]).group(1)),
                                                r["clock_start_s"])
            self.assertEqual({s["name"] for r in man["requests"] for s in r["states"]}, set(dllbench.STATES), bench)

    def test_a_manifest_saved_by_the_previous_builder_still_checks_and_grades(self):
        out = build(self, "false-lock", dut=STANDIN)
        mpath = os.path.join(out, "manifest.json")
        man = evidence.load(mpath)
        for key in ("corners_per_state", "reduced_set", "sections", "timeout_s", "tmax_s", "dut_note", "dut_netlists"):
            man.pop(key, None)
        for r in man["requests"]:
            r.pop("state_aliases", None)
        with open(mpath, "w", encoding="utf-8") as fh:
            json.dump(man, fh)
        self.assertEqual(dllbench.check(out), 0)
        n, bound = dllbench.units(out)
        self.assertEqual((n, bound), (45 * sum(len(r["states"]) for r in man["requests"]), None))
        self.assertEqual(dllbench.grade(os.path.join(SIM, "false-lock"), out), 1)  # no envelopes: a fault, not a crash
        with open(os.path.join(out, "record.md"), encoding="utf-8") as fh:
            self.assertIn("- corners per start state: 45", fh.read())

    def test_a_column_whose_run_cannot_fit_the_job_ceiling_is_refused_at_build(self):
        for bench in ("phase", "power", "lock-time", "false-lock"):
            out = os.path.join(scratch(self), "o")
            with self.assertRaises(dllbench.BenchError) as ctx:
                dllbench.build(os.path.join(SIM, bench), out, DUT, 5e8, 0.05, 5.0, "/osdi", reduced=True)
            self.assertIn("job ceiling", str(ctx.exception))
        out = build(self, "phase", reduced=True)  # the 1 GHz column keeps its 3000 s bound
        self.assertEqual(dllbench.units(out), (3, 3000))


if __name__ == "__main__":
    unittest.main()
