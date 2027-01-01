"""The lock-detector slow-ramp probe (issue #320) is generated and graded by one tool.

`sim/lock-detector-smoke/ramp_probe.py` writes the five decks and requests of the
probe -- a quiet 0.600 V baseline, then a linear VCTRL ramp of 0, +-4 or +-6 mV per
64 cycles held for 300 cycles, then the ramp's end value held flat -- and, once the
envelopes come back from the batch fleet, evaluates the row-12 predicate at every REF
edge and classifies the LOCK release. The tests here pin the stimulus and the
evaluation on hand-computed cases; nothing simulates.
"""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(os.path.dirname(HERE))
PROBE = os.path.join(SIM, "lock-detector-smoke", "ramp_probe.py")
NETLIST = os.path.join(SIM, "..", "design", "netlist", "lock_detector.spice")

_SPEC = importlib.util.spec_from_file_location("lock_detector_ramp_probe", PROBE)
probe = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(probe)

REDUCED_SET = [("mos_tt", 1.2, 27), ("mos_ss", 1.08, 125), ("mos_ff", 1.32, -40)]
PASSIVES = [
    {"lib": "libs.tech/ngspice/models/cornerRES.lib", "section": "res_typ"},
    {"lib": "libs.tech/ngspice/models/cornerCAP.lib", "section": "cap_typ"},
]
HALF = {"frac_of": "Vdd", "fraction": 0.5}
N_EDGES = 800


def edge(k):
    """The ideal 50 % rising crossing of REF edge `k`."""
    return probe.EDGE0 + k * probe.PERIOD


def hierarchy(netlist):
    """{subckt: {"nodes": set, "instances": {instance: subckt}}} of a flattened netlist.

    ngspice folds node names to lower case (`XMOV` becomes `xdut.xmov`), so every
    name here is folded too.
    """
    lines = active(netlist)
    defined = {
        ln.split()[1].lower() for ln in lines if ln.lower().startswith(".subckt")
    }
    scopes = {}
    current = None
    for line in lines:
        tok = [t.lower() for t in line.split()]
        if tok[0] == ".subckt":
            current = tok[1]
            scopes[current] = {"nodes": set(tok[2:]), "instances": {}}
        elif tok[0] == ".ends":
            current = None
        elif current and tok[0].startswith("x"):
            nodes = [t for t in tok[1:] if "=" not in t]
            if tok[-1] in defined:
                scopes[current]["instances"][tok[0]] = tok[-1]
                nodes = nodes[:-1]
            scopes[current]["nodes"].update(nodes)
    return scopes


def active(text):
    """The SPICE statements of `text`: every line that is neither blank nor a comment."""
    return [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("*")]


def crossings(name, times, edges, **extra):
    entry = {
        "name": name,
        "value": len(times),
        "status": "pass",
        "unit": None,
        "crossings": {"times": list(times), "edges": list(edges), "truncated": False},
    }
    entry.update(extra)
    return entry


def synthetic_envelope(case, lock_events, scalars=None):
    """A reduced-set envelope of `case`, as `klt sim` would report it (the same readings in
    every corner).

    REF and TAPN cross on the ideal grid; `lock_events` is a list of
    (edge index, "rise" / "fall") for `v(lock)` at half the supply.
    """
    vdd = 1.2
    lock = [(edge(k), e) for k, e in lock_events]
    meas = [
        crossings("t_ref", [edge(k) for k in range(N_EDGES)], ["rise"] * N_EDGES),
        crossings(
            "t_tapn",
            [edge(k) + probe.PERIOD for k in range(N_EDGES - 1)],
            ["rise"] * (N_EDGES - 1),
        ),
        crossings("t_still", [], []),
        crossings("t_good", [], []),
        crossings("t_to", [], []),
        crossings("t_lock", [t for t, _ in lock], [e for _, e in lock]),
    ]
    for name, value in (scalars or {}).items():
        meas.append({"name": name, "value": value, "unit": "V", "status": "pass"})
    return {
        "schema_version": 3,
        "status": "pass",
        "netlist": {"path": f"../decks/{case}.spice", "scope": "repo"},
        "environment": {
            "engine": "ngspice",
            "engine_version": "47",
            "remote": {"job_id": "klt-sim-000000000000"},
        },
        "corners": [
            {
                "corner_id": f"{process}/{supply:.3f}V/{temp}C",
                "process": process,
                "supply_v": {"Vdd": supply},
                "temperature_c": temp,
                "status": "pass",
                "measurements": meas,
                "diagnostics": [],
            }
            for process, supply, temp in REDUCED_SET
        ],
    }


def by_name(measurements):
    return {m["name"]: m for m in measurements}


class Stimulus(unittest.TestCase):
    def test_pwl_is_quiet_then_a_linear_ramp_then_flat(self):
        for case, slope in probe.CASES.items():
            with self.subTest(case=case):
                pts = probe.pwl(slope)
                self.assertEqual([t for t, _ in pts], [0.0, 300e-9, 600e-9, 800e-9])
                self.assertEqual(pts[0][1], 0.6)
                self.assertEqual(pts[1][1], 0.6)
                self.assertAlmostEqual(pts[2][1], 0.6 + slope * 300.0 / 64.0)
                self.assertEqual(pts[3][1], pts[2][1])

    def test_ramp_introduces_no_voltage_step(self):
        pts = probe.pwl(6e-3)
        for t in (300e-9, 600e-9):
            self.assertAlmostEqual(
                probe.pwl_value(pts, t - 1e-15), probe.pwl_value(pts, t)
            )
            self.assertAlmostEqual(
                probe.pwl_value(pts, t + 1e-15), probe.pwl_value(pts, t)
            )

    def test_body_delays_tapn_by_one_period_on_rail_scaled_clocks(self):
        lines = active(probe.body("up6"))
        self.assertEqual(
            lines,
            [
                "Vdd vdd 0 1.2",
                "Vck ck 0 PULSE(0 1 0.5n 30p 30p 0.47n 1n)",
                "Vt0 t0 0 PULSE(0 1 1.5n 30p 30p 0.47n 1n)",
                "Bref ref 0 V = v(vdd)*v(ck)",
                "Btapn tapn 0 V = v(vdd)*v(t0)",
                "Vctrl vctrl 0 PWL(0 0.6 300n 0.6 600n 0.628125 800n 0.628125)",
                "XDUT ref tapn vctrl lock vdd 0 lock_detector",
                "Cl lock 0 20f",
            ],
        )
        for case in probe.CASES:
            with self.subTest(case=case):
                self.assertNotIn(
                    "1.2 ",
                    " ".join(l for l in active(probe.body(case)) if "PULSE" in l),
                )

    def test_body_comment_states_the_largest_span_of_its_case(self):
        note = {
            "flat": "its largest value is 0 mV, so it never reaches 5 mV.",
            "up4": "its largest value is 4 mV, so it never reaches 5 mV.",
            "dn4": "its largest value is 4 mV, so it never reaches 5 mV.",
            "up6": "below 5 mV up to edge 352, at least 5 mV from edge 353 to edge 610, below again "
            "from edge 611.",
            "dn6": "below 5 mV up to edge 352, at least 5 mV from edge 353 to edge 610, below again "
            "from edge 611.",
        }
        for case, text in note.items():
            with self.subTest(case=case):
                self.assertIn("* REF rising edge: " + text, probe.body(case))

    def test_parse_pwl_reads_back_what_the_body_writes(self):
        for case, slope in probe.CASES.items():
            with self.subTest(case=case):
                line = next(
                    l for l in active(probe.body(case)) if l.startswith("Vctrl")
                )
                for (t, v), (t0, v0) in zip(probe.parse_pwl(line), probe.pwl(slope)):
                    self.assertAlmostEqual(t, t0, places=18)
                    self.assertAlmostEqual(v, v0, places=12)


class RollingSpan(unittest.TestCase):
    def test_six_mv_ramp_crosses_the_limit_between_edges_352_and_353(self):
        pts = probe.pwl(6e-3)
        before = probe.pwl_span(pts, edge(352 - 64), edge(352))
        at = probe.pwl_span(pts, edge(353 - 64), edge(353))
        self.assertAlmostEqual(before, 6e-3 * 52.515 / 64.0)
        self.assertAlmostEqual(at, 6e-3 * 53.515 / 64.0)
        self.assertLess(before, probe.SPAN_LIMIT)
        self.assertGreaterEqual(at, probe.SPAN_LIMIT)

    def test_a_window_inside_the_ramp_spans_one_slope(self):
        for slope in (6e-3, -6e-3, 4e-3, -4e-3):
            with self.subTest(slope=slope):
                pts = probe.pwl(slope)
                for k in (364, 400, 599):
                    self.assertAlmostEqual(
                        probe.pwl_span(pts, edge(k - 64), edge(k)), abs(slope)
                    )

    def test_the_span_clears_between_edges_610_and_611(self):
        pts = probe.pwl(6e-3)
        self.assertGreaterEqual(
            probe.pwl_span(pts, edge(610 - 64), edge(610)), probe.SPAN_LIMIT
        )
        self.assertLess(
            probe.pwl_span(pts, edge(611 - 64), edge(611)), probe.SPAN_LIMIT
        )
        self.assertEqual(probe.pwl_span(pts, edge(664 - 64), edge(664)), 0.0)

    def test_controls_and_the_baseline_never_reach_the_limit(self):
        for slope in (0.0, 4e-3, -4e-3):
            with self.subTest(slope=slope):
                pts = probe.pwl(slope)
                spans = [
                    probe.pwl_span(pts, edge(k - 64), edge(k))
                    for k in range(64, N_EDGES)
                ]
                self.assertLess(max(spans), probe.SPAN_LIMIT)
        pts = probe.pwl(6e-3)
        self.assertEqual(probe.pwl_span(pts, edge(200 - 64), edge(200)), 0.0)

    def test_an_interior_extremum_sets_the_span(self):
        pts = [(0.0, 0.0), (1e-9, 1.0), (2e-9, 0.0)]
        self.assertEqual(probe.pwl_span(pts, 0.0, 2e-9), 1.0)
        self.assertEqual(probe.pwl_span(pts, 1e-9, 2e-9), 1.0)
        self.assertEqual(probe.pwl_span(pts, 0.5e-9, 1.5e-9), 0.5)

    def test_violation_edges_on_the_ideal_grid(self):
        self.assertEqual(probe.violation_edges(probe.pwl(6e-3)), (353, 610))
        self.assertEqual(probe.violation_edges(probe.pwl(-6e-3)), (353, 610))
        for slope in (0.0, 4e-3, -4e-3):
            with self.subTest(slope=slope):
                self.assertEqual(probe.violation_edges(probe.pwl(slope)), (None, None))


class SpiceNumber(unittest.TestCase):
    def test_suffixes_any_case(self):
        for token, want in [
            ("100N", 1e-7),
            ("100n", 1e-7),
            ("100Meg", 1e8),
            ("100K", 1e5),
            ("1T", 1e12),
            ("1t", 1e12),
            ("1f", 1e-15),
            ("1a", 1e-18),
            ("2g", 2e9),
            ("5m", 5e-3),
            ("1p", 1e-12),
            ("1u", 1e-6),
            ("1.5e-3", 1.5e-3),
            ("-.5", -0.5),
            ("+3", 3.0),
            ("353.515n", 353.515e-9),
        ]:
            with self.subTest(token=token):
                self.assertAlmostEqual(probe.spice_number(token) / want, 1.0)

    def test_rejects_non_numbers_and_unknown_suffixes(self):
        for token in ["100@", "", "n", "1.2.3", "1e", "1x", "abc"]:
            with self.subTest(token=token), self.assertRaises(ValueError):
                probe.spice_number(token)


class Request(unittest.TestCase):
    def test_every_node_a_card_names_exists_under_the_dut(self):
        """A `v(xdut.a.b)` that names no real node becomes a floating node in ngspice and
        the operating point fails on every corner; catch it here, without a simulator."""
        with open(NETLIST, encoding="utf-8") as fh:
            scopes = hierarchy(fh.read())
        self.assertEqual(scopes["lock_detector"]["instances"]["xmov"], "vmov_cmp")
        self.assertIn("vsa", scopes["vmov_cmp"]["nodes"])
        for case in probe.CASES:
            refs = sorted(
                set(
                    re.findall(
                        r"v\((xdut\.[a-z0-9.]+)\)",
                        json.dumps(probe.request(case, "/osdi")),
                    )
                )
            )
            self.assertTrue(refs, case)
            for ref in refs:
                with self.subTest(case=case, node=ref):
                    scope = "lock_detector"
                    parts = ref.split(".")[1:]
                    for i, part in enumerate(parts):
                        if part in scopes[scope]["instances"]:
                            scope = scopes[scope]["instances"][part]
                            self.assertLess(
                                i,
                                len(parts) - 1,
                                f"{ref}: {part} is an instance, not a node",
                            )
                        else:
                            self.assertIn(part, scopes[scope]["nodes"])
                            self.assertEqual(
                                i,
                                len(parts) - 1,
                                f"{ref}: {part} is a node, not a scope",
                            )

    def test_three_reduced_set_units_with_typical_passives(self):
        units = probe.request("up6", "/osdi")["corners"]["units"]
        self.assertEqual(
            [
                (u["process"]["name"], u["supply_v"]["Vdd"], u["temperature_c"])
                for u in units
            ],
            REDUCED_SET,
        )
        for u, (section, _, _) in zip(units, REDUCED_SET):
            self.assertEqual(u["process"]["sections"], [section] + PASSIVES)

    def test_corners_follow_the_shared_reduced_set(self):
        moved = [{"process": "mos_fs", "Vdd": 1.1, "temperature_c": 85}]
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "corners.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"schema": 1, "reduced_set": {"corners": moved}}, fh)
            saved = probe.CORNERS
            probe.CORNERS = path
            try:
                units = probe.request("flat", "/osdi")["corners"]["units"]
            finally:
                probe.CORNERS = saved
        self.assertEqual(
            [
                (u["process"]["name"], u["supply_v"]["Vdd"], u["temperature_c"])
                for u in units
            ],
            [(c["process"], c["Vdd"], c["temperature_c"]) for c in moved],
        )
        self.assertEqual(units[0]["process"]["sections"], ["mos_fs"] + PASSIVES)

    def test_every_crossing_is_at_half_the_corner_supply(self):
        for case in probe.CASES:
            with self.subTest(case=case):
                for m in probe.request(case, "/osdi")["measurements"]:
                    if "crossings" in m:
                        self.assertEqual(m["crossings"]["level"], HALF)
                        self.assertEqual(
                            m["crossings"]["signal"],
                            {
                                "t_ref": "v(ref)",
                                "t_tapn": "v(tapn)",
                                "t_still": "v(xdut.still)",
                                "t_good": "v(xdut.good)",
                                "t_to": "v(xdut.to)",
                                "t_lock": "v(lock)",
                            }.get(m["name"], m["crossings"]["signal"]),
                        )

    def test_release_window_opens_at_the_first_violating_edge_and_shuts_128_cycles_later(
        self,
    ):
        m = by_name(probe.request("dn6", "/osdi")["measurements"])
        rel = m["t_lock_fall_release"]
        self.assertEqual(rel["crossings"]["edge"], "fall")
        self.assertEqual(
            (rel["crossings"]["from"], rel["crossings"]["to"]), ("353.515n", "481.515n")
        )
        self.assertEqual(rel["limits"], {"min": 1})
        self.assertEqual(
            (
                m["t_lock_fall_late"]["crossings"]["from"],
                m["t_lock_fall_late"]["crossings"]["to"],
            ),
            ("481.515n", "800n"),
        )
        self.assertNotIn("t_lock_fall_unexpected", m)

    def test_controls_gate_on_no_release_after_the_baseline(self):
        for case in ("flat", "up4", "dn4"):
            with self.subTest(case=case):
                m = by_name(probe.request(case, "/osdi")["measurements"])
                self.assertNotIn("t_lock_fall_release", m)
                self.assertNotIn("t_lock_fall_late", m)
                ctl = m["t_lock_fall_unexpected"]
                self.assertEqual(
                    (ctl["crossings"]["from"], ctl["crossings"]["to"]), ("300n", "800n")
                )
                self.assertEqual(ctl["limits"], {"max": 0})

    def test_baseline_gates(self):
        m = by_name(probe.request("flat", "/osdi")["measurements"])
        self.assertEqual(m["t_lock_rise_base"]["crossings"]["edge"], "rise")
        self.assertEqual(m["t_lock_rise_base"]["crossings"]["to"], "300n")
        self.assertEqual(m["t_lock_rise_base"]["limits"], {"min": 1})
        self.assertEqual(m["t_lock_fall_base"]["limits"], {"max": 0})

    def test_simulator_side_span_brackets(self):
        m = by_name(probe.request("up6", "/osdi")["measurements"])
        for k, lo in (
            (352, "288.515n"),
            (353, "289.515n"),
            (610, "546.515n"),
            (611, "547.515n"),
        ):
            with self.subTest(edge=k):
                hi = f"{k}.515n"
                self.assertEqual(
                    m[f"vmax_e{k}"]["spice"],
                    f".meas tran vmax_e{k} max v(vctrl) from={lo} to={hi}",
                )
                self.assertEqual(
                    m[f"vmin_e{k}"]["spice"],
                    f".meas tran vmin_e{k} min v(vctrl) from={lo} to={hi}",
                )
        m = by_name(probe.request("dn4", "/osdi")["measurements"])
        self.assertEqual(
            [n for n in m if n.startswith(("vmax_e", "vmin_e"))],
            ["vmax_e480", "vmin_e480"],
        )
        self.assertEqual(
            m["vmax_e480"]["spice"],
            ".meas tran vmax_e480 max v(vctrl) from=416.515n to=480.515n",
        )

    def test_scalar_levels_and_osdi_paths(self):
        req = probe.request("up6", "/osdi")
        m = by_name(req["measurements"])
        self.assertEqual(
            m["still_min_ramp"]["spice"],
            ".meas tran still_min_ramp min v(xdut.still) from=300n to=600n",
        )
        self.assertEqual(
            m["lock_at_end"]["spice"], ".meas tran lock_at_end find v(lock) at=799.9n"
        )
        self.assertEqual(
            m["lock_at_base_end"]["spice"],
            ".meas tran lock_at_base_end find v(lock) at=299.9n",
        )
        self.assertEqual(
            m["lag_max_ramp"]["spice"],
            ".meas tran lag_max_ramp max par('v(xdut.xmov.vsa)-v(xdut.xmov.vsb)') "
            "from=364n to=599n",
        )
        self.assertEqual(
            m["lag_min_ramp"]["spice"],
            ".meas tran lag_min_ramp min par('v(xdut.xmov.vsa)-v(xdut.xmov.vsb)') "
            "from=364n to=599n",
        )
        self.assertEqual(req["netlist"], "../decks/up6.spice")
        self.assertEqual(req["analysis"], {"kind": "tran", "args": "20p 800n"})
        self.assertEqual(
            req["options"]["osdi_preload"],
            [f"/osdi/{n}.osdi" for n in ("psp103", "psp103_nqs", "r3_cmc", "mosvar")],
        )
        self.assertTrue(req["options"]["keep_artifacts"])


class Judge(unittest.TestCase):
    @staticmethod
    def lock(*events):
        """LOCK crossings after an acquired baseline: edge index and direction."""
        return [(129, "rise")] + list(events)

    def judge(self, case, lock_events, **kw):
        pts = kw.pop("points", probe.pwl(probe.CASES[case]))
        t_ref = kw.pop("t_ref", [edge(k) for k in range(N_EDGES)])
        t_tapn = kw.pop("t_tapn", [edge(k) + probe.PERIOD for k in range(N_EDGES - 1)])
        return probe.judge(
            pts, t_ref, t_tapn, [(edge(k), e) for k, e in lock_events], probe.TSTOP
        )

    def test_predicate_is_false_from_edge_353_to_610_on_a_six_mv_ramp(self):
        for case in ("up6", "dn6"):
            with self.subTest(case=case):
                j = self.judge(case, self.lock())
                self.assertEqual(j["first_false_edge"], 353)
                self.assertEqual(j["last_false_edge"], 610)
                self.assertAlmostEqual(j["first_false_s"], edge(353))
                self.assertAlmostEqual(j["release_deadline_s"], edge(481))
                self.assertAlmostEqual(j["recovery_deadline_s"], edge(739))
                self.assertAlmostEqual(j["span_max"], 6e-3)

    def test_a_control_never_leaves_the_predicate(self):
        for case in ("flat", "up4", "dn4"):
            with self.subTest(case=case):
                j = self.judge(case, self.lock())
                self.assertIsNone(j["first_false_edge"])
                self.assertEqual(j["release"]["class"], "held")
                self.assertAlmostEqual(j["span_max"], abs(probe.CASES[case]))

    def test_on_time_release(self):
        j = self.judge("up6", self.lock((354, "fall")))
        self.assertEqual(j["release"]["class"], "on-time")
        self.assertAlmostEqual(j["release"]["lag_s"], edge(354) - edge(353))
        self.assertAlmostEqual(j["release"]["lag_cycles"], 1.0)

    def test_late_release(self):
        j = self.judge("up6", self.lock((500, "fall")))
        self.assertEqual(j["release"]["class"], "late")
        self.assertAlmostEqual(j["release"]["lag_cycles"], 147.0)

    def test_absent_release_is_read_at_the_last_false_edge(self):
        j = self.judge("up6", self.lock())
        self.assertEqual(j["release"]["class"], "absent")
        self.assertAlmostEqual(j["release"]["observed_until_s"], edge(610))
        self.assertIsNone(j["release"]["time_s"])

    def test_release_before_the_ramp_is_not_a_ramp_release(self):
        j = self.judge("up6", [(129, "rise"), (200, "fall"), (250, "rise")])
        self.assertEqual(j["acquired"], True)
        self.assertAlmostEqual(j["lock_rise_base_s"], edge(129))
        self.assertEqual(j["release"]["class"], "absent")

    def test_no_acquired_baseline_is_inconclusive_not_a_miss(self):
        j = self.judge("up6", [])
        self.assertEqual(j["release"]["class"], "inconclusive")
        self.assertEqual(j["release"]["reason"], "baseline")
        j = self.judge("up6", [(129, "rise"), (250, "fall")])
        self.assertEqual(j["acquired"], False)
        self.assertEqual(j["release"]["class"], "inconclusive")

    def test_an_unexpected_release_in_a_control_is_reported(self):
        j = self.judge("dn4", self.lock((400, "fall")))
        self.assertEqual(j["release"]["class"], "unexpected-release")
        self.assertAlmostEqual(j["release"]["time_s"], edge(400))
        j = self.judge("flat", [])
        self.assertEqual(j["release"]["class"], "inconclusive")

    def test_reassertion_while_the_violation_persists(self):
        j = self.judge("up6", self.lock((354, "fall"), (500, "rise")))
        self.assertEqual([t for t in j["reasserted_during_violation_s"]], [edge(500)])
        self.assertEqual(j["lookback_violation_s"], [edge(500)])
        self.assertEqual(j["recovery"]["class"], "absent")
        j = self.judge("up6", self.lock((354, "fall"), (400, "rise")))
        self.assertEqual([t for t in j["reasserted_during_violation_s"]], [edge(400)])
        self.assertEqual(j["lookback_violation_s"], [])

    def test_recovery_deadline(self):
        late = self.judge("dn6", self.lock((354, "fall"), (745, "rise")))
        self.assertEqual(late["recovery"]["class"], "late")
        self.assertAlmostEqual(late["recovery"]["deadline_s"], edge(739))
        held = self.judge("dn6", self.lock((354, "fall")))
        self.assertEqual(held["recovery"]["class"], "absent")
        self.assertAlmostEqual(held["recovery"]["observed_until_s"], probe.TSTOP)

    def test_tapn_phase_is_checked_on_every_cycle(self):
        t_tapn = [
            edge(k) + probe.PERIOD + (30e-12 if k == 400 else 0.0)
            for k in range(N_EDGES - 1)
        ]
        j = self.judge("flat", self.lock(), t_tapn=t_tapn)
        self.assertFalse(j["phase_ok"])
        self.assertAlmostEqual(j["phase_err_max_s"], 30e-12)
        self.assertEqual(j["release"]["class"], "inconclusive")
        self.assertEqual(j["release"]["reason"], "phase")

    def test_measured_edge_times_drive_the_window(self):
        t_ref = [edge(k) + 1e-12 for k in range(N_EDGES)]
        j = self.judge("up6", self.lock(), t_ref=t_ref)
        self.assertAlmostEqual(j["first_false_s"], edge(353) + 1e-12)
        self.assertAlmostEqual(j["ref_grid_max_dev_s"], 1e-12)


def fake_osdi(tmp):
    """A directory holding the four OSDI file names ``make`` checks for (empty)."""
    osdi = os.path.join(tmp, "osdi")
    os.makedirs(osdi)
    for name in probe.OSDI:
        open(os.path.join(osdi, name + ".osdi"), "w").close()
    return osdi


def record_deck_hashes(out, cases=tuple(probe.CASES)):
    """Have each collected envelope record its archived deck's hash, as `klt sim` does."""
    for case in cases:
        path = os.path.join(out, f"{case}.envelope.json")
        with open(path, encoding="utf-8") as fh:
            env = json.load(fh)
        with open(os.path.join(out, "decks", f"{case}.spice"), "rb") as fh:
            env["environment"]["netlist_sha256"] = hashlib.sha256(fh.read()).hexdigest()
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(env, fh)


class MakeAndEvaluate(unittest.TestCase):
    def make(self, out, osdi):
        """Run `make` for `out` from an unrelated directory, with its output silenced."""
        argv, cwd = sys.argv, os.getcwd()
        sys.argv = ["ramp_probe.py", "make", out, "--osdi-dir", osdi]
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            os.chdir(os.path.dirname(out))
            with (
                contextlib.redirect_stderr(io.StringIO()),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                return probe.main()
        finally:
            os.chdir(cwd)
            sys.argv = argv

    def test_make_writes_five_decks_and_requests_and_refuses_a_second_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "results", "stamp-rampprobe")
            osdi = fake_osdi(tmp)
            self.assertEqual(self.make(out, osdi), 0)
            self.assertEqual(
                sorted(os.listdir(os.path.join(out, "decks"))),
                sorted(f"{c}.spice" for c in probe.CASES),
            )
            self.assertEqual(
                sorted(os.listdir(os.path.join(out, "requests"))),
                sorted(f"{c}.request.json" for c in probe.CASES),
            )
            with open(NETLIST, encoding="utf-8") as fh:
                netlist = fh.read()
            for case in probe.CASES:
                with open(
                    os.path.join(out, "decks", f"{case}.spice"), encoding="utf-8"
                ) as fh:
                    deck = fh.read()
                self.assertTrue(deck.startswith(netlist))
                self.assertTrue(deck.endswith(probe.body(case)))
                with open(
                    os.path.join(out, "requests", f"{case}.request.json"),
                    encoding="utf-8",
                ) as fh:
                    req = json.load(fh)
                self.assertEqual(req["netlist"], f"../decks/{case}.spice")
            self.assertEqual(self.make(out, osdi), 3)

    def test_make_needs_the_osdi_models(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out")
            self.assertEqual(self.make(out, os.path.join(tmp, "missing")), 3)
            self.assertFalse(os.path.exists(out))

    def stage(self, out, envelopes, suffix=""):
        """Write per-member reports where `klt sim --batch-set` leaves them.

        Current clients name the member directory after the request stem
        (`up6`); klt 0.9.2 and earlier keep the `.request` suffix (`up6.request`).
        """
        for case, env in envelopes.items():
            member = os.path.join(out, "artifacts", case + suffix)
            os.makedirs(member, exist_ok=True)
            with open(os.path.join(member, "report.json"), "w", encoding="utf-8") as fh:
                json.dump(env, fh)

    def cli(self, *argv):
        saved = sys.argv
        try:
            sys.argv = ["ramp_probe.py", *argv]
            with (
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                return probe.main()
        finally:
            sys.argv = saved

    def staged_run(self, tmp, vbase="0.600", cases=("up6", "dn6")):
        """A collected run of `cases` whose envelopes record their own deck's hash."""
        out = os.path.join(tmp, f"run-{vbase}")
        osdi = os.path.join(tmp, "osdi")
        if not os.path.isdir(osdi):
            fake_osdi(tmp)
        select = ["--vbase", vbase, "--cases", *cases]
        self.assertEqual(self.cli("make", out, "--osdi-dir", osdi, *select), 0)
        for case in cases:
            env = synthetic_envelope(case, [(129, "rise")])
            with open(
                os.path.join(out, f"{case}.envelope.json"), "w", encoding="utf-8"
            ) as fh:
                json.dump(env, fh)
        record_deck_hashes(out, cases)
        return out, select

    def assert_rejected(self, out, select):
        self.assertEqual(self.cli("evaluate", out, *select), 2)
        self.assertFalse(os.path.exists(os.path.join(out, "timings.json")))

    def test_evaluate_rejects_an_envelope_of_another_bias(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, select = self.staged_run(tmp, "0.895")
            other, _ = self.staged_run(tmp, "0.600")
            for case in ("up6", "dn6"):
                name = f"{case}.envelope.json"
                shutil.copy(os.path.join(other, name), os.path.join(out, name))
            self.assert_rejected(out, select)

    def test_evaluate_rejects_a_deck_of_another_bias_or_case(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, _ = self.staged_run(tmp, "0.600")
            self.assert_rejected(out, ["--vbase", "0.895", "--cases", "up6", "dn6"])
            for sub, suffix in (("decks", "spice"), (".", "envelope.json")):
                shutil.copy(
                    os.path.join(out, sub, f"dn6.{suffix}"),
                    os.path.join(out, sub, f"up6.{suffix}"),
                )
            self.assert_rejected(out, ["--cases", "up6"])

    def test_evaluate_rejects_a_missing_or_repeated_corner(self):
        def drop(c):
            del c[2]

        def repeat(c):
            c.append(c[0])

        def replace(c):
            c[2] = c[0]

        for mutate in (drop, repeat, replace):
            with self.subTest(mutate.__name__), tempfile.TemporaryDirectory() as tmp:
                out, select = self.staged_run(tmp)
                path = os.path.join(out, "dn6.envelope.json")
                with open(path, encoding="utf-8") as fh:
                    env = json.load(fh)
                mutate(env["corners"])
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(env, fh)
                self.assert_rejected(out, select)

    def test_a_subset_replay_never_replaces_an_earlier_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, select = self.staged_run(tmp)
            self.assertEqual(self.cli("evaluate", out, *select), 0)
            path = os.path.join(out, "timings.json")
            with open(path, "rb") as fh:
                original = fh.read()
            self.assertEqual(self.cli("evaluate", out, "--cases", "up6"), 2)
            with open(path, "rb") as fh:
                self.assertEqual(fh.read(), original)
            self.assertEqual(
                self.cli("evaluate", out, "--cases", "up6", "--output", "replay.json"),
                0,
            )
            with open(path, "rb") as fh:
                self.assertEqual(fh.read(), original)
            with open(os.path.join(out, "replay.json"), encoding="utf-8") as fh:
                self.assertEqual(len(json.load(fh)["units"]), 3)

    def test_collect_moves_each_member_report_to_its_envelope(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out")
            self.stage(
                out, {c: synthetic_envelope(c, [(129, "rise")]) for c in probe.CASES}
            )
            self.assertEqual(self.cli("collect", out), 0)
            for case in probe.CASES:
                self.assertTrue(
                    os.path.isfile(os.path.join(out, f"{case}.envelope.json"))
                )
                self.assertFalse(
                    os.path.exists(os.path.join(out, "artifacts", case, "report.json"))
                )

    def test_a_second_collect_would_overwrite_and_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out")
            envelopes = {c: synthetic_envelope(c, [(129, "rise")]) for c in probe.CASES}
            self.stage(out, envelopes)
            self.assertEqual(self.cli("collect", out), 0)
            self.stage(out, envelopes)
            self.assertEqual(self.cli("collect", out), 3)
            self.assertTrue(
                os.path.isfile(os.path.join(out, "artifacts", "up6", "report.json"))
            )

    def test_collect_reads_the_member_dir_of_a_klt_092_client(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out")
            self.stage(
                out,
                {c: synthetic_envelope(c, [(129, "rise")]) for c in probe.CASES},
                ".request",
            )
            self.assertEqual(self.cli("collect", out), 0)
            for case in probe.CASES:
                self.assertTrue(
                    os.path.isfile(os.path.join(out, f"{case}.envelope.json"))
                )

    def test_collect_moves_nothing_when_an_envelope_would_be_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out")
            self.stage(
                out, {c: synthetic_envelope(c, [(129, "rise")]) for c in probe.CASES}
            )
            os.replace(
                os.path.join(out, "artifacts", "flat", "report.json"),
                os.path.join(out, "flat.envelope.json"),
            )
            self.assertEqual(self.cli("collect", out), 3)
            self.assertTrue(
                os.path.isfile(os.path.join(out, "artifacts", "up6", "report.json"))
            )
            self.assertFalse(os.path.exists(os.path.join(out, "up6.envelope.json")))

    def test_collect_names_a_member_whose_report_did_not_come_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out")
            self.stage(out, {"flat": synthetic_envelope("flat", [(129, "rise")])})
            self.assertEqual(self.cli("collect", out), 1)
            self.assertTrue(os.path.isfile(os.path.join(out, "flat.envelope.json")))
            self.assertFalse(os.path.exists(os.path.join(out, "up6.envelope.json")))

    def test_evaluate_reads_the_envelopes_and_writes_timings(self):
        plans = {
            "flat": ([(129, "rise")], {}),
            "up4": ([(129, "rise")], {}),
            "dn6": ([(129, "rise")], {}),
            "up6": (
                [(129, "rise"), (354, "fall"), (640, "rise")],
                {
                    "vmax_e353": 0.60501703125,
                    "vmin_e353": 0.6,
                    "lock_min_ramp": 0.0,
                },
            ),
        }
        envelopes = {
            case: synthetic_envelope(case, *plans.get(case, ([(129, "rise")], {})))
            for case in probe.CASES
        }
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out")
            self.make(out, fake_osdi(tmp))
            self.stage(out, envelopes)
            self.assertEqual(self.cli("collect", out), 0)
            record_deck_hashes(out)
            self.assertEqual(self.cli("evaluate", out), 0)
            with open(os.path.join(out, "timings.json"), encoding="utf-8") as fh:
                timings = json.load(fh)
            got = {(t["case"], t["corner_id"]): t for t in timings["units"]}
            self.assertEqual(len(got), 15)
            self.assertEqual(
                got[("flat", "mos_tt/1.200V/27C")]["release"]["class"], "held"
            )
            self.assertEqual(
                got[("dn6", "mos_tt/1.200V/27C")]["release"]["class"], "absent"
            )
            up6 = got[("up6", "mos_tt/1.200V/27C")]
            self.assertEqual(up6["release"]["class"], "on-time")
            self.assertEqual(up6["recovery"]["class"], "on-time")
            self.assertAlmostEqual(up6["sim_span_residual_e353"], 0.0)
            self.assertNotIn("sim_span_residual_e352", up6)
            series = dict(up6["span_series"])
            self.assertAlmostEqual(series["400"], 6e-3)
            self.assertEqual(series["299"], 0.0)
            self.assertEqual(timings["cases"]["up6"]["slope_v_per_window"], 6e-3)
            self.assertEqual(timings["cases"]["up6"]["job_id"], "klt-sim-000000000000")

    def test_a_unit_with_fewer_ref_edges_than_the_timeline_is_an_error(self):
        short = synthetic_envelope("flat", [(129, "rise")])
        ref = short["corners"][0]["measurements"][0]["crossings"]
        ref["times"], ref["edges"] = ref["times"][:700], ref["edges"][:700]
        unit = probe.evaluate_unit(probe.pwl(0.0), short["corners"][0])
        self.assertIn("cannot judge", unit["error"])
        self.assertNotIn("release", unit)

    def test_a_unit_without_ref_crossings_is_an_error_not_a_verdict(self):
        broken = synthetic_envelope("flat", [(129, "rise")])
        broken["corners"][0]["measurements"][0]["crossings"]["times"] = []
        envelopes = {
            case: broken if case == "dn4" else synthetic_envelope(case, [(129, "rise")])
            for case in probe.CASES
        }
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out")
            self.make(out, fake_osdi(tmp))
            self.stage(out, envelopes)
            self.assertEqual(self.cli("collect", out), 0)
            record_deck_hashes(out)
            self.assertEqual(self.cli("evaluate", out), 1)
            with open(os.path.join(out, "timings.json"), encoding="utf-8") as fh:
                timings = json.load(fh)
            dn4 = next(u for u in timings["units"] if u["case"] == "dn4")
            self.assertIn("cannot judge", dn4["error"])
            self.assertNotIn("release", dn4)


if __name__ == "__main__":
    unittest.main()
