#!/usr/bin/env python3
"""lock-detector slow-ramp probe (issue #320): make its decks and requests, evaluate its envelopes.

    ramp_probe.py make OUT_DIR [--osdi-dir DIR] [--vbase V] [--cases CASE ...]
    ramp_probe.py collect OUT_DIR
    ramp_probe.py evaluate OUT_DIR [--vbase V] [--cases CASE ...] [--output NAME]
    ramp_probe.py grade OUT_DIR [--vbase V] [--cases CASE ...] [--output NAME]

``--vbase`` moves the quiet VCTRL baseline (default 0.600 V) and ``--cases`` selects a subset; pass
the same values to every step of one run.

Row 12's lock predicate needs less than 5 mV peak to peak on VCTRL over 64
consecutive input cycles. The ``vmov_cmp`` sensor compares VCTRL with a
low-passed copy, so it sees at most slope x tau of a slow ramp (about 10 ns at
issue #320; lengthened by issue #539, decision 0031). This tool
builds the diagnostic that measures what the sensor does with one, and grades
the result against the predicate itself.

``make`` writes five decks and five ``klt sim`` requests into a new OUT_DIR
(``decks/<case>.spice``, ``requests/<case>.request.json``): the committed
``design/netlist/lock_detector.spice`` followed by a body that keeps TAPN one
period behind REF at 1 GHz, holds VCTRL quiet at 0.600 V for 300 ns, then
ramps it linearly for 300 ns at 0, +-4 or +-6 mV per 64 cycles (``flat``,
``up4``, ``dn4``, ``up6``, ``dn6``) and holds the end value flat to 800 ns.
Each request is the ``sim/corners.json`` reduced set (tt / ss / ff) as
``corners.units`` with the bench's typical passive sections. It refuses an
existing OUT_DIR (results are append-only) and a DIR without the four OSDI
models (exit 3). The decks are then submitted to the batch fleet by hand, one
``klt sim --batch-set`` with ``-o OUT_DIR/artifacts``; the request records what
was run.

``collect`` moves each member's ``artifacts/<case>/report.json`` (or
``artifacts/<case>.request/report.json`` under a klt 0.9.x client) to
``<case>.envelope.json`` (exit 3 rather than overwrite one, 1 if a member's
report did not come back).

``evaluate`` reads OUT_DIR's decks and ``<case>.envelope.json`` and writes
``timings.json`` (or ``--output NAME``). It first rejects the whole run (exit 2), writing nothing,
if the result file already exists, or unless each selected deck carries that case's stimulus at
``--vbase``, its envelope's simulated deck hash is that deck's, and the envelope has each
reduced-set process / supply / temperature exactly once. The result: at every REF rising crossing with 64 periods of history it
takes max minus min of the deck's VCTRL over those periods, finds the first
and last edge where that span is at least 5 mV, counts 128 cycles from the
first, and classifies the 50 %-of-supply crossings of ``lock`` as an on-time,
late or absent release, a reassertion while the violation persists, and a
recovery after it. A baseline that never acquired, or a TAPN phase outside
2 % of a period on any cycle, is inconclusive rather than a miss. The requests
also read the OTA pair's input differential inside ``vmov_cmp``,
``v(xdut.xmov.vsa) - v(xdut.xmov.vsb)``, over 364-599 ns, where every 64-cycle
window lies inside the ramp: the signal the low-pass leaves for the comparator.

``grade`` (issue #542) reads the same decks and envelopes under the same checks and writes
``verdicts.json`` (or ``--output NAME``, never replacing a file): one pass or fail per unit
against row 12's three clauses. LOCK must start low, first rise no earlier than the first true
window and no later than 128 cycles after it, and be high when the ramp starts. On a ramp that
violates the predicate it must fall on time, stay low until the last false window, and rise
again within 128 cycles of the first recovered true window and stay high; on a control it must
never fall. The lookback clause is checked over every interval in which LOCK is high: a true
window is taken to hold until the next REF edge, so each true edge k covers
[t_ref[k], t_ref[k+1] + 128 cycles), and any LOCK-high time outside the union of those is a
violation. ``grade`` exits 0 when every unit passes, 1 when one fails, 2 on rejected evidence.

The envelope carries the crossing times and the window levels; this tool only
reads them. Simulated, never measured. A probe, not a graded spec result.
"""

import argparse
import hashlib
import itertools
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
NETLIST = os.path.join(HERE, "..", "..", "design", "netlist", "lock_detector.spice")
CORNERS = os.path.join(SIM, "corners.json")
sys.path.insert(0, os.path.join(SIM, "harness"))

import gridspec  # noqa: E402

PERIOD = 1e-9
EDGE0 = 0.515e-9
EDGE_COUNT = 800
WINDOW = 64
LAG = 128
SPAN_LIMIT = 5e-3
PHASE_TOL = 0.02
BASE = 300e-9
RAMP_END = 600e-9
TSTOP = 800e-9
SERIES_FROM = 296
MID_RAMP_EDGE = 480
DEFAULT_VBASE = 0.600
VBASE = DEFAULT_VBASE
CASES = {"flat": 0.0, "up4": 4e-3, "dn4": -4e-3, "up6": 6e-3, "dn6": -6e-3}
OSDI = ("psp103", "psp103_nqs", "r3_cmc", "mosvar")
HALF = {"frac_of": "Vdd", "fraction": 0.5}
SERIES = (
    ("t_ref", "v(ref)", "rise"),
    ("t_tapn", "v(tapn)", "rise"),
    ("t_still", "v(xdut.still)", "either"),
    ("t_good", "v(xdut.good)", "either"),
    ("t_to", "v(xdut.to)", "rise"),
    ("t_lock", "v(lock)", "either"),
)
SCALARS = (
    ("lock_at_base_end", "find v(lock) at=299.9n"),
    ("still_at_base_end", "find v(xdut.still) at=299.9n"),
    ("still_min_ramp", "min v(xdut.still) from=300n to=600n"),
    ("good_min_ramp", "min v(xdut.good) from=300n to=600n"),
    ("lock_min_ramp", "min v(lock) from=300n to=600n"),
    ("lock_max_ramp", "max v(lock) from=300n to=600n"),
    ("still_min_hold", "min v(xdut.still) from=600n to=800n"),
    ("lock_min_hold", "min v(lock) from=600n to=800n"),
    ("lock_max_hold", "max v(lock) from=600n to=800n"),
    ("lock_at_end", "find v(lock) at=799.9n"),
    ("still_at_end", "find v(xdut.still) at=799.9n"),
    ("vctrl_min_run", "min v(vctrl) from=0 to=800n"),
    ("vctrl_max_run", "max v(vctrl) from=0 to=800n"),
    (
        "lag_max_ramp",
        "max par('v(xdut.xmov.vsa)-v(xdut.xmov.vsb)') from=364n to=599n",
    ),
    ("lag_min_ramp", "min par('v(xdut.xmov.vsa)-v(xdut.xmov.vsb)') from=364n to=599n"),
)
BRACKET = re.compile(r"vmax_e(\d+)$")

_SUFFIX = {
    "a": 1e-18,
    "f": 1e-15,
    "p": 1e-12,
    "n": 1e-9,
    "u": 1e-6,
    "m": 1e-3,
    "k": 1e3,
    "meg": 1e6,
    "g": 1e9,
    "t": 1e12,
}
_SPICE_NUM = re.compile(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)([a-zA-Z]*)")


def ns(t):
    """Seconds as a SPICE card time: ``353.515n``."""
    if t == 0:
        return "0"
    return f"{t * 1e9:.3f}".rstrip("0").rstrip(".") + "n"


def spice_number(token):
    m = _SPICE_NUM.fullmatch(token)
    if not m:
        raise ValueError(f"not a SPICE number: {token!r}")
    suffix = m.group(2).lower()
    if suffix and suffix not in _SUFFIX:
        raise ValueError(f"unknown SPICE suffix {m.group(2)!r} in {token!r}")
    return float(m.group(1)) * _SUFFIX.get(suffix, 1.0)


def pwl(slope):
    """VCTRL as (time, volts): quiet, one linear ramp of ``slope`` V per 64 cycles, flat."""
    end = VBASE + slope * (RAMP_END - BASE) / (WINDOW * PERIOD)
    return [(0.0, VBASE), (BASE, VBASE), (RAMP_END, end), (TSTOP, end)]


def pwl_text(points):
    def volt(v):
        return f"{v:.6f}".rstrip("0").rstrip(".")

    return "PWL(" + " ".join(f"{ns(t)} {volt(v)}" for t, v in points) + ")"


def parse_pwl(line):
    """The (time, volts) pairs of a ``PWL(...)`` card in ``line``."""
    inner = re.search(r"PWL\(([^)]*)\)", line).group(1).split()
    return [
        (spice_number(inner[i]), spice_number(inner[i + 1]))
        for i in range(0, len(inner), 2)
    ]


def pwl_value(points, t):
    if t <= points[0][0]:
        return points[0][1]
    for (t0, v0), (t1, v1) in itertools.pairwise(points):
        if t <= t1:
            return v0 if t1 == t0 else v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return points[-1][1]


def pwl_span(points, t_lo, t_hi):
    """max minus min of the piecewise-linear ``points`` over [t_lo, t_hi]."""
    ts = [t_lo, t_hi] + [t for t, _ in points if t_lo < t < t_hi]
    vs = [pwl_value(points, t) for t in ts]
    return max(vs) - min(vs)


def edge(k):
    return EDGE0 + k * PERIOD


def violation_edges(points):
    """(first, last) REF edge of the ideal grid whose 64-period VCTRL span reaches 5 mV."""
    false = [
        k
        for k in range(WINDOW, EDGE_COUNT)
        if pwl_span(points, edge(k - WINDOW), edge(k)) >= SPAN_LIMIT
    ]
    return (false[0], false[-1]) if false else (None, None)


def _span_note(points):
    first, last = violation_edges(points)
    if first is None:
        peak = abs(pwl_span(points, edge(MID_RAMP_EDGE - WINDOW), edge(MID_RAMP_EDGE)))
        return f"* REF rising edge: its largest value is {peak * 1e3:g} mV, so it never reaches 5 mV."
    return (
        "* REF rising edge: below 5 mV up to edge "
        f"{first - 1}, at least 5 mV from edge {first} to edge {last}, below again from edge "
        f"{last + 1}."
    )


def body(case):
    """The probe's bench body: the issue #54 smoke stimulus without its error term."""
    points = pwl(CASES[case])
    return "\n".join(
        [
            "",
            "",
            f"* lock-detector slow-ramp probe body, case {case} (issue #320). Not a design.",
            "* Deck = design/netlist/lock_detector.spice (the committed export) + this body.",
            "* 1 GHz (T = 1 ns). REF and TAPN swing 0 .. v(vdd) (issue #336) and TAPN is REF",
            "* delayed by exactly one period, so the phase clause of the predicate holds throughout.",
            f"* VCTRL is an ideal source: quiet at {VBASE:.3f} V for 0-300 ns (baseline), a linear ramp of",
            f"* {CASES[case] * 1e3:+g} mV per 64 cycles from 300 to 600 ns ({points[2][1]:.6f} V at 600 ns), then",
            "* that value held flat to 800 ns. LOCK drives 20 fF. Rolling 64-cycle VCTRL span at each",
            _span_note(points),
            "* Simulated, never measured.",
            "Vdd vdd 0 1.2",
            "Vck ck 0 PULSE(0 1 0.5n 30p 30p 0.47n 1n)",
            "Vt0 t0 0 PULSE(0 1 1.5n 30p 30p 0.47n 1n)",
            "Bref ref 0 V = v(vdd)*v(ck)",
            "Btapn tapn 0 V = v(vdd)*v(t0)",
            f"Vctrl vctrl 0 {pwl_text(points)}",
            "XDUT ref tapn vctrl lock vdd 0 lock_detector",
            "Cl lock 0 20f",
            "",
        ]
    )


def _crossing(name, signal, direction, **window):
    entry = {
        "name": name,
        "crossings": {"signal": signal, "level": dict(HALF), "edge": direction},
    }
    entry["crossings"].update(window)
    return entry


def corners():
    return gridspec.reduced_set_units(CORNERS)["units"]


def base_request(deck, osdi_dir, comment, analysis, measurements):
    """A ``klt sim`` request on ``decks/<deck>.spice``: the fields this bench's probes share.

    Engine, models, OSDI preload, run options and the reduced-set corners. The caller owns the
    comment, the analysis and every measurement, so no probe starts from another probe's request.
    """
    return {
        "_comment": comment,
        "engine": "ngspice",
        "netlist": f"../decks/{deck}.spice",
        "netlist_source": "schematic",
        "models": {
            "pdk": "ihp-sg13g2",
            "lib": "libs.tech/ngspice/models/cornerMOSlv.lib",
        },
        "analysis": analysis,
        "measurements": measurements,
        "options": {
            "osdi_preload": [os.path.join(osdi_dir, name + ".osdi") for name in OSDI],
            "stage_model_inputs": True,
            "keep_artifacts": True,
            "timeout_s": 1800,
        },
        "corners": {"units": corners()},
    }


def tran_request(case, osdi_dir, tstop, comment, extra):
    """A transient probe of ``decks/<case>.spice`` to ``tstop``: the six ``SERIES``, then ``extra``."""
    meas = [
        _crossing(name, signal, direction, max=4000)
        for name, signal, direction in SERIES
    ]
    return base_request(
        case,
        osdi_dir,
        comment=comment,
        analysis={"kind": "tran", "args": f"20p {ns(tstop)}"},
        measurements=meas + extra,
    )


def request(case, osdi_dir):
    """The ``klt sim`` request of one case: capture, row-12-derived gates and the level readings."""
    points = pwl(CASES[case])
    first, last = violation_edges(points)
    meas = [
        dict(
            _crossing("t_lock_rise_base", "v(lock)", "rise", to=ns(BASE), max=10),
            limits={"min": 1},
        ),
        dict(
            _crossing("t_lock_fall_base", "v(lock)", "fall", to=ns(BASE), max=10),
            limits={"max": 0},
        ),
    ]
    if first is None:
        meas.append(
            dict(
                _crossing(
                    "t_lock_fall_unexpected",
                    "v(lock)",
                    "fall",
                    **{"from": ns(BASE), "to": ns(TSTOP)},
                    max=100,
                ),
                limits={"max": 0},
            )
        )
        brackets = (MID_RAMP_EDGE,)
        gate = (
            "a ramp whose rolling 64-cycle VCTRL span stays below 5 mV releases nothing (no LOCK "
            "fall from 300 ns to the end)."
        )
    else:
        deadline = ns(edge(first + LAG))
        meas.append(
            dict(
                _crossing(
                    "t_lock_fall_release",
                    "v(lock)",
                    "fall",
                    **{"from": ns(edge(first)), "to": deadline},
                    max=100,
                ),
                limits={"min": 1},
            )
        )
        meas.append(
            _crossing(
                "t_lock_fall_late",
                "v(lock)",
                "fall",
                **{"from": deadline, "to": ns(TSTOP)},
                max=100,
            )
        )
        brackets = (first - 1, first, last, last + 1)
        gate = (
            f"LOCK falls within 128 cycles of the first edge whose 64-cycle span is at least 5 mV "
            f"(edge {first}, {ns(edge(first))}): one fall by edge {first + LAG} ({deadline})."
        )
    for k in brackets:
        lo, hi = ns(edge(k - WINDOW)), ns(edge(k))
        meas.append(
            {
                "name": f"vmax_e{k}",
                "unit": "V",
                "spice": f".meas tran vmax_e{k} max v(vctrl) from={lo} to={hi}",
            }
        )
        meas.append(
            {
                "name": f"vmin_e{k}",
                "unit": "V",
                "spice": f".meas tran vmin_e{k} min v(vctrl) from={lo} to={hi}",
            }
        )
    for name, card in SCALARS:
        meas.append({"name": name, "unit": "V", "spice": f".meas tran {name} {card}"})
    comment = [
        f"lock-detector slow-ramp probe, case {case} (issue #320): a diagnostic, NOT a graded",
        "spec result (sim/corners.json: the reduced set is never a recorded result) and NOT the",
        "tt smoke gate. Deck = design/netlist/lock_detector.spice (the committed export; the",
        f"envelope's netlist_identity) + the body of decks/{case}.spice: TAPN one period behind REF at",
        f"1 GHz on rail-scaled clocks, VCTRL quiet at {VBASE:.3f} V for 300 ns, then a linear ramp of",
        f"{CASES[case] * 1e3:+g} mV per 64 cycles to 600 ns, then flat to 800 ns. LOCK drives 20 fF.",
        "Capture = 50 %-of-Vdd crossings of REF, TAPN, STILL, good, to and LOCK. Gates derived from",
        "row 12, not spec numbers: the baseline is acquired (a LOCK rise and no fall before 300 ns);",
        gate,
        "The vmax_e*/vmin_e* pairs read the window's max and min of v(vctrl) at the edges that",
        "bracket each 5 mV crossing; the level cards read STILL, good and LOCK inside the ramp.",
        "Submitted --backend batch --wait-for-capacity 600. Simulated, never measured.",
        "Regenerate: python3 -I sim/lock-detector-smoke/ramp_probe.py make <new dir>",
    ]
    return tran_request(case, osdi_dir, TSTOP, comment, meas)


def make(out_dir, osdi_dir, names=tuple(CASES)):
    models = [os.path.join(osdi_dir, name + ".osdi") for name in OSDI]
    missing = next((m for m in models if not os.path.isfile(m)), None)
    if missing:
        print(
            f"ramp_probe.py: FAIL -- OSDI model {missing} is missing; set --osdi-dir or "
            "SG13G2_OSDI_DIR (build them: sim/harness/common/build-osdi.sh).",
            file=sys.stderr,
        )
        return 3
    if os.path.exists(out_dir):
        print(
            f"ramp_probe.py: FAIL -- {out_dir} exists; results are append-only.",
            file=sys.stderr,
        )
        return 3
    with open(NETLIST, encoding="utf-8") as fh:
        netlist = fh.read()
    os.makedirs(os.path.join(out_dir, "decks"))
    os.makedirs(os.path.join(out_dir, "requests"))
    for case in names:
        with open(
            os.path.join(out_dir, "decks", f"{case}.spice"), "w", encoding="utf-8"
        ) as fh:
            fh.write(netlist + body(case))
        with open(
            os.path.join(out_dir, "requests", f"{case}.request.json"),
            "w",
            encoding="utf-8",
        ) as fh:
            json.dump(request(case, osdi_dir), fh, indent=2)
            fh.write("\n")
    digest = hashlib.sha256(netlist.encode("utf-8")).hexdigest()
    print(f"ramp_probe.py: wrote {len(names)} decks and requests to {out_dir}")
    print(f"ramp_probe.py: netlist {NETLIST} sha256 {digest}")
    return 0


def collect(out_dir, names=tuple(CASES)):
    """Move each member's ``artifacts/<case>/report.json`` up to ``<case>.envelope.json``.

    A klt 0.9.x client leaves the report under ``artifacts/<case>.request/``; both spellings are
    read. All or nothing on an existing envelope: nothing moves if any would be overwritten.
    """
    sources = {
        c: next(
            (
                p
                for p in (
                    os.path.join(out_dir, "artifacts", c, "report.json"),
                    os.path.join(out_dir, "artifacts", c + ".request", "report.json"),
                )
                if os.path.isfile(p)
            ),
            os.path.join(out_dir, "artifacts", c, "report.json"),
        )
        for c in names
    }
    targets = {c: os.path.join(out_dir, f"{c}.envelope.json") for c in names}
    taken = [c for c, dst in targets.items() if os.path.exists(dst)]
    if taken:
        print(
            f"ramp_probe.py: FAIL -- {targets[taken[0]]} exists; results are append-only.",
            file=sys.stderr,
        )
        return 3
    rc = 0
    for case, src in sources.items():
        if os.path.isfile(src):
            os.replace(src, targets[case])
        else:
            print(f"ramp_probe.py: FAIL -- {src} is missing.", file=sys.stderr)
            rc = 1
    return rc


def _set(target, cls, **fields):
    target["class"] = cls
    target.update(fields)


def judge(points, t_ref, t_tapn, lock, tstop):
    """Grade one unit's LOCK crossings against the predicate the deck's own VCTRL defines.

    ``lock`` is [(time, "rise" | "fall")]. Windows end at the measured REF crossings.
    """
    n = len(t_ref)
    spans = [pwl_span(points, t_ref[k - WINDOW], t_ref[k]) for k in range(WINDOW, n)]
    pairs = min(len(t_tapn), n)
    phase_err = [(t_tapn[k] - t_ref[k]) - PERIOD for k in range(pairs)]
    phase_ok = pairs >= n - 1 and all(abs(e) <= PHASE_TOL * PERIOD for e in phase_err)
    dev = max((abs(t - edge(k)) for k, t in enumerate(t_ref)), default=None)
    false = [WINDOW + i for i, s in enumerate(spans) if s >= SPAN_LIMIT]

    before = [(t, e) for t, e in lock if t <= BASE]
    acquired = bool(before) and before[-1][1] == "rise"
    out = {
        "edge_count": n,
        "ref_grid_max_dev_s": dev,
        "phase_ok": phase_ok,
        "phase_err_max_s": max((abs(e) for e in phase_err), default=None),
        "acquired": acquired,
        "lock_rise_base_s": next((t for t, e in before if e == "rise"), None),
        "span_max": max(spans, default=0.0),
        "first_false_edge": false[0] if false else None,
        "last_false_edge": false[-1] if false else None,
        "first_false_s": t_ref[false[0]] if false else None,
        "last_false_s": t_ref[false[-1]] if false else None,
        "release_deadline_s": t_ref[false[0] + LAG]
        if false and false[0] + LAG < n
        else None,
        "recovery_deadline_s": t_ref[false[-1] + 1 + LAG]
        if false and false[-1] + 1 + LAG < n
        else None,
        "release": {
            "class": None,
            "time_s": None,
            "lag_s": None,
            "lag_cycles": None,
            "observed_until_s": tstop,
            "reason": None,
        },
        "reasserted_during_violation_s": [],
        "lookback_violation_s": [],
        "recovery": {
            "class": "not-released",
            "time_s": None,
            "deadline_s": None,
            "observed_until_s": tstop,
        },
        "lock_events_s": [[t, e] for t, e in lock],
    }
    release, recovery = out["release"], out["recovery"]
    recovery["deadline_s"] = out["recovery_deadline_s"]
    if not acquired:
        _set(release, "inconclusive", reason="baseline")
    elif not phase_ok:
        _set(release, "inconclusive", reason="phase")
    elif not false:
        falls = [t for t, e in lock if e == "fall" and BASE < t <= tstop]
        if falls:
            _set(release, "unexpected-release", time_s=falls[0])
        else:
            _set(release, "held")
    else:
        first, last = false[0], false[-1]
        t_v, t_dead, t_last = t_ref[first], out["release_deadline_s"], t_ref[last]
        release["observed_until_s"] = t_last
        falls = [t for t, e in lock if e == "fall" and t >= t_v]
        if not falls:
            _set(release, "absent")
        else:
            t_f = falls[0]
            _set(
                release,
                "late" if t_dead is not None and t_f > t_dead else "on-time",
                time_s=t_f,
                lag_s=t_f - t_v,
                lag_cycles=(t_f - t_v) / PERIOD,
            )
            after = [(t, e) for t, e in lock if t > t_f]
            early = [t for t, e in after if e == "rise" and t <= t_last]
            out["reasserted_during_violation_s"] = early
            out["lookback_violation_s"] = [
                t for t in early if t - LAG * PERIOD > t_ref[first - 1]
            ]
            rises = [(t, e) for t, e in after if e == "rise" and t > t_last]
            if rises:
                t_r = rises[0][0]
                _set(
                    recovery,
                    "late"
                    if out["recovery_deadline_s"] is not None
                    and t_r > out["recovery_deadline_s"]
                    else "on-time",
                    time_s=t_r,
                )
            else:
                _set(recovery, "absent")
    return out


def _series(points, t_ref):
    return {
        str(k): round(pwl_span(points, t_ref[k - WINDOW], t_ref[k]), 9)
        for k in range(max(SERIES_FROM, WINDOW), len(t_ref))
    }


def evaluate_unit(points, corner):
    """One corner of the envelope as a timing record (``error`` if it cannot be judged)."""
    meas = {m["name"]: m for m in corner.get("measurements", [])}

    def times(name):
        return list((meas.get(name) or {}).get("crossings", {}).get("times", []))

    def series(name):
        c = (meas.get(name) or {}).get("crossings", {})
        return list(zip(c.get("times", []), c.get("edges", [])))

    def value(name):
        return (meas.get(name) or {}).get("value")

    unit = {
        "unit_status": corner.get("status"),
        "still_events_s": [[t, e] for t, e in series("t_still")],
        "good_events_s": [[t, e] for t, e in series("t_good")],
        "to_rises_s": times("t_to"),
    }
    for name, _ in SCALARS:
        unit[name] = value(name)
    t_ref = times("t_ref")
    if len(t_ref) != EDGE_COUNT:
        unit["error"] = (
            f"REF crossings missing or short ({len(t_ref)} of {EDGE_COUNT} edges); cannot judge"
        )
        return unit
    unit.update(judge(points, t_ref, times("t_tapn"), series("t_lock"), TSTOP))
    unit["span_series"] = _series(points, t_ref)
    for name, entry in meas.items():
        found = BRACKET.match(name)
        if found and entry.get("value") is not None:
            k = int(found.group(1))
            vmin = value(f"vmin_e{k}")
            if vmin is not None:
                exact = pwl_span(points, t_ref[k - WINDOW], t_ref[k])
                unit[f"sim_span_residual_e{k}"] = entry["value"] - vmin - exact
    return unit


def check_envelope(case, env, deck):
    """Raise ValueError unless ENV is CASE's reduced-set run of DECK at this ``VBASE``.

    DECK is the archived deck's bytes: it must end with the stimulus of the requested case and
    baseline, ENV must record its hash as the simulated netlist, and every reduced-set process /
    supply / temperature must appear exactly once.
    """
    if not deck.decode("utf-8").endswith(body(case)):
        raise ValueError(
            f"{case}: archived deck does not carry this case's stimulus at {VBASE:.3f} V"
        )
    sim = env.get("environment") or {}
    if sim.get("netlist_sha256") != hashlib.sha256(deck).hexdigest():
        raise ValueError(f"{case}: envelope did not simulate the case's archived deck")

    def point(process, unit):
        return (process, unit["supply_v"]["Vdd"], unit["temperature_c"])

    expected = sorted(point(u["process"]["name"], u) for u in corners())
    actual = sorted(point(c["process"], c) for c in env.get("corners") or [])
    if actual != expected:
        raise ValueError(
            f"{case}: envelope does not have each reduced-set corner exactly once"
        )


def evaluate(out_dir, names=tuple(CASES), output="timings.json"):
    """Grade every selected ``<case>.envelope.json`` under OUT_DIR into OUT_DIR/OUTPUT.

    Every case passes ``check_envelope`` before anything is written, and an existing OUTPUT is
    never replaced (FileExistsError).
    """
    target = os.path.join(out_dir, output)
    if os.path.lexists(target):
        raise FileExistsError(f"{target} exists; results are append-only (use --output)")
    units = []
    cases = {}
    for case in names:
        slope = CASES[case]
        with open(os.path.join(out_dir, "decks", f"{case}.spice"), "rb") as fh:
            deck = fh.read()
        with open(
            os.path.join(out_dir, f"{case}.envelope.json"), encoding="utf-8"
        ) as fh:
            env = json.load(fh)
        check_envelope(case, env, deck)
        line = next(
            l for l in deck.decode("utf-8").splitlines() if l.startswith("Vctrl vctrl")
        )
        points = parse_pwl(line)
        remote = (env.get("environment") or {}).get("remote") or {}
        cases[case] = {
            "slope_v_per_window": slope,
            "vctrl_end_v": points[2][1],
            "first_false_edge": violation_edges(points)[0],
            "job_id": remote.get("job_id"),
            "status": env.get("status"),
        }
        for corner in env.get("corners", []):
            unit = {
                "case": case,
                "corner_id": corner.get("corner_id"),
                "process": corner.get("process"),
                "supply_v": corner.get("supply_v"),
                "temperature_c": corner.get("temperature_c"),
            }
            unit.update(evaluate_unit(points, corner))
            units.append(unit)
    timings = {
        "issue": 320,
        "predicate": {
            "window_cycles": WINDOW,
            "span_limit_v": SPAN_LIMIT,
            "lag_cycles": LAG,
            "phase_tol": PHASE_TOL,
        },
        "cases": cases,
        "units": units,
    }
    with open(target, "x", encoding="utf-8") as fh:
        json.dump(timings, fh, indent=1, sort_keys=True)
        fh.write("\n")
    return timings


def _ns(t):
    return "none" if t is None else f"{t * 1e9:.3f} ns"


def _v(v, digits=4):
    return "none" if v is None else f"{v:.{digits}f} V"


def summary(timings):
    """Markdown lines: one row per unit, in case then corner order."""
    lines = [
        (
            "| case | corner | first span >= 5 mV | release deadline | STILL min in ramp | "
            "LOCK min in ramp | release | lag | reasserted in violation | recovery |"
        ),
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for u in timings["units"]:
        if "error" in u:
            lines.append(
                f"| {u['case']} | {u['corner_id']} | -- | -- | -- | -- | error: {u['error']} | -- | -- | -- |"
            )
            continue
        r, rec = u["release"], u["recovery"]
        lag = "none" if r["lag_cycles"] is None else f"{r['lag_cycles']:.1f} cycles"
        again = (
            ", ".join(f"{t * 1e9:.3f}" for t in u["reasserted_during_violation_s"])
            or "none"
        )
        lines.append(
            f"| {u['case']} | {u['corner_id']} | "
            + (
                f"edge {u['first_false_edge']}, {u['first_false_s'] * 1e9:.3f} ns"
                if u["first_false_edge"] is not None
                else "never"
            )
            + f" | {_ns(u['release_deadline_s'])} | {_v(u['still_min_ramp'])} | "
            f"{_v(u['lock_min_ramp'])} | {r['class']}"
            + (f" ({r['reason']})" if r["reason"] else "")
            + f" | {lag} | {again} | {rec['class']} |"
        )
    return lines


def high_intervals(lock, tstop, starts_high):
    """[(start, end)] of LOCK above half supply, from its crossings and its level at time zero."""
    out, start = [], 0.0 if starts_high else None
    for t, e in lock:
        if e == "rise" and start is None:
            start = t
        elif e == "fall" and start is not None:
            out.append((start, t))
            start = None
    if start is not None:
        out.append((start, tstop))
    return out


def lookback_cover(true_edges, t_ref):
    """Merged [(start, end)] of the times at which row 12 allows LOCK to be high.

    A window that is true at REF edge k holds until edge k + 1, and LOCK may lag it by 128 cycles,
    counted on the measured REF edges while the capture has them (as the deadlines are).
    """
    merged = []
    n = len(t_ref)
    for k in true_edges:
        end = k + 1 + LAG
        hi = t_ref[end] if end < n else t_ref[-1] + (end - (n - 1)) * PERIOD
        lo = t_ref[k]
        if merged and lo <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi])
    return [(lo, hi) for lo, hi in merged]


def grade_unit(points, t_ref, t_tapn, lock, lock_at_end, vdd, tstop=None):
    """One unit's row 12 verdict: every clause as a named check, ``verdict`` pass or fail."""
    tstop = TSTOP if tstop is None else tstop
    j = judge(points, t_ref, t_tapn, lock, tstop)
    n = len(t_ref)
    spans = {k: pwl_span(points, t_ref[k - WINDOW], t_ref[k]) for k in range(WINDOW, n)}
    true_edges = [k for k in spans if j["phase_ok"] and spans[k] < SPAN_LIMIT]
    first_true = true_edges[0] if true_edges else None
    ends_high = lock_at_end is not None and lock_at_end > 0.5 * vdd
    starts_high = lock[0][1] == "fall" if lock else ends_high
    highs = high_intervals(lock, tstop, starts_high)
    cover = lookback_cover(true_edges, t_ref)
    uncovered = [
        [a, b] for a, b in highs if not any(lo <= a and b <= hi for lo, hi in cover)
    ]
    rise = next((t for t, e in lock if e == "rise"), None)
    acq_deadline = (
        t_ref[first_true + LAG]
        if first_true is not None and first_true + LAG < n
        else None
    )
    false = j["first_false_edge"] is not None
    recovered = j["last_false_edge"] + 1 if false else None
    release, recovery = j["release"], j["recovery"]
    falls_after_recovery = [
        t
        for t, e in lock
        if e == "fall" and recovery["time_s"] is not None and t > recovery["time_s"]
    ]
    checks = {
        "phase": j["phase_ok"],
        "starts_low": not starts_high,
        "acquisition": rise is not None
        and first_true is not None
        and acq_deadline is not None
        and t_ref[first_true] <= rise <= acq_deadline,
        "high_before_stimulus": j["acquired"]
        and not any(e == "fall" and t <= BASE for t, e in lock),
        "lookback": not uncovered,
        "ends_high": ends_high,
    }
    if false:
        checks["release"] = release["class"] == "on-time"
        checks["stays_low"] = checks["release"] and not j["reasserted_during_violation_s"]
        checks["recovery"] = recovery["class"] == "on-time" and not falls_after_recovery
    else:
        checks["holds"] = release["class"] == "held"
    return {
        "first_true_edge": first_true,
        "first_true_s": t_ref[first_true] if first_true is not None else None,
        "acquisition_deadline_s": acq_deadline,
        "lock_starts_high": starts_high,
        "lock_first_rise_s": rise,
        "first_false_edge": j["first_false_edge"],
        "first_false_s": j["first_false_s"],
        "last_false_edge": j["last_false_edge"],
        "last_false_s": j["last_false_s"],
        "release_deadline_s": j["release_deadline_s"],
        "release_class": release["class"],
        "release_s": release["time_s"],
        "reasserted_during_violation_s": j["reasserted_during_violation_s"],
        "first_recovered_true_edge": recovered,
        "first_recovered_true_s": t_ref[recovered]
        if recovered is not None and recovered < n
        else None,
        "recovery_deadline_s": j["recovery_deadline_s"],
        "recovery_class": recovery["class"] if false else None,
        "recovery_s": recovery["time_s"],
        "lock_events_s": j["lock_events_s"],
        "lock_high_s": [[a, b] for a, b in highs],
        "lookback_uncovered_s": uncovered,
        "lock_at_end_v": lock_at_end,
        "span_max_v": j["span_max"],
        "phase_err_max_s": j["phase_err_max_s"],
        "checks": checks,
        "verdict": "pass" if all(checks.values()) else "fail",
    }


def grade(out_dir, names=tuple(CASES), output="verdicts.json"):
    """Row 12 verdicts of every selected case under OUT_DIR into OUT_DIR/OUTPUT (never replaced)."""
    target = os.path.join(out_dir, output)
    if os.path.lexists(target):
        raise FileExistsError(f"{target} exists; results are append-only (use --output)")
    units = []
    for case in names:
        with open(os.path.join(out_dir, "decks", f"{case}.spice"), "rb") as fh:
            deck = fh.read()
        with open(
            os.path.join(out_dir, f"{case}.envelope.json"), encoding="utf-8"
        ) as fh:
            env = json.load(fh)
        check_envelope(case, env, deck)
        line = next(
            l for l in deck.decode("utf-8").splitlines() if l.startswith("Vctrl vctrl")
        )
        points = parse_pwl(line)
        sim = env.get("environment") or {}
        for corner in env.get("corners", []):
            meas = {m["name"]: m for m in corner.get("measurements", [])}

            def crossings(name):
                c = (meas.get(name) or {}).get("crossings", {})
                return list(zip(c.get("times", []), c.get("edges", [])))

            unit = {
                "case": case,
                "vbase_v": VBASE,
                "corner_id": corner.get("corner_id"),
                "job_id": (sim.get("remote") or {}).get("job_id"),
                "deck_sha256": sim.get("netlist_sha256"),
            }
            t_ref = [t for t, _ in crossings("t_ref")]
            if corner.get("status") not in ("pass", "fail") or len(t_ref) != EDGE_COUNT:
                unit.update(
                    error=f"unit status {corner.get('status')!r}, {len(t_ref)} of {EDGE_COUNT} REF edges",
                    verdict="fail",
                )
            else:
                unit.update(
                    grade_unit(
                        points,
                        t_ref,
                        [t for t, _ in crossings("t_tapn")],
                        crossings("t_lock"),
                        (meas.get("lock_at_end") or {}).get("value"),
                        corner["supply_v"]["Vdd"],
                    )
                )
            units.append(unit)
    result = {
        "issue": 542,
        "vbase_v": VBASE,
        "predicate": {
            "window_cycles": WINDOW,
            "span_limit_v": SPAN_LIMIT,
            "lag_cycles": LAG,
            "phase_tol": PHASE_TOL,
        },
        "units": units,
    }
    with open(target, "x", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1, sort_keys=True)
        fh.write("\n")
    return result


def grade_summary(result):
    """Markdown lines: one row per graded unit (times in ns)."""

    def t(v):
        return "none" if v is None else f"{v * 1e9:.3f}"

    lines = [
        "| bias (V) | case | corner | first true window | `LOCK` rise | rise deadline | first false window "
        "| release | release deadline | first recovered true window | recovery | recovery deadline "
        "| lookback gaps | verdict |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for u in result["units"]:
        if "error" in u:
            lines.append(
                f"| {u['vbase_v']:.3f} | `{u['case']}` | {u['corner_id']} | error: {u['error']} "
                "| | | | | | | | | | **FAIL** |"
            )
            continue
        failed = sorted(k for k, ok in u["checks"].items() if not ok)
        lines.append(
            f"| {u['vbase_v']:.3f} | `{u['case']}` | {u['corner_id']} | {t(u['first_true_s'])} "
            f"| {t(u['lock_first_rise_s'])} | {t(u['acquisition_deadline_s'])} | {t(u['first_false_s'])} "
            f"| {t(u['release_s'])} | {t(u['release_deadline_s'])} | {t(u['first_recovered_true_s'])} "
            f"| {t(u['recovery_s'])} | {t(u['recovery_deadline_s'])} | {len(u['lookback_uncovered_s'])} "
            f"| {'pass' if u['verdict'] == 'pass' else '**FAIL** (' + ', '.join(failed) + ')'} |"
        )
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make", help="write the decks and requests into a new OUT_DIR")
    m.add_argument("out_dir")
    m.add_argument("--osdi-dir", default=os.environ.get("SG13G2_OSDI_DIR"))
    c = sub.add_parser(
        "collect", help="move each member report to <case>.envelope.json"
    )
    c.add_argument("out_dir")
    e = sub.add_parser("evaluate", help="grade OUT_DIR's envelopes into timings.json")
    e.add_argument("out_dir")
    e.add_argument(
        "--output", default="timings.json", help="new result file name in OUT_DIR"
    )
    g = sub.add_parser(
        "grade", help="row 12 verdict of every unit in OUT_DIR into verdicts.json"
    )
    g.add_argument("out_dir")
    g.add_argument(
        "--output", default="verdicts.json", help="new result file name in OUT_DIR"
    )
    for p in (m, c, e, g):
        p.add_argument("--cases", nargs="+", choices=list(CASES), default=list(CASES))
    for p in (m, e, g):
        p.add_argument("--vbase", type=float, default=DEFAULT_VBASE)
    args = ap.parse_args(argv)
    global VBASE
    VBASE = getattr(args, "vbase", DEFAULT_VBASE)
    if args.cmd == "make":
        if not args.osdi_dir:
            print(
                "ramp_probe.py: FAIL -- no OSDI directory (--osdi-dir or SG13G2_OSDI_DIR).",
                file=sys.stderr,
            )
            return 3
        return make(args.out_dir, args.osdi_dir, args.cases)
    if args.cmd == "collect":
        return collect(args.out_dir, args.cases)
    if args.cmd == "grade":
        try:
            result = grade(args.out_dir, args.cases, args.output)
        except (FileExistsError, KeyError, TypeError, ValueError) as err:
            print(f"ramp_probe.py: FAIL -- evidence rejected: {err}", file=sys.stderr)
            return 2
        print("\n".join(grade_summary(result)))
        return 0 if all(u["verdict"] == "pass" for u in result["units"]) else 1
    try:
        timings = evaluate(args.out_dir, args.cases, args.output)
    except (FileExistsError, KeyError, TypeError, ValueError) as err:
        print(f"ramp_probe.py: FAIL -- evidence rejected: {err}", file=sys.stderr)
        return 2
    print("\n".join(summary(timings)))
    return 1 if any("error" in u for u in timings["units"]) else 0


if __name__ == "__main__":
    sys.exit(main())
