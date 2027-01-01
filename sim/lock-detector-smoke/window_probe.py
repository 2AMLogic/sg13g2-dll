#!/usr/bin/env python3
"""lock-detector phase-window probe (issue #556): make its deck and requests, evaluate envelopes.

    window_probe.py make OUT_DIR --name NAME [--offsets=SPEC] [--corner SECTION=SPEC ...]
                    [--tap-edges PS ...] [--osdi-dir DIR]
    window_probe.py evaluate OUT_DIR [--output NAME]
    window_probe.py tables OUT_DIR [--output NAME]

Row 12's Locked predicate allows an absolute tap-N error of 2 % of T (20 ps at
1 GHz) on each of 64 consecutive cycles. The detector's phase window is two
samplers clocked by REF delayed through two inverters: ``s1`` (TAPN already
high: not too late) and ``s2_n`` (TAPN delayed by four inverters still low: not
too early). This probe measures where that window sits with the spec's 100 ps
input edge.

``make`` writes ``decks/window.spice`` (the committed
``design/netlist/lock_detector.spice`` plus the body below) once, and one
``requests/NAME.request.json`` per call. Every unit of a request is one
reduced-set corner (``sim/corners.json``) with its own ``params``: ``e_ps``, the
intended signed error, and ``tap_edge_ps``, the TAPN rise/fall time. ``SPEC`` is
a comma list of integers or ``lo:hi:step`` ranges in picoseconds (``-20,0,20`` or
``-100:250:10``); ``--corner mos_ss=SPEC`` replaces the list for one model
section, which is how a refinement pass names each corner's own bracket, and an
empty SPEC leaves that corner out of the request. A second ``make`` into the
same OUT_DIR adds a request and refuses to change the deck.

Stimulus: 1 GHz, 50 % duty, rail-level clocks. REF has 100 ps linear edges and
crosses VDD/2 rising at 0.55 ns + k ns. TAPN crosses VDD/2 rising ``e_ps`` after
the following REF crossing, so ``e = t(TAPN) - t(REF) - 1 ns`` is the row-12
error. VCTRL is an ideal 0.895 V source and LOCK drives 20 fF.

``evaluate`` reads every ``NAME.envelope.json`` beside its request and writes
``window.json`` (or ``--output NAME``). It rejects the run (exit 2), writing
nothing, unless each envelope simulated the archived deck, returned every
requested unit exactly once without an engine error, carries every
measurement, and shows the set offset on all 128 paired crossings of the graded
cycles to within 0.01 ps. Definitions, all per unit:

- settling interval: REF edges 0-63 (0 to 64.55 ns). No 64-cycle window exists
  before edge 64, and ``active`` rises inside it.
- graded cycles: REF edge 64 (the first edge at which the predicate can hold)
  to edge 192 (64 + 128, the assertion deadline), 64.55 to 192.55 ns.
- thresholds: a node is ``high`` if its minimum over the graded cycles is at
  least 0.8 VDD, ``low`` if its maximum is at most 0.2 VDD, otherwise
  ``unsettled``. Crossings are at VDD/2.
- ``accept``: LOCK rises by the deadline and is high at the deadline and at the
  end of the run, with no fall after its rise. ``reject``: LOCK has no VDD/2
  crossing in the whole run and stays ``low``. Anything else is ``ambiguous``.
  A unit whose ``active`` or ``STILL`` is not ``high`` is ``invalid``: the phase
  window was not what decided it.

``evaluate`` prints the window table and the per-offset tables as Markdown;
``tables`` prints them again from the written result. Node columns are the
minimum and maximum over the graded cycles, and crossing counts are VDD/2
crossings inside them.

Simulated, never measured. A reduced-set diagnostic, not a graded spec result.
"""

import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ramp_probe as rp  # noqa: E402
from step_probe import finite_number  # noqa: E402

ISSUE = 556
REF_EDGE_PS = 100
REF_CROSS_S = 0.55e-9
VCTRL = 0.895
LOAD_F = 20e-15
TSTOP = 200e-9
FIRST_TRUE = 64
DEADLINE = FIRST_TRUE + rp.LAG
T_FIRST = REF_CROSS_S + FIRST_TRUE * rp.PERIOD
T_DEADLINE = REF_CROSS_S + DEADLINE * rp.PERIOD
HIGH_FRAC = 0.8
LOW_FRAC = 0.2
TOL_PS = 20.0
E_TOL_PS = 0.01
DEFAULT_TAP_EDGES = (30, 100)
FLAGS = ("s1", "s2_n")
NODES = {
    "s1": "v(xdut.s1)",
    "s2_n": "v(xdut.s2_n)",
    "active": "v(xdut.active)",
    "still": "v(xdut.still)",
    "good": "v(xdut.good)",
    "lock": "v(lock)",
}
SERIES = (
    ("t_ref", "v(ref)", "rise", "64n", "193n", 200),
    ("t_tapn", "v(tapn)", "rise", "64n", "194n", 200),
    ("t_refd", "v(xdut.refd)", "rise", "100n", "104n", 10),
    ("t_tapd", "v(xdut.tapd)", "rise", "100n", "105n", 10),
    ("t_s1", NODES["s1"], "either", None, None, 2000),
    ("t_s2_n", NODES["s2_n"], "either", None, None, 2000),
    ("t_active", NODES["active"], "either", None, None, 2000),
    ("t_still", NODES["still"], "either", None, None, 2000),
    ("t_good", NODES["good"], "either", None, None, 2000),
    ("t_to", "v(xdut.to)", "rise", None, None, 200),
    ("t_lock", NODES["lock"], "either", None, None, 200),
)
DECK = "window.spice"


def body():
    return "\n".join(
        [
            "",
            "",
            f"* lock-detector phase-window probe body (issue #{ISSUE}). Not a design.",
            "* Deck = design/netlist/lock_detector.spice (the committed export) + this body.",
            "* 1 GHz, 50 % duty, clocks scaled to the live rail. REF: 100 ps linear edges, VDD/2",
            "* rising crossing at 0.55 ns + k ns. TAPN: tap_edge_ps linear edges, VDD/2 rising",
            "* crossing e_ps after the NEXT REF crossing, so e = t(TAPN) - t(REF) - 1 ns = e_ps.",
            f"* VCTRL is an ideal {VCTRL:.3f} V source. LOCK drives 20 fF. Simulated, never measured.",
            ".param e_ps=0",
            ".param tap_edge_ps=30",
            "Vdd vdd 0 1.2",
            f"Vck ck 0 PULSE(0 1 0.5n {REF_EDGE_PS}p {REF_EDGE_PS}p {500 - REF_EDGE_PS}p 1n)",
            (
                "Vt0 t0 0 PULSE(0 1 {1.55n+(e_ps-0.5*tap_edge_ps)*1p} {tap_edge_ps*1p} "
                "{tap_edge_ps*1p} {(500-tap_edge_ps)*1p} 1n)"
            ),
            "Bref ref 0 V = v(vdd)*v(ck)",
            "Btapn tapn 0 V = v(vdd)*v(t0)",
            f"Vctrl vctrl 0 {VCTRL:.3f}",
            "XDUT ref tapn vctrl lock vdd 0 lock_detector",
            f"Cl lock 0 {LOAD_F * 1e15:g}f",
            "",
        ]
    )


def parse_offsets(spec):
    """``-20,0,20`` or ``-100:250:10`` (inclusive), in integer picoseconds, sorted and unique."""
    out = set()
    for part in filter(None, (p.strip() for p in spec.split(","))):
        if ":" in part:
            lo, hi, step = (int(x) for x in part.split(":"))
            if step <= 0 or hi < lo:
                raise ValueError(f"bad offset range {part!r}")
            out.update(range(lo, hi + 1, step))
        else:
            out.add(int(part))
    return sorted(out)


def units(offsets_by_section, tap_edges):
    """Reduced-set corners x TAPN edge x that corner's offsets, as ``corners.units`` records."""
    out = []
    for corner in rp.corners():
        section = corner["process"]["name"]
        for edge in tap_edges:
            for e in offsets_by_section[section]:
                out.append(dict(corner, params={"e_ps": e, "tap_edge_ps": edge}))
    return out


def measurements():
    meas = []
    for name, signal, direction, lo, hi, cap in SERIES:
        window = {"max": cap}
        if lo is not None:
            window.update({"from": lo, "to": hi})
        meas.append(rp._crossing(name, signal, direction, **window))
    graded = f"from={rp.ns(T_FIRST)} to={rp.ns(T_DEADLINE)}"
    cards = []
    for node, signal in NODES.items():
        cards.append((f"{node}_min", f"min {signal} {graded}"))
        cards.append((f"{node}_max", f"max {signal} {graded}"))
    cards += [
        ("lock_max_settle", f"max v(lock) from=0 to={rp.ns(T_FIRST)}"),
        ("lock_at_deadline", f"find v(lock) at={rp.ns(T_DEADLINE)}"),
        ("lock_at_end", f"find v(lock) at={rp.ns(TSTOP - 0.1e-9)}"),
        ("vctrl_min", f"min v(vctrl) from=0 to={rp.ns(TSTOP)}"),
        ("vctrl_max", f"max v(vctrl) from=0 to={rp.ns(TSTOP)}"),
    ]
    for name, card in cards:
        meas.append({"name": name, "unit": "V", "spice": f".meas tran {name} {card}"})
    return meas


def request(name, unit_list, osdi_dir):
    return {
        "_comment": [
            f"lock-detector phase-window probe, request {name} (issue #{ISSUE}): a diagnostic, NOT a",
            "graded spec result (sim/corners.json: the reduced set is never a recorded result).",
            "Deck = design/netlist/lock_detector.spice + the body of decks/window.spice. Each unit is",
            "one reduced-set corner with params e_ps (signed TAPN error, ps) and tap_edge_ps (TAPN",
            "rise/fall, ps). REF: 1 GHz, 50 % duty, 100 ps edges. VCTRL 0.895 V. LOCK drives 20 fF.",
            "No limits: window_probe.py evaluate classifies the units. Simulated, never measured.",
            "Submitted --backend batch --wait-for-capacity 600.",
        ],
        "engine": "ngspice",
        "netlist": f"../decks/{DECK}",
        "netlist_source": "schematic",
        "models": {"pdk": "ihp-sg13g2", "lib": "libs.tech/ngspice/models/cornerMOSlv.lib"},
        "analysis": {"kind": "tran", "args": f"20p {rp.ns(TSTOP)}"},
        "measurements": measurements(),
        "options": {
            "osdi_preload": [os.path.join(osdi_dir, m + ".osdi") for m in rp.OSDI],
            "stage_model_inputs": True,
            "keep_artifacts": True,
            "timeout_s": 1500,
        },
        # A job's units run concurrently, so the whole-job bound is stated, not units x timeout_s.
        "batch": {"job_timeout_s": 3000},
        "corners": {"units": unit_list},
    }


def make(out_dir, name, offsets_by_section, tap_edges, osdi_dir):
    missing = next(
        (m for m in rp.OSDI if not os.path.isfile(os.path.join(osdi_dir, m + ".osdi"))), None
    )
    if missing:
        print(f"window_probe.py: FAIL -- OSDI model {missing} is missing in {osdi_dir}", file=sys.stderr)
        return 3
    req_path = os.path.join(out_dir, "requests", f"{name}.request.json")
    if os.path.exists(req_path):
        print(f"window_probe.py: FAIL -- {req_path} exists; results are append-only.", file=sys.stderr)
        return 3
    with open(rp.NETLIST, encoding="utf-8") as fh:
        deck = fh.read() + body()
    deck_path = os.path.join(out_dir, "decks", DECK)
    if os.path.exists(deck_path):
        with open(deck_path, encoding="utf-8") as fh:
            if fh.read() != deck:
                print(f"window_probe.py: FAIL -- {deck_path} differs from this deck.", file=sys.stderr)
                return 3
    else:
        os.makedirs(os.path.dirname(deck_path), exist_ok=True)
        with open(deck_path, "x", encoding="utf-8") as fh:
            fh.write(deck)
    os.makedirs(os.path.dirname(req_path), exist_ok=True)
    unit_list = units(offsets_by_section, tap_edges)
    with open(req_path, "x", encoding="utf-8") as fh:
        json.dump(request(name, unit_list, osdi_dir), fh, indent=2)
        fh.write("\n")
    digest = hashlib.sha256(deck.encode("utf-8")).hexdigest()
    print(f"window_probe.py: {req_path}: {len(unit_list)} units; deck sha256 {digest}")
    return 0


def classify(lo, hi, vdd):
    if lo >= HIGH_FRAC * vdd:
        return "high"
    if hi <= LOW_FRAC * vdd:
        return "low"
    return "unsettled"


def _series(meas, name):
    c = meas[name]["crossings"]
    return list(zip(c["times"], c["edges"]))


def evaluate_unit(corner):
    """Classify one returned unit from its measurements alone."""
    meas = {m["name"]: m for m in corner["measurements"]}
    vdd = corner["supply_v"]["Vdd"]
    params = corner["params"]
    t_ref = [t for t, _ in _series(meas, "t_ref")]
    t_tapn = [t for t, _ in _series(meas, "t_tapn")]
    errs = []
    for t in t_ref:
        if t > T_DEADLINE - 0.5 * rp.PERIOD:
            continue
        target = t + rp.PERIOD
        near = min(t_tapn, key=lambda x: abs(x - target), default=None)
        if near is not None and abs(near - target) < 0.5 * rp.PERIOD:
            errs.append((near - target) * 1e12)
    nodes = {}
    for node in NODES:
        lo, hi = meas[f"{node}_min"]["value"], meas[f"{node}_max"]["value"]
        events = _series(meas, f"t_{node}")
        nodes[node] = {
            "min_v": lo,
            "max_v": hi,
            "state": classify(lo, hi, vdd),
            "crossings_graded": sum(1 for t, _ in events if T_FIRST <= t <= T_DEADLINE),
            "crossings_run": len(events),
        }
    lock = _series(meas, "t_lock")
    rise = next((t for t, e in lock if e == "rise"), None)
    falls = [t for t, e in lock if e == "fall" and rise is not None and t > rise]
    half = 0.5 * vdd
    high_deadline = meas["lock_at_deadline"]["value"] > half
    high_end = meas["lock_at_end"]["value"] > half
    quiet = max(meas["lock_max_settle"]["value"], nodes["lock"]["max_v"]) <= LOW_FRAC * vdd
    if nodes["active"]["state"] != "high" or nodes["still"]["state"] != "high":
        verdict = "invalid"
    elif rise is not None and rise <= T_DEADLINE and not falls and high_deadline and high_end:
        verdict = "accept"
    elif not lock and quiet and not high_end:
        verdict = "reject"
    else:
        verdict = "ambiguous"
    refd = [t for t, _ in _series(meas, "t_refd")]
    tapd = [t for t, _ in _series(meas, "t_tapd")]

    def path_delay(outs, ins):
        """Delay to the first output crossing from the latest input crossing before it."""
        if not outs:
            return None
        before = [t for t in ins if t < outs[0]]
        return (outs[0] - before[-1]) * 1e12 if before else None

    return {
        "corner_id": corner["corner_id"],
        "process": corner["process"],
        "vdd": vdd,
        "temperature_c": corner["temperature_c"],
        "tap_edge_ps": params["tap_edge_ps"],
        "e_set_ps": params["e_ps"],
        "e_pairs": len(errs),
        "e_mean_ps": sum(errs) / len(errs) if errs else None,
        "e_min_ps": min(errs) if errs else None,
        "e_max_ps": max(errs) if errs else None,
        "nodes": nodes,
        "to_rises": len(_series(meas, "t_to")),
        "lock_rise_s": rise,
        "lock_falls_s": falls,
        "lock_max_settle_v": meas["lock_max_settle"]["value"],
        "lock_at_deadline_v": meas["lock_at_deadline"]["value"],
        "lock_at_end_v": meas["lock_at_end"]["value"],
        "deadline_s": T_DEADLINE,
        "vctrl_min_v": meas["vctrl_min"]["value"],
        "vctrl_max_v": meas["vctrl_max"]["value"],
        "ref_to_refd_ps": path_delay(refd, t_ref),
        "tapn_to_tapd_ps": path_delay(tapd, t_tapn),
        "verdict": verdict,
    }


def limiting(unit):
    """The phase flags that are not high in a unit, with their states."""
    return {f: unit["nodes"][f]["state"] for f in FLAGS if unit["nodes"][f]["state"] != "high"}


def summarize(group):
    """Window of one corner and TAPN edge from its units, sorted by offset."""
    group = sorted(group, key=lambda u: u["e_set_ps"])
    offs = [u["e_set_ps"] for u in group]
    accepted = [u["e_set_ps"] for u in group if u["verdict"] == "accept"]
    runs, prev = [], None
    for u in group:
        if u["verdict"] == "accept":
            if runs and runs[-1][1] is prev:
                runs[-1][1] = u
            else:
                runs.append([u, u])
        prev = u
    out = {
        "process": group[0]["process"],
        "vdd": group[0]["vdd"],
        "temperature_c": group[0]["temperature_c"],
        "tap_edge_ps": group[0]["tap_edge_ps"],
        "tested_min_ps": offs[0],
        "tested_max_ps": offs[-1],
        "units": len(group),
        "accepted_runs_ps": [[a["e_set_ps"], b["e_set_ps"]] for a, b in runs],
        "contiguous": len(runs) == 1,
        "not_settled_ps": [
            u["e_set_ps"] for u in group if any(s == "unsettled" for s in limiting(u).values())
        ],
        "ambiguous_ps": [u["e_set_ps"] for u in group if u["verdict"] == "ambiguous"],
        "invalid_ps": [u["e_set_ps"] for u in group if u["verdict"] == "invalid"],
        "zero_accepted": next((u["verdict"] == "accept" for u in group if u["e_set_ps"] == 0), None),
    }
    for key in ("ref_to_refd_ps", "tapn_to_tapd_ps"):
        seen = [u[key] for u in group if u[key] is not None]
        out[key + "_range"] = [min(seen), max(seen)] if seen else None
    if not accepted:
        inside = [e for e in offs if abs(e) <= TOL_PS]
        out.update(
            early=None,
            late=None,
            rejected_in_tol_ps=inside,
            rejected_in_tol_runs_ps=runs_of(inside, offs),
            accepted_in_tol_ps=[],
            accepted_outside_tol_ps=[],
            accepted_outside_tol_runs_ps=[],
        )
        return out
    by = {u["e_set_ps"]: u for u in group}

    def side(inner, outer_candidates):
        outer = outer_candidates[0] if outer_candidates else None
        info = {"accept_ps": inner, "other_ps": outer}
        if outer is not None:
            u = by[outer]
            info.update(
                resolution_ps=abs(inner - outer),
                other_verdict=u["verdict"],
                other_flags={f: u["nodes"][f]["state"] for f in FLAGS},
                limiting_flag=sorted(limiting(u)),
            )
        return info

    lo, hi = accepted[0], accepted[-1]
    out["accepted_width_ps"] = hi - lo
    out["accepted_centre_ps"] = 0.5 * (hi + lo)
    out["early"] = side(lo, [o for o in reversed(offs) if o < lo])
    out["late"] = side(hi, [o for o in offs if o > hi])
    inside = [u for u in group if abs(u["e_set_ps"]) <= TOL_PS]
    out["rejected_in_tol_ps"] = [u["e_set_ps"] for u in inside if u["verdict"] != "accept"]
    out["rejected_in_tol_runs_ps"] = runs_of(out["rejected_in_tol_ps"], offs)
    out["accepted_in_tol_ps"] = [u["e_set_ps"] for u in inside if u["verdict"] == "accept"]
    out["accepted_outside_tol_ps"] = [e for e in accepted if abs(e) > TOL_PS]
    out["accepted_outside_tol_runs_ps"] = runs_of(out["accepted_outside_tol_ps"], offs)
    return out


def check_envelope(name, env, req, deck):
    """Raise ValueError unless ENV is a complete run of REQ on DECK."""
    if (env.get("environment") or {}).get("netlist_sha256") != hashlib.sha256(deck).hexdigest():
        raise ValueError(f"{name}: envelope did not simulate the archived deck")
    if env.get("status") not in ("pass", "fail") or env.get("errored") != 0 or env.get("inconclusive") != 0:
        raise ValueError(f"{name}: engine execution was not successful")
    want = sorted(
        (u["process"]["name"], u["supply_v"]["Vdd"], u["temperature_c"], u["params"]["tap_edge_ps"], u["params"]["e_ps"])
        for u in req["corners"]["units"]
    )
    got = sorted(
        (c["process"], c["supply_v"]["Vdd"], c["temperature_c"], c["params"]["tap_edge_ps"], c["params"]["e_ps"])
        for c in env["corners"]
    )
    if want != got:
        raise ValueError(f"{name}: returned units are not the requested units, each once")
    cards = {m["name"]: m for m in req["measurements"]}
    for corner in env["corners"]:
        label = f"{name} {corner.get('corner_id')}"
        if corner.get("status") != "pass":
            raise ValueError(f"{label}: unit status is {corner.get('status')!r}")
        readings = corner.get("measurements") or []
        if sorted(m.get("name", "") for m in readings) != sorted(cards):
            raise ValueError(f"{label}: missing, repeated or unexpected measurements")
        for m in readings:
            if m.get("status") != "pass" or not finite_number(m.get("value")):
                raise ValueError(f"{label}: {m['name']} did not produce a usable reading")
            if "crossings" in cards[m["name"]]:
                c = m.get("crossings")
                if not isinstance(c, dict) or c.get("truncated") is not False:
                    raise ValueError(f"{label}: {m['name']}: missing or truncated crossing data")
                times, edges = c.get("times"), c.get("edges")
                if (
                    not isinstance(times, list)
                    or not isinstance(edges, list)
                    or not len(times) == len(edges) == m["value"]
                    or not all(finite_number(t) for t in times)
                    or times != sorted(times)
                ):
                    raise ValueError(f"{label}: {m['name']}: invalid crossing series")


def load(out_dir):
    """Every request of OUT_DIR with its envelope, checked; returns the evaluated units."""
    with open(os.path.join(out_dir, "decks", DECK), "rb") as fh:
        deck = fh.read()
    if not deck.decode().endswith(body()):
        raise ValueError("archived deck does not carry this probe's stimulus")
    names = sorted(
        f[: -len(".request.json")]
        for f in os.listdir(os.path.join(out_dir, "requests"))
        if f.endswith(".request.json")
    )
    if not names:
        raise ValueError("no requests")
    out, seen, jobs_by_request = [], {}, {}
    for name in names:
        with open(os.path.join(out_dir, "requests", f"{name}.request.json"), encoding="utf-8") as fh:
            req = json.load(fh)
        with open(os.path.join(out_dir, f"{name}.envelope.json"), encoding="utf-8") as fh:
            env = json.load(fh)
        check_envelope(name, env, req, deck)
        remote = (env.get("environment") or {}).get("remote") or {}
        jobs = remote.get("job_ids") or ([remote["job_id"]] if remote.get("job_id") else [])
        for corner in env["corners"]:
            unit = dict(evaluate_unit(corner), request=name)
            if (
                unit["e_pairs"] < rp.LAG
                or abs(unit["e_mean_ps"] - unit["e_set_ps"]) > E_TOL_PS
                or unit["e_max_ps"] - unit["e_min_ps"] > E_TOL_PS
            ):
                raise ValueError(f"{name} {unit['corner_id']}: simulated error is not the set offset")
            key = (unit["process"], unit["tap_edge_ps"], unit["e_set_ps"])
            if key in seen:
                raise ValueError(f"{name}: {key} is also in request {seen[key]}")
            seen[key] = name
            out.append(unit)
        jobs_by_request[name] = jobs
    return out, deck, jobs_by_request


def evaluate(out_dir, output="window.json"):
    unit_list, deck, jobs = load(out_dir)
    groups = {}
    for u in unit_list:
        groups.setdefault((u["process"], u["tap_edge_ps"]), []).append(u)
    windows = [summarize(g) for _, g in sorted(groups.items())]
    result = {
        "issue": ISSUE,
        "deck_sha256": hashlib.sha256(deck).hexdigest(),
        "batch_jobs": jobs,
        "definitions": {
            "settling_interval_s": [0.0, T_FIRST],
            "graded_cycles_s": [T_FIRST, T_DEADLINE],
            "graded_ref_edges": [FIRST_TRUE, DEADLINE],
            "high_min_fraction_of_vdd": HIGH_FRAC,
            "low_max_fraction_of_vdd": LOW_FRAC,
            "crossing_fraction_of_vdd": 0.5,
            "tolerance_ps": TOL_PS,
            "vctrl_v": VCTRL,
            "lock_load_f": LOAD_F,
            "ref_edge_ps": REF_EDGE_PS,
        },
        "windows": windows,
        "units": sorted(unit_list, key=lambda u: (u["process"], u["tap_edge_ps"], u["e_set_ps"])),
    }
    with open(os.path.join(out_dir, output), "x", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print(tables(result), end="")
    return 0


def runs_of(selected, tested):
    """[first, last] of each run of SELECTED offsets that are neighbours in the TESTED list."""
    chosen, out = set(selected), []
    for i, e in enumerate(tested):
        if e not in chosen:
            continue
        if out and i > 0 and tested[i - 1] == out[-1][1]:
            out[-1][1] = e
        else:
            out.append([e, e])
    return out


def _spans(runs):
    if not runs:
        return "none"
    return "; ".join(f"{a:+d}" if a == b else f"{a:+d} to {b:+d}" for a, b in runs)


def _mv(node):
    return f"{node['min_v'] * 1e3:.0f} / {node['max_v'] * 1e3:.0f} {node['state']}"


def _side(info):
    if info is None:
        return "no window"
    if info["other_ps"] is None:
        return f"open: {info['accept_ps']:+d} accepted at the tested bound"
    lo, hi = sorted((info["other_ps"], info["accept_ps"]))
    flags = ", ".join(f"{f} {s}" for f, s in info["other_flags"].items())
    return (
        f"({lo:+d}, {hi:+d}); at {info['other_ps']:+d}: {info['other_verdict']}, {flags}; "
        f"accepted at {info['accept_ps']:+d}"
    )


def tables(result):
    """The window table and one per-offset table per corner and TAPN edge, as Markdown."""
    out = [
        (
            "| corner | TAPN edge (ps) | tested e (ps) | accepted e (ps) | early bracket (ps) | "
            "late bracket (ps) | e = 0 | not accepted inside ±20 (ps) | accepted outside ±20 (ps) |"
        ),
        "|---|---:|---|---|---|---|---|---|---|",
    ]
    for w in result["windows"]:
        runs = "; ".join(f"{a:+d} to {b:+d}" for a, b in w["accepted_runs_ps"]) or "none"
        out.append(
            f"| {w['process']} / {w['vdd']:.2f} V / {w['temperature_c']} °C | {w['tap_edge_ps']} | "
            f"{w['tested_min_ps']:+d} to {w['tested_max_ps']:+d} | {runs} | {_side(w['early'])} | "
            f"{_side(w['late'])} | {'accepted' if w['zero_accepted'] else 'not accepted'} | "
            f"{_spans(w['rejected_in_tol_runs_ps'])} | "
            f"{_spans(w['accepted_outside_tol_runs_ps'])} |"
        )
    groups = {}
    for u in result["units"]:
        groups.setdefault((u["process"], u["tap_edge_ps"]), []).append(u)
    for (process, edge), units_ in groups.items():
        out += [
            "",
            f"### {process}, TAPN edge {edge} ps",
            "",
            (
                "| e set (ps) | e simulated (ps) | s1 min / max (mV) | s2_n min / max (mV) | "
                "s2_n crossings | good min / max (mV) | good crossings | LOCK max (mV) | "
                "LOCK rise (ns) | verdict |"
            ),
            "|---:|---:|---|---|---:|---|---:|---:|---:|---|",
        ]
        for u in units_:
            n = u["nodes"]
            rise = "none" if u["lock_rise_s"] is None else f"{u['lock_rise_s'] * 1e9:.3f}"
            out.append(
                f"| {u['e_set_ps']:+d} | {round(u['e_mean_ps'], 3) + 0.0:+.3f} | {_mv(n['s1'])} | {_mv(n['s2_n'])} | "
                f"{n['s2_n']['crossings_graded']} | {_mv(n['good'])} | {n['good']['crossings_graded']} | "
                f"{n['lock']['max_v'] * 1e3:.0f} | {rise} | {u['verdict']} |"
            )
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("make", "evaluate", "tables"))
    ap.add_argument("out_dir")
    ap.add_argument("--name", help="make: request name")
    ap.add_argument("--offsets", help="make: offsets in ps for every corner")
    ap.add_argument(
        "--corner", action="append", default=[], metavar="SECTION=SPEC",
        help="make: offsets for one model section (mos_tt=..., mos_ss=..., mos_ff=...)",
    )
    ap.add_argument("--tap-edges", nargs="+", type=int, default=list(DEFAULT_TAP_EDGES))
    ap.add_argument("--osdi-dir", default=os.environ.get("SG13G2_OSDI_DIR"))
    ap.add_argument("--output", default="window.json", help="evaluate: result file name")
    args = ap.parse_args(argv)
    if args.cmd == "tables":
        with open(os.path.join(args.out_dir, args.output), encoding="utf-8") as fh:
            print(tables(json.load(fh)), end="")
        return 0
    if args.cmd == "evaluate":
        try:
            return evaluate(args.out_dir, args.output)
        except (KeyError, TypeError, ValueError, OSError) as err:
            print(f"window_probe: evidence rejected: {err}", file=sys.stderr)
            return 2
    if not args.osdi_dir or not args.name:
        ap.error("make needs --name and an OSDI directory (--osdi-dir or SG13G2_OSDI_DIR)")
    sections = [c["process"]["name"] for c in rp.corners()]
    per = dict(c.split("=", 1) if "=" in c else (c, "") for c in args.corner)
    if set(per) - set(sections):
        ap.error(f"--corner names a section outside {sections}")
    if args.offsets is None and set(per) != set(sections):
        ap.error("give --offsets, or --corner for every section")
    try:
        by_section = {
            s: parse_offsets(per[s]) if s in per else parse_offsets(args.offsets) for s in sections
        }
    except ValueError as err:
        ap.error(str(err))
    if not any(by_section.values()):
        ap.error("no offsets")
    return make(args.out_dir, args.name, by_section, args.tap_edges, args.osdi_dir)


if __name__ == "__main__":
    sys.exit(main())
