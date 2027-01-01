#!/usr/bin/env python3
"""LOCK assertion after a rail-to-lock VCTRL excursion (issue #554): make, evaluate.

    assert_probe.py make OUT_DIR [--osdi-dir DIR]
    assert_probe.py evaluate OUT_DIR [--output NAME]

Row 12 lets ``LOCK`` rise up to 128 input cycles after the Locked predicate first
holds. The detector's movement sensor (``vmov_cmp``, decision 0031) compares
VCTRL with a low-passed copy, so after a large excursion the copy has to catch
up before ``STILL`` returns, and only then does the 64-cycle count start. This
tool builds the two diagnostics that time that against the deadline, and grades
them from the envelopes alone.

``make`` writes two request sets into a new OUT_DIR (results are append-only):

* ``loop/`` -- a ``dllbench.py build --reduced-set`` of this bench on the mixed
  DUT ``dut.json`` (behavioural loop ``dll_mixed_loop.spice`` around the
  committed ``design/netlist/lock_detector.spice``), start state
  ``s5c_reenable`` (disable at 800 ns, re-enable at 900 ns; the re-enable
  resets VCTRL to the VDD rail and the loop slews it back to lock), 2 us at
  1 GHz. On top of the bench's ``samples`` profile the request gets the
  history cards the exact predicate needs: VDD/2 crossings of REF, T8, EN,
  ``LOCK``, ``STILL``, ``good``, the two phase flags and the counter
  time-out; the maximum and minimum of VCTRL in every input cycle and over
  the final 64 periods through the stop; the last simulated time; and the
  sensor's four tap nodes every 16 cycles (filter lag and thresholds).
* ``sensor/`` -- ``vmov_cmp`` alone (five copies, one per stimulus, each loaded
  with the detector's own ``nand3_lv`` + ``inv_lv``): VCTRL held at a rail,
  slewed linearly to the lock bias, then held. Reduced-set corners.

Both are submitted by hand through ``klt sim`` with ``--report-out`` naming
``loop/f100.envelope.json`` and ``sensor/slew.envelope.json`` (README.md).
``evaluate`` first checks that both envelopes contain usable results for OUT_DIR's
own decks, DUT and corners and that the capture reaches the planned stop
(``check_coverage``), then writes ``timings.json`` (or ``--output NAME``, never
replacing a file) and prints the tables of the record. It reads OUT_DIR alone,
never the checkout's netlists, so an archived run replays after the design moves.

Predicate, as ``spec/target-spec.md`` "Locked": at REF edge j the 64 enabled cycles
j-63 .. j each pair with the T8 edge of the same index within 2 % of T of one
period, and VCTRL moves less than 5 mV peak to peak over those cycles. The
window qualifies at the later of REF edge j+1 and T8 edge j. Simulated, never measured.
A probe on a mixed model, not a graded spec result.
"""

import argparse
import hashlib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
ROOT = os.path.dirname(SIM)
DETECTOR = os.path.join(ROOT, "design", "netlist", "lock_detector.spice")
DUT = os.path.join(HERE, "dut.json")
CORNERS = os.path.join(SIM, "corners.json")
sys.path.insert(0, os.path.join(SIM, "harness"))

import dllbench  # noqa: E402
import evidence  # noqa: E402
import gridspec  # noqa: E402
from lock_history import (  # noqa: E402
    LOCK_LATENCY_CYCLES as LAG, VC_PP_MAX as SPAN_LIMIT, WINDOW, delay_error, missed_assertions, missed_releases,
    predicate_windows, qualifying_runs, ripple, roundoff, unqualified_highs)

F0 = 1e9
PERIOD = 1 / F0
TOL = 0.02
EDGE0 = 0.05e-9  # the testbench's 100 ps input edge crosses VDD/2 50 ps into the period
EDGE_TOL = 1e-12  # the input is an ideal source; the per-cycle VCTRL cards are timed from its ideal edges
ENABLE_TOL = 0.1e-9  # the testbench's 50 ps enable edges, twice over
START_AT = 100e-12  # the START_LEVELS samples
LAG_STEP = 16
LOOP_TAG = "f100"
# Only the two original 20270101T071638Z envelopes can replay without a measured
# capture end. The loop envelope also lacks the stop-window extrema: its last
# VCTRL card ends 950 ps before the stop.
HISTORICAL_LOOP_SHA256 = "0ee3d1fb39c99700f5c31aaa1e16e6002f19d52f1c8e4707c8e53e56c02285cb"
HISTORICAL_SENSOR_SHA256 = "142a1f61ce5314ef194fcbf2e4fd04d4a53fda33ff6e7d0ec2f8822d173d7539"
DET = "xdut.xlock"
HALF = {"frac_of": "Vdd", "fraction": 0.5}
LOOP_SERIES = (
    ("t_ref", "v(in)", "rise", 4000),
    ("t_t8", "v(tap8)", "rise", 4000),
    ("t_en", "v(en)", "either", 100),
    ("t_lock", "v(lock)", "either", 4000),
    ("t_still", f"v({DET}.still)", "either", 20000),
    ("t_good", f"v({DET}.good)", "either", 20000),
    ("t_s1", f"v({DET}.s1)", "either", 20000),
    ("t_s2n", f"v({DET}.s2_n)", "either", 20000),
    ("t_to", f"v({DET}.to)", "rise", 4000),
)
START_LEVELS = (("lock_t0", "v(lock)"), ("still_t0", f"v({DET}.still)"), ("good_t0", f"v({DET}.good)"),
                ("s1_t0", f"v({DET}.s1)"), ("s2n_t0", f"v({DET}.s2_n)"))
LEVEL_OF = {"t_lock": "lock_t0", "t_still": "still_t0", "t_good": "good_t0", "t_s1": "s1_t0", "t_s2n": "s2n_t0"}
# The sensor's four tap nodes, read one by one: ngspice allows 99 par() calls in a file, and the
# differences (filter lag vsa-vsb, thresholds vsah-vsa and vsa-vsal) every 16 cycles would need 372.
SENSOR_NODES = ("vsa", "vsb", "vsah", "vsal")
PAR_LIMIT = 99

# sensor probe: VCTRL as a fraction of the corner's own VDD. LOCK_FRAC is the
# excursion end reported on PR #550 (0.823 V at 1.32 V), scaled with the rail.
LOCK_FRAC = 0.6235
SLEW_START = 300e-9
SENSOR_STOP = 1800e-9
SENSOR_CASES = (
    # name, start fraction, slew duration (s); None = no slew (control)
    ("fast", 1.0, 1e-9),
    ("w64", 1.0, 64e-9),
    ("w256", 1.0, 256e-9),
    ("low", 0.0, 1e-9),
    ("hold", LOCK_FRAC, None),
)
LADDER_NS = (10, 20, 40, 60, 80, 100, 120, 160, 200, 250, 300, 400)
LADDER_CASES = ("fast", "low")
OSDI = ("psp103", "psp103_nqs", "r3_cmc", "mosvar")
MOS_MODELS = {"pdk": "ihp-sg13g2", "lib": "libs.tech/ngspice/models/cornerMOSlv.lib"}


class ProbeError(ValueError):
    pass


def fnum(x):
    return f"{x:.9g}"


def edge(k):
    """Ideal VDD/2 time (s) of REF rising edge k (1-based, as ngspice counts ``rise=k``)."""
    return EDGE0 + (k - 1) * PERIOD


def _crossing(name, signal, direction, cap):
    return {"name": name, "crossings": {"signal": signal, "level": dict(HALF), "edge": direction, "max": cap}}


def _card(name, text, unit="V"):
    return {"name": name, "unit": unit, "spice": f".meas tran {name} {text}"}


def stop_cards(run):
    interval = f"from={fnum(run - WINDOW * PERIOD)} to={fnum(run)}"
    return [_card(f"vc{op}_stop", f"{op} v(vc) {interval}") for op in ("min", "max")]


def end_card():
    """The last time the transient reached. ngspice clips the interval of a ``max`` or ``min`` card to
    the samples it has and reports no error, so no other card shows a capture that stopped early."""
    return _card("capture_end", "max time", "s")


def loop_cards(run):
    """The history cards added to the bench's ``samples`` request."""
    cycles = int(round(run / PERIOD)) - 1
    out = [_crossing(*s) for s in LOOP_SERIES]
    for name, sig in START_LEVELS:
        out.append(_card(name, f"find {sig} at=100p"))
    for k in range(1, cycles + 1):
        lo, hi = fnum(edge(k)), fnum(edge(k + 1))
        out.append(_card(f"vhi_{k:04d}", f"max v(vc) from={lo} to={hi}"))
        out.append(_card(f"vlo_{k:04d}", f"min v(vc) from={lo} to={hi}"))
    out.extend(stop_cards(run))
    out.append(end_card())
    for k in range(LAG_STEP, cycles + 1, LAG_STEP):
        at = fnum(edge(k))
        for node in SENSOR_NODES:
            out.append(_card(f"{node}_{k:04d}", f"find v({DET}.xmov.{node}) at={at}"))
    return out


def par_calls(request):
    """How many ``par(`` calls the request's ``.meas`` cards put in one deck (ngspice aborts above 99)."""
    return sum(m.get("spice", "").count("par(") for m in request["measurements"])


def sensor_taps(vals, k):
    """(lag, upper threshold, lower threshold) in volts at cycle k, or None when a tap is missing."""
    tap = [vals.get(f"{node}_{k:04d}") for node in SENSOR_NODES]
    if None in tap:
        return None
    vsa, vsb, vsah, vsal = tap
    return vsa - vsb, vsah - vsa, vsa - vsal


LOOP_COMMENT = (
    "Issue #554 diagnostic on the MIXED model (sim/lock-assert/dut.json): history cards added by "
    "sim/lock-assert/assert_probe.py after the dllbench build -- VDD/2 crossings of REF, T8, EN, LOCK and the "
    "detector's STILL, good, s1, s2_n and counter time-out; max and min of VCTRL in every input cycle "
    "(vhi_k / vlo_k, cycle k from ideal REF edge k to k+1) and the last 64 periods through the stop "
    "(vcmax_stop / vcmin_stop); the last simulated time (capture_end); the sensor's four tap nodes vsa, vsb, vsah and vsal "
    "every 16 cycles (filter lag vsa-vsb, thresholds vsah-vsa and vsa-vsal). Not a graded spec result. "
    "Submit with --wait-for-capacity 600."
)


def _ns(t):
    return f"{t * 1e9:.6g}n"


def sensor_pwl(start, slew):
    if slew is None:
        return f"PWL(0 {start:g} {_ns(SENSOR_STOP)} {start:g})"
    end = SLEW_START + slew
    return f"PWL(0 {start:g} {_ns(SLEW_START)} {start:g} {_ns(end)} {LOCK_FRAC:g} {_ns(SENSOR_STOP)} {LOCK_FRAC:g})"


def sensor_body(track=False):
    # The nominal slews exercise the pole. Keep the optional bypass open.
    pin = "0 " if track else ""
    lines = [
        "",
        "",
        "* vmov_cmp slew-recovery probe body (issue #554). Not a design.",
        "* Deck = lock_detector.spice (for its vmov_cmp, nand3_lv and",
        "* inv_lv) + this body: five copies of vmov_cmp, one per VCTRL stimulus. Each STILL drives what it",
        "* drives in the detector: input A3 of a nand3_lv whose other inputs are enabled, then an inv_lv",
        "* (the detector's `bad` and `good`). VCTRL is an ideal source, a fraction of the corner's own VDD:",
        f"* held at a rail from the operating point to {_ns(SLEW_START)}, slewed linearly to {LOCK_FRAC:g} x VDD",
        f"* (0.823 V at 1.32 V, the excursion reported on PR #550; 0.748 V at 1.20 V; 0.673 V at 1.08 V), held to {_ns(SENSOR_STOP)}.",
        "* Simulated, never measured.",
        "Vdd vdd 0 1.2",
    ]
    for name, start, slew in SENSOR_CASES:
        what = "no slew (control)" if slew is None else f"{start:g} x VDD -> {LOCK_FRAC:g} x VDD in {_ns(slew)}"
        lines += [
            f"* case {name}: {what}",
            f"Vf_{name} f_{name} 0 {sensor_pwl(start, slew)}",
            f"Bv_{name} vc_{name} 0 V = v(vdd)*v(f_{name})",
            f"X{name} vc_{name} still_{name} {pin}vdd 0 vmov_cmp",
            f"Xg_{name} vdd vdd still_{name} bad_{name} vdd 0 nand3_lv",
            f"Xi_{name} bad_{name} good_{name} vdd 0 inv_lv",
        ]
    return "\n".join(lines) + "\n"


def sensor_request(osdi_dir):
    meas = []
    pre, end = _ns(SLEW_START - 1e-9), _ns(SENSOR_STOP - 1e-9)
    for name, _, slew in SENSOR_CASES:
        x = f"x{name}"
        meas.append(_crossing(f"t_still_{name}", f"v(still_{name})", "either", 1000))
        meas.append(_crossing(f"t_good_{name}", f"v(good_{name})", "either", 1000))
        for tag, at in (("pre", pre), ("end", end)):
            meas.append(_card(f"still_{name}_{tag}", f"find v(still_{name}) at={at}"))
            meas.append(_card(f"vc_{name}_{tag}", f"find v(vc_{name}) at={at}"))
            meas.append(_card(f"lag_{name}_{tag}", f"find par('v({x}.vsa)-v({x}.vsb)') at={at}"))
            meas.append(_card(f"thh_{name}_{tag}", f"find par('v({x}.vsah)-v({x}.vsa)') at={at}"))
            meas.append(_card(f"thl_{name}_{tag}", f"find par('v({x}.vsa)-v({x}.vsal)') at={at}"))
        if name in LADDER_CASES:
            for d in LADDER_NS:
                at = _ns(SLEW_START + slew + d * 1e-9)
                meas.append(_card(f"lag_{name}_p{d:03d}", f"find par('v({x}.vsa)-v({x}.vsb)') at={at}"))
    meas.append(end_card())
    return {
        "_comment": [
            "vmov_cmp slew-recovery probe (issue #554): a diagnostic, NOT a graded spec result (the reduced set is",
            "never a recorded result). Deck = design/netlist/lock_detector.spice + the body of decks/slew.spice:",
            "five copies of the committed vmov_cmp, each behind its own VCTRL stimulus (a fraction of the corner's",
            f"VDD): rail held to {_ns(SLEW_START)}, linear slew to {LOCK_FRAC:g} x VDD, held to {_ns(SENSOR_STOP)}. Cases: "
            + "; ".join(f"{n} = {'no slew' if s is None else f'{a:g} -> {LOCK_FRAC:g} in {_ns(s)}'}" for n, a, s in SENSOR_CASES) + ".",
            "Capture = VDD/2 crossings of each STILL and of the `good` it gates; levels, filter lag (vsa-vsb) and the",
            "two thresholds before the slew and at the end; the lag on a ladder after the 1 ns slews; the last",
            "simulated time.",
            "Submitted --backend batch --wait-for-capacity 600. Simulated, never measured.",
            "Regenerate: python3 -I sim/lock-assert/assert_probe.py make <new dir>",
        ],
        "engine": "ngspice",
        "netlist": "../decks/slew.spice",
        "netlist_source": "schematic",
        "models": MOS_MODELS.copy(),
        "analysis": {"kind": "tran", "args": f"50p {_ns(SENSOR_STOP)} 0 100p"},
        "measurements": meas,
        "options": {
            "osdi_preload": [os.path.join(osdi_dir, name + ".osdi") for name in OSDI],
            "stage_model_inputs": True,
            "keep_artifacts": True,
            "timeout_s": 600,
        },
        "corners": {"units": gridspec.reduced_set_units(CORNERS)["units"]},
    }


TRACK_SIGNATURE = b".subckt vmov_cmp VCTRL STILL TRACK VDD VSS"


def make(out_dir, osdi_dir, *, detector=None, save_vectors=None):
    if os.path.exists(out_dir):
        raise ProbeError(f"{out_dir} exists; results are append-only")
    missing = next((m for m in (os.path.join(osdi_dir, n + ".osdi") for n in OSDI) if not os.path.isfile(m)), None)
    if missing:
        raise ProbeError(f"OSDI model {missing} is missing; set --osdi-dir or SG13G2_OSDI_DIR")
    os.makedirs(out_dir)
    loop = os.path.join(out_dir, "loop")
    dut_path, path = DUT, DETECTOR
    if detector is not None:
        # Keep the comparison wholly inside the new run. dllbench hashes
        # both sources while staging the same wrapper for either detector.
        path = os.path.join(out_dir, "lock_detector.spice")
        with open(path, "xb") as fh:
            fh.write(detector)
        dut = evidence.load(DUT)
        dut.pop("_comment", None)
        # Count ".." between real paths: the kernel resolves each one from a
        # symlink's target, not from the path as typed.
        wrapper = os.path.realpath(os.path.join(HERE, dut["netlist"][1]))
        dut["netlist"] = ["lock_detector.spice", os.path.relpath(wrapper, os.path.realpath(out_dir))]
        dut["note"] = "MIXED MODEL, diagnostic only (#557), archived lock_detector.spice in dll_mixed_loop"
        dut_path = os.path.join(out_dir, "dut.json")
        gridspec.write_request(dut, dut_path)
    dllbench.build(HERE, loop, dut_path, F0, TOL, 5.0, osdi_dir, reduced=True, save_vectors=save_vectors)
    req_path = os.path.join(loop, "requests", f"{LOOP_TAG}.request.json")
    req = evidence.load(req_path)
    req["_comment"] = list(req.get("_comment") or []) + [LOOP_COMMENT]
    req["measurements"] += loop_cards(dllbench.run_length(F0))
    sreq = sensor_request(osdi_dir)
    if detector is not None:
        req["backend"] = sreq["backend"] = "batch"
        req["_comment"].append("#557 paired diagnostic, archived detector plus solver waveform capture.")
        sreq["_comment"] = ["#557 nominal slews on the archived detector. TRACK, if present, is held low."]
    for name, r in ((LOOP_TAG, req), ("slew", sreq)):
        if par_calls(r) > PAR_LIMIT:
            raise ProbeError(f"{name}: {par_calls(r)} par() calls; ngspice aborts a deck above {PAR_LIMIT}")
    gridspec.write_request(req, req_path)
    sensor = os.path.join(out_dir, "sensor")
    os.makedirs(os.path.join(sensor, "decks"))
    netlist = _read(path)
    with open(os.path.join(sensor, "decks", "slew.spice"), "wb") as fh:
        fh.write(netlist + sensor_body(TRACK_SIGNATURE in netlist.splitlines()).encode())
    gridspec.write_request(sreq, os.path.join(sensor, "requests", "slew.request.json"))
    digest = _sha(netlist)
    print(f"assert_probe.py: wrote {loop} and {sensor}")
    print(f"assert_probe.py: detector {os.path.relpath(path, ROOT)} sha256 {digest}")
    return 0


# ---- evaluation -----------------------------------------------------------

def level_at(start_high, times, t):
    """Level (bool) at time t of a signal that starts ``start_high`` and toggles at each of ``times``."""
    return start_high ^ (sum(1 for x in times if x <= t) % 2 == 1)


def crossing_series(corner, stop):
    """{name: crossings} of one unit; a truncated or malformed series is refused."""
    out = {}
    for m in corner.get("measurements", []):
        if "crossings" not in m:
            continue
        c = m["crossings"] or {}
        where = f"{corner['corner_id']}: crossing series {m['name']}"
        if c.get("level") != corner["supply_v"]["Vdd"] / 2:
            raise ProbeError(f"{where} is not at VDD/2")
        if c.get("truncated") is not False:
            raise ProbeError(f"{where} is truncated")
        times, edges = c.get("times"), c.get("edges")
        if not isinstance(times, list) or not isinstance(edges, list) or len(times) != len(edges):
            raise ProbeError(f"{where} does not record a direction for every crossing")
        count = m.get("value")
        if type(count) not in (int, float) or count != len(times):
            raise ProbeError(f"{where} reports {count!r} crossings but records {len(times)}")
        if any(type(t) not in (int, float) or not 0 <= t <= stop for t in times):
            raise ProbeError(f"{where} has a time outside the capture")
        if any(b <= a for a, b in zip(times, times[1:])):
            raise ProbeError(f"{where} is not in time order")
        out[m["name"]] = c
    return out


def history(where, c, samples):
    """(level before the first crossing, [(time, "rise" | "fall")]) from the recorded directions.

    ``samples`` is [(time, high)], the levels sampled in the same run. Directions that do not
    alternate, or a sample that contradicts them, mean the series is not the signal's history."""
    evs = list(zip(c["times"], c["edges"]))
    kinds = [kind for _, kind in evs]
    if any(kind not in ("rise", "fall") for kind in kinds) or any(a == b for a, b in zip(kinds, kinds[1:])):
        raise ProbeError(f"{where}: recorded crossing directions do not alternate")
    start = kinds[0] == "fall" if kinds else samples[0][1]
    for t, high in samples:
        if level_at(start, c["times"], t) != high:
            raise ProbeError(f"{where}: sampled {'high' if high else 'low'} at {t * 1e9:.3f} ns, "
                             "against the recorded crossing directions")
    return start, evs


def value(corner, vals, name):
    v = vals.get(name)
    if v is None:
        raise ProbeError(f"{corner['corner_id']}: measurement {name} is missing")
    return v


def check_coverage(where, cross, vhi, vlo, t_dis, t_re, run):
    """Raise ProbeError unless the capture observed the whole run up to ``run``.

    The assertion is graded against the planned stop, so every REF edge, both enable transitions,
    VCTRL's extremes in every whole cycle, and every T8 arrival that a locked line owes by the stop
    (REF edge k plus one period plus the tolerance) have to be there. A capture cut short, or a line
    that stopped, would otherwise read as a predicate that holds "to the end"."""
    missing = next((n for n, *_ in LOOP_SERIES if n not in cross), None)
    if missing:
        raise ProbeError(f"{where}: crossing series {missing} is missing")
    t_ref, t_t8 = cross["t_ref"]["times"], cross["t_t8"]["times"]
    for name in ("t_ref", "t_t8", "t_to"):
        if any(kind != "rise" for kind in cross[name]["edges"]):
            raise ProbeError(f"{where}: {name} holds a crossing that is not a rise")
    due = math.floor((run - EDGE0) / PERIOD + 1e-6) + 1
    bad = next((k for k in range(1, due + 1) if k > len(t_ref) or abs(t_ref[k - 1] - edge(k)) > EDGE_TOL), None)
    if bad or len(t_ref) != due:
        raise ProbeError(f"{where}: incomplete capture: REF edge {bad or due + 1} of {due} is not at its ideal time "
                         f"({len(t_ref)} edges recorded)")
    en = list(zip(cross["t_en"]["times"], cross["t_en"]["edges"]))
    want = [(t_dis, "fall"), (t_re, "rise")]
    if [kind for _, kind in en] != ["fall", "rise"] or any(abs(t - w) > ENABLE_TOL for (t, _), (w, _) in zip(en, want)):
        raise ProbeError(f"{where}: incomplete capture: EN crossings {en} are not the disable and the re-enable")
    cycles = int(round(run / PERIOD)) - 1
    bad = next((k for k in range(1, cycles + 1) if k not in vhi or k not in vlo or vhi[k] < vlo[k]), None)
    if bad:
        raise ProbeError(f"{where}: incomplete capture: no VCTRL maximum and minimum for input cycle {bad} of {cycles}")
    owed = sum(1 for t in t_ref if t + (1 + TOL) * PERIOD <= run)
    if not owed <= len(t_t8) <= due:
        raise ProbeError(f"{where}: {len(t_t8)} T8 arrivals, and {owed} to {due} fit a line within tolerance up to the stop: "
                         "the capture is incomplete or the delay is out of tolerance at the stop")
    late = next((k for k, (a, b) in enumerate(zip(t_ref, t_t8), 1) if b <= a), None)
    if late:
        raise ProbeError(f"{where}: T8 edge {late} arrives before REF edge {late} launches")


def sustained_rise(evs, stop_high):
    """Time of the last rise after which the signal never falls, or None when it ends low
    or never crossed (``stop_high`` is the level at the end of the record)."""
    if not stop_high or not evs:
        return None
    return evs[-1][0] if evs[-1][1] == "rise" else None


def check_delay_cards(corner, vals, t_ref, delays, j_end):
    """Check the bench's ordinal REF/T8 observations against the same VDD/2 crossings.

    The bench's final window ends at j_end, before the last complete cycle used
    by the exact predicate. The two lock times can legitimately differ.
    """
    if type(j_end) is not int or not WINDOW <= j_end <= len(delays):
        raise ProbeError(f"{corner['corner_id']}: invalid final delay window ending at {j_end}")

    def check(name, expected, eps=roundoff(t_ref[-1])):
        measured = value(corner, vals, name)
        # ngspice prints six significant digits. Also accept full precision,
        # allowing for roundoff in the subtraction of two crossing times.
        if measured != float(f"{expected:.6g}") and abs(measured - expected) > eps:
            raise ProbeError(f"{corner['corner_id']}: {name}={measured} disagrees with crossings ({expected})")

    check("tclk_edge", t_ref[0])
    for j in range(dllbench.SAMPLE_STEP, j_end + 1, dllbench.SAMPLE_STEP):
        check(f"te_{j}", t_ref[j - 1])
        check(f"ds_{j}", delays[j])
    worst = 0.0
    for n, j in enumerate(range(j_end - WINDOW + 1, j_end + 1), 1):
        check(f"d8_{n:02d}", delays[j])
        worst = max(worst, abs(delays[j] - PERIOD))
        check(f"c_{n:02d}", worst)
    check("perr", worst / PERIOD, roundoff(t_ref[-1]) / PERIOD)


def check_voltage_cards(corner, vals, vhi, vlo, j_end, run, historical):
    """Check redundant VCTRL observations before deciding which row 12 rule applies.

    The bench window and the window ending at the stop both start between
    REF edges. Only cycles wholly inside a window must fit its extrema.
    """
    where = corner["corner_id"]

    def allowance(*readings):
        return sum(map(dllbench.scalar_rounding, readings)) + roundoff(*readings)

    def bounds(suffix, end):
        start = end - WINDOW * PERIOD
        low, high = (value(corner, vals, f"vc{op}{suffix}") for op in ("min", "max"))
        if low > high:
            raise ProbeError(f"{where}: vcmin{suffix} exceeds vcmax{suffix}")
        for k in range(1, len(vlo) + 1):
            if start <= edge(k) and edge(k + 1) <= end:
                if low - vlo[k] > allowance(low, vlo[k]):
                    raise ProbeError(f"{where}: vlo_{k:04d}={vlo[k]} below enclosing vcmin{suffix}={low}")
                if vhi[k] - high > allowance(high, vhi[k]):
                    raise ProbeError(f"{where}: vhi_{k:04d}={vhi[k]} above enclosing vcmax{suffix}={high}")
        return low, high

    low, high = bounds("", j_end * PERIOD)
    # Include both straddling cycles when checking the converse. Together
    # these cycles cover the bench interval, but not the capture stop.
    covering = range(j_end - WINDOW, j_end + 1)
    floor, ceiling = min(vlo[k] for k in covering), max(vhi[k] for k in covering)
    if floor - low > allowance(floor, low) or high - ceiling > allowance(ceiling, high):
        raise ProbeError(f"{where}: vcmin or vcmax outside the covering cycle extrema")
    for name, expected, operands in (("rail_lo", low, (low,)), ("rail_hi", corner["supply_v"]["Vdd"] - high, (high,)),
                                     ("vcpp", high - low, (high, low))):
        measured = value(corner, vals, name)
        if abs(measured - expected) > allowance(*operands, measured):
            raise ProbeError(f"{where}: {name} disagrees with vcmin or vcmax")
    return None if historical else bounds("_stop", run)


def windows(t_ref, t_t8, vhi, vlo, disable, reenable):
    """Apply the harness's window rule to ordinal REF/T8 pairs and per-cycle cards."""
    def cycle_stats(j, a, b):
        return b <= disable or a >= reenable, vlo[j], vhi[j]

    arrivals = dict(zip(t_ref, t_t8))
    return dict(predicate_windows(t_ref, arrivals, cycle_stats, PERIOD, TOL))


def first_sustained(win, j_from, j_to):
    """First edge j in [j_from, j_to] from which the predicate holds at every edge up to j_to."""
    found = None
    for j in range(j_to, j_from - 1, -1):
        if j not in win or win[j].qualified_at is None:
            break
        found = j
    return found


def high_spans(start_high, events, stop):
    """(rise, fall) of each interval in which the signal is high, from time 0 to ``stop``."""
    ends = ([(0.0, "rise")] if start_high else []) + events
    return [(t, ends[i + 1][0] if i + 1 < len(ends) else stop) for i, (t, kind) in enumerate(ends) if kind == "rise"]


def has_own_hold(highs, rise, runs, t_from):
    """Whether the predicate held in this acquisition (from ``t_from``), after the last fall of ``LOCK``
    and no later than its rise at ``rise``: what the rise can be answering."""
    since = max([t_from] + [b for _, b in highs if b <= rise])
    return any(start <= rise + roundoff(rise) and last > since for start, last, _ in runs)


def premature_rises(highs, runs, t_from, t_end, stop):
    """Rises of ``LOCK`` from ``t_from`` on that row 12 does not allow: ``LOCK`` = 1 needs the predicate
    to have held within the preceding 128 cycles. A rise on history from before a loss is premature
    too when that history expires before the predicate holds again."""
    gaps = unqualified_highs(highs, runs, LAG * PERIOD, stop)
    return sorted({rise for rise, _, a, _ in gaps
                   if t_from <= rise < t_end and (a == rise or not has_own_hold(highs, rise, runs, t_from))})


def row12_faults(highs, runs, lo, hi, stop, premature=(), graded=None):
    """What row 12 forbids from ``lo`` to ``hi``, apart from the ``premature`` rises and a missed deadline
    of the ``graded`` run (named by its first window), which the verdict states itself.

    The interval rules are the waveform harness's own (``lock_history.check_trace``), over every high
    interval and every qualifying run of the whole capture up to ``stop``, so that the verdict on one
    run hides no other violation. Each one is dated by when it happens, not by the loss or the window
    behind it: ``LOCK`` held past a release deadline may have been raised before the disable."""
    lag, eps, faults = LAG * PERIOD, roundoff(stop), []
    for rise, _, a, b in unqualified_highs(highs, runs, lag, stop):
        a, b = max(a, lo), min(b, hi)
        if a < b and rise not in premature:
            faults.append({"fault": "unqualified high", "from_ns": a * 1e9, "to_ns": b * 1e9})
    for loss, deadline, fall in missed_releases(highs, runs, lag, stop):
        if lo <= deadline < hi and fall > deadline + eps:
            faults.append({"fault": "late release", "loss_ns": loss * 1e9, "deadline_ns": deadline * 1e9,
                           "fall_ns": None if fall == stop else fall * 1e9})
    for start, deadline, end in missed_assertions(highs, runs, lag, stop):
        low = not any(a <= deadline + eps and deadline < b for a, b in highs)
        if low and start != graded and lo <= deadline < hi:
            faults.append({"fault": "missed deadline", "deadline_ns": deadline * 1e9,
                           "window_end_ns": start * 1e9, "held_to_ns": end * 1e9})
        faults += [{"fault": "early release", "fall_ns": b * 1e9, "held_to_ns": end * 1e9}
                   for _, b in highs if deadline < b < end - eps and lo <= b < hi]
    return faults


def fault_text(f):
    if f["fault"] == "high in failing row 8 run":
        return f"`LOCK` high from {f['from_ns']:.3f} to {f['to_ns']:.3f} ns"
    if f["fault"] == "unqualified high":
        return f"`LOCK` high from {f['from_ns']:.3f} to {f['to_ns']:.3f} ns with no qualifying window in the preceding {LAG} cycles"
    if f["fault"] == "late release":
        fall = "never falls" if f["fall_ns"] is None else f"falls at {f['fall_ns']:.3f} ns"
        return f"`LOCK` {fall} after the loss at {f['loss_ns']:.3f} ns, deadline {f['deadline_ns']:.3f} ns"
    if f["fault"] == "missed deadline":
        return (f"`LOCK` low at the {f['deadline_ns']:.3f} ns deadline of the windows that hold from "
                f"{f['window_end_ns']:.3f} to {f['held_to_ns']:.3f} ns")
    return f"`LOCK` falls at {f['fall_ns']:.3f} ns while the predicate holds to {f['held_to_ns']:.3f} ns"


def assertion(start_high, lock_events, t_first, t_end, deadline, stop, runs, t_from=0.0, faults_from=None, run=None):
    """Grade ``LOCK`` against one qualifying window (first edge at ``t_first``, ending at ``t_end``).

    ``lock_events`` is every (time, "rise" | "fall") of the capture, which ends at ``run`` (default
    ``stop``, the end of the graded acquisition), ``start_high`` the level before the first, ``runs`` the
    (first window end, last window end, loss) of every qualifying run and ``t_from`` the start of the
    acquisition (power-up or the re-enable). On time: high at the deadline on a rise that answers a
    completed window, with no other violation of row 12 from ``faults_from`` (default ``t_from``) to
    ``stop``; with one it is "violated", and the margin stays beside it. A rise with no qualifying
    window in the preceding 128 cycles is "premature" (row 12: ``LOCK`` = 1 only if the predicate held
    there), even when ``LOCK`` is high at the deadline. A ``LOCK`` that was already high when the window
    began, or that rose on history from before the loss, shows no assertion at all, so it is "not
    demonstrated", never a pass. A run that stops before the deadline is inconclusive. Every verdict
    carries the other violations as ``row12_faults``."""
    out = {"window_end_ns": t_end * 1e9, "deadline_ns": deadline * 1e9}
    run = stop if run is None else run
    highs = high_spans(start_high, lock_events, run)
    early = premature_rises(highs, runs, t_from, t_end, run)
    faults = row12_faults(highs, runs, t_from if faults_from is None else faults_from, stop, run, early, t_end)
    lock_events = [e for e in lock_events if e[0] <= stop]
    if faults:
        out["row12_faults"] = faults
    if early:
        out["premature_rises_ns"] = [t * 1e9 for t in early]
    if deadline > stop:
        out.update(verdict="inconclusive", why="the run ends before the deadline")
        return out
    level, since = start_high, None
    for t, kind in lock_events:
        if t > deadline + roundoff(deadline):
            break
        level, since = kind == "rise", (t if kind == "rise" else None)
    out["lock_high_at_deadline"] = level
    if level and (since is None or since < t_from):
        out.update(verdict="not demonstrated", lock_rise_ns=None if since is None else since * 1e9,
                   why="LOCK was already high when the window began")
    elif level and early:
        out.update(verdict="premature", lock_rise_ns=early[0] * 1e9,
                   why=f"LOCK rises at {early[0] * 1e9:.3f} ns with no qualifying window to assert on")
    elif level and since < t_first:
        out.update(verdict="not demonstrated", lock_rise_ns=since * 1e9, why="LOCK was already high when the window began")
    elif level and not has_own_hold(highs, since, runs, t_from):
        out.update(verdict="not demonstrated", lock_rise_ns=since * 1e9,
                   why="LOCK rose on history from before the loss, before the predicate held again")
    elif level:
        out.update(verdict="violated" if faults else "on time", lock_rise_ns=since * 1e9, margin_ns=(deadline - since) * 1e9,
                   falls_after_rise=sum(1 for t, kind in lock_events if kind == "fall" and t > since))
    else:
        later = [t for t, kind in lock_events if kind == "rise" and t > deadline]
        if later:
            out.update(verdict="late", lock_rise_ns=later[0] * 1e9, late_by_ns=(later[0] - deadline) * 1e9,
                       falls_after_rise=sum(1 for t, kind in lock_events if kind == "fall" and t > later[0]))
        else:
            out.update(verdict="absent",
                       why=f"LOCK low from the deadline to the end of the run ({(stop - deadline) * 1e9:.1f} ns past it)")
    return out


def loop_corner(corner, req, manifest):
    """Every timing fact of one mixed-loop unit, from its envelope measurements alone."""
    vals = evidence.mvals(corner)
    vdd = corner["supply_v"]["Vdd"]
    run = manifest["run_s"]
    cross = crossing_series(corner, run)
    st = dllbench.state_of(req, corner)
    if st is None:
        raise ProbeError(f"{corner['corner_id']}: the start-state sources match no state of the manifest")
    t_dis, t_re = st["ic"]["vtdis"] * 1e-9, st["ic"]["vtre"] * 1e-9
    vhi = {int(n[4:]): v for n, v in vals.items() if n.startswith("vhi_") and v is not None}
    vlo = {int(n[4:]): v for n, v in vals.items() if n.startswith("vlo_") and v is not None}
    check_coverage(corner["corner_id"], cross, vhi, vlo, t_dis, t_re, run)
    t_ref, t_t8 = cross["t_ref"]["times"], cross["t_t8"]["times"]
    delays = {i + 1: t_t8[i] - t_ref[i] for i in range(len(t_t8))}
    j_end = req["window"]["j_end"]
    check_delay_cards(corner, vals, t_ref, delays, j_end)
    stop_bounds = check_voltage_cards(corner, vals, vhi, vlo, j_end, run, req.get("historical", False))
    disable, reenable = cross["t_en"]["times"]
    win = windows(t_ref, t_t8, vhi, vlo, disable, reenable)
    j_last = max(win)
    sig = {}
    for name, level in LEVEL_OF.items():
        samples = [(START_AT, value(corner, vals, level) > vdd / 2)]
        if name == "t_lock":  # the bench's own LOCK samples, fractions of VDD: its end card and every 16th REF edge
            samples.append((req["lock_end_s"], value(corner, vals, "lock_end") > 0.5))
            samples += [(t_ref[j - 1], value(corner, vals, f"ls_{j}") > 0.5)
                        for j in range(dllbench.SAMPLE_STEP, j_end + 1, dllbench.SAMPLE_STEP)]
        start, evs = history(f"{corner['corner_id']}: {name}", cross[name], samples)
        sig[name] = {"start_high": start, "events": evs}
        sig[name]["end_high"] = level_at(start, cross[name]["times"], run)
    lock_ev = sig["t_lock"]["events"]
    highs = high_spans(sig["t_lock"]["start_high"], lock_ev, run)
    t_to = cross["t_to"]["times"]

    # The first launch after re-enable still has disabled cycles in its history.
    j_re = next(j for j in win if t_ref[j - 1] >= reenable)
    out = {
        "corner": corner["corner_id"], "job_id": corner.get("job_id"), "runtime_s": corner.get("runtime_s"),
        "vdd": vdd, "disable_ns": st["ic"]["vtdis"], "reenable_ns": st["ic"]["vtre"],
        "ref_edges": len(t_ref), "t8_edges": len(t_t8), "last_window_edge": j_last,
    }
    # VCTRL trajectory
    final = sum((vhi[k] + vlo[k]) / 2 for k in range(j_last - WINDOW + 1, j_last + 1)) / WINDOW
    k_re = next(k for k in sorted(vhi) if edge(k + 1) > t_re)
    peak_k = max(range(k_re, min(k_re + 8, j_last)), key=lambda k: vhi[k])
    within = {}
    for band in (0.050, 0.005):
        k_in = j_last
        for k in range(j_last, k_re - 1, -1):
            if max(abs(vhi[k] - final), abs(vlo[k] - final)) > band:
                break
            k_in = k
        within[band] = edge(k_in)
    out["vctrl"] = {
        "before_disable_v": (vhi[k_re - 120] + vlo[k_re - 120]) / 2,
        "at_disable_end_v": (vhi[k_re - 1] + vlo[k_re - 1]) / 2,
        "peak_after_reenable_v": vhi[peak_k], "peak_cycle": peak_k, "peak_below_rail_v": vdd - vhi[peak_k],
        "final_v": final, "final_over_vdd": final / vdd,
        "within_50mV_of_final_ns": within[0.050] * 1e9, "within_5mV_of_final_ns": within[0.005] * 1e9,
        "slew_ns_to_5mV": (within[0.005] - t_re) * 1e9,
        "samples_ns_v": [[round(edge(k) * 1e9, 3), round((vhi[k] + vlo[k]) / 2, 6)]
                         for k in sorted(vhi) if k_re - 2 <= k <= k_re + 120 and (k - k_re) % 4 == 0],
    }
    # As in lock_history.final_predicate, use the worse of two 64-period
    # ripples, not the span of their union. Any observed later T8 counts.
    tail = [delays[i] for i in range(j_last - WINDOW + 1, len(t_t8) + 1)]
    err = max(delay_error(a, b, PERIOD, TOL) for a, b in zip(t_ref[j_last - WINDOW:], t_t8[j_last - WINDOW:]))
    last = range(j_last - WINDOW + 1, j_last + 1)
    low, high = min(vlo[k] for k in last), max(vhi[k] for k in last)
    span = win[j_last].span
    if stop_bounds is not None:
        span = max(span, ripple(*stop_bounds))
        low, high = min(low, stop_bounds[0]), max(high, stop_bounds[1])
    ok = win[j_last].qualified_at is not None and err <= TOL * PERIOD and span < SPAN_LIMIT
    out["final_window"] = {
        "edge": j_last, "predicate": ok, "delay_mean_ps": sum(tail) / len(tail) * 1e12, "delay_min_ps": min(tail) * 1e12,
        "delay_max_ps": max(tail) * 1e12, "worst_err_ps": err * 1e12, "ripple_mv": span * 1e3,
        "clear_low_v": low, "clear_high_v": vdd - high,
    }
    final_window = out["final_window"]
    if stop_bounds is not None:
        final_window.update(launch_ripple_mv=win[j_last].span * 1e3, stop_ripple_mv=ripple(*stop_bounds) * 1e3)
    final_window["rails_clear"] = not dllbench.rail_parked(final_window["clear_low_v"], final_window["clear_high_v"])
    final_window["row8_pass"] = ok and final_window["rails_clear"]
    # Grade the samples on the timestamps `dllbench.py grade` uses, after its own check of them.
    # The exact predicate above keeps the recorded crossings.
    sampled = dict(vals)
    fault = dllbench.normalize_sample_times(sampled, req["period_s"], j_end, dllbench.clock_start_s(st["ic"]))
    if fault:
        raise ProbeError(f"{corner['corner_id']}: {fault}")
    f = dllbench.grade_corner(manifest["profile"], req["period_s"], st, sampled, manifest["tol"], j_end,
                              dllbench.lock_limit(manifest["f0_hz"]))
    sampled_lock = sampled_deadline = None
    if f["lock_time_s"] is not None:
        sampled_lock = f["lock_time_s"] + st["ref_ns"] * 1e-9
        sampled_deadline = dllbench.latency_deadline(req["period_s"], st, f["lock_time_s"])
    out["bench_grade"] = {
        "row8_pass": f["row8_pass"], "perr": vals.get("perr"), "vcpp_mv": None if vals.get("vcpp") is None else vals["vcpp"] * 1e3,
        "d8_64_ps": None if vals.get("d8_64") is None else vals["d8_64"] * 1e12,
        "rail_hi_v": vals.get("rail_hi"), "rail_lo_v": vals.get("rail_lo"), "lock_end": vals.get("lock_end"),
        "lock_end_ok": f["lock_ok"], "lock_time_ns": None if f["lock_time_s"] is None else f["lock_time_s"] * 1e9,
        "lock_time_ok": f["lock_time_ok"], "lock_latency_ok": f["lock_latency_ok"],
        "sampled_lock_at_ns": None if sampled_lock is None else sampled_lock * 1e9,
        "sampled_deadline_ns": None if sampled_deadline is None else sampled_deadline * 1e9,
    }
    if sampled_deadline is not None:
        # the sample the bench graded, chosen by the bench's own rule, at the time the envelope records for it
        j_s, _, ls_s = dllbench.deadline_sample(sampled, j_end, sampled_deadline) or (None, None, None)
        out["bench_grade"].update(sample_edge=j_s, sample_ns=None if j_s is None else vals[f"te_{j_s}"] * 1e9, sample_lock=ls_s)
    # re-enable assertion
    # Keep the first false launch's T8 timestamp as a diagnostic. Only a
    # completed, qualifying window starts the assertion clock.
    re = {"first_edge_after_reenable": j_re, "first_false_edge": j_re,
          "first_false_ns": t_t8[j_re - 1] * 1e9}
    falls = [t for t, kind in lock_ev if kind == "fall" and t >= t_re]
    re["lock_fall_ns"] = falls[0] * 1e9 if falls else None
    j_dis = max(j for j in win if max(t_ref[j], t_t8[j - 1]) <= disable)
    acq = {"last_edge_before_disable": j_dis, "lock_start_high": sig["t_lock"]["start_high"]}
    out["reenable"], out["acquisition"] = re, acq
    out["lock_events_ns"] = [[round(t * 1e9, 4), kind] for t, kind in lock_ev]
    out["still_events_ns"] = [[round(t * 1e9, 4), kind] for t, kind in sig["t_still"]["events"]][:60]
    out["good_events_ns"] = [[round(t * 1e9, 4), kind] for t, kind in sig["t_good"]["events"]][:60]
    out["lock_end_high"] = sig["t_lock"]["end_high"]

    # A failing row-8 run owes no assertion. Its single row-12 requirement
    # covers the whole capture, even a high that straddles the disable.
    if not final_window["row8_pass"]:
        re["qualifying"] = None
        out["row12"] = {
            "verdict": "violated" if highs else "stayed low",
            "row12_faults": [{"fault": "high in failing row 8 run", "from_ns": a * 1e9, "to_ns": b * 1e9}
                             for a, b in highs],
        }
        return out

    runs = qualifying_runs(sorted(win.items()), t_ref, run)
    # Release is due 128 cycles after the last loss before the re-enable. The first
    # launch after it only dates the excursion: lock was already lost by then.
    losses = [loss for start, _, loss in runs if start < t_re]
    re["release_deadline_ns"] = (losses[-1] + LAG * PERIOD) * 1e9 if losses else None
    re["excursion_reference_ns"] = (t_t8[j_re - 1] + LAG * PERIOD) * 1e9
    # A passing final window guarantees a sustained run after re-enable.
    j_q = first_sustained(win, j_re, j_last)
    t_end = win[j_q].qualified_at
    first_any = next(j for j in win if j >= j_re and win[j].qualified_at is not None)
    re["qualifying"] = {"edge": j_q, "first_edge": j_q - WINDOW + 1, "start_ns": t_ref[j_q - WINDOW] * 1e9,
                        "first_true_edge_any": first_any, "worst_err_ps": win[j_q].worst_error * 1e12,
                        "span_mv": win[j_q].span * 1e3}
    re["assertion"] = assertion(sig["t_lock"]["start_high"], lock_ev, t_ref[j_q - WINDOW], t_end,
                                t_end + LAG * PERIOD, run, runs, t_re, t_dis)

    # What gated the count up to LOCK, and when the flags settled for good.
    def last_rise_before(name, limit):
        rises = [t for t, kind in sig[name]["events"] if kind == "rise" and t_re <= t <= limit]
        return rises[-1] if rises else None

    rise_ns = re["assertion"].get("lock_rise_ns")
    if rise_ns is not None and rise_ns * 1e-9 < t_re:
        rise_ns = None  # LOCK never answered the re-enable: nothing of it gated a count
    stop = run if rise_ns is None else rise_ns * 1e-9
    gate = {}
    for name in ("t_s1", "t_s2n", "t_still", "t_good"):
        t = last_rise_before(name, stop)
        gate[name[2:] + "_last_rise_ns"] = None if t is None else t * 1e9
        gate[name[2:] + "_events_after_reenable"] = sum(1 for e in sig[name]["events"] if e[0] >= t_re)
        gate[name[2:] + "_high_at_window_end"] = level_at(sig[name]["start_high"], cross[name]["times"], t_end)
        gate[name[2:] + "_high_at_end"] = sig[name]["end_high"]
    tos = [t for t in t_to if t >= t_re]
    gate["to_rises_after_reenable_ns"] = [t * 1e9 for t in tos[:4]]
    s = gate["still_last_rise_ns"]
    g = gate["good_last_rise_ns"]
    flags = ("s1", "s2n")
    gate["phase_flags_high_at_end"] = gate["s1_high_at_end"] and gate["s2n_high_at_end"]
    # The count above uses rises up to LOCK. Settling requires uninterrupted
    # high through the stop, including any later drop and recovery.
    flag_rises = {n: last_rise_before("t_" + n, run) for n in flags}
    # High at the end with no rise since the re-enable: high ever since.
    steady = [n for n in flags if gate[n + "_high_at_end"] and flag_rises[n] is None]
    if steady:
        gate["flags_high_since_reenable"] = steady
    if gate["phase_flags_high_at_end"] and len(steady) == len(flags):
        # No flag changed, so no delay marks the edge of the phase window.
        gate.update(phase_flags_true_ns=t_re * 1e9, still_after_phase_flags_ns=None if s is None else s - t_re * 1e9)
    elif gate["phase_flags_high_at_end"]:
        # the flags are sampled on REF edge k, which is where T8 edge k-1 arrives
        t_p = max(t * 1e9 for t in flag_rises.values() if t is not None) * 1e-9
        k_p = min(max(int((t_p - EDGE0) / PERIOD) + 1, 2), j_last)
        v_p = (vhi[k_p] + vlo[k_p]) / 2
        gate.update(phase_flags_true_ns=t_p * 1e9, phase_flags_true_edge=k_p - 1,
                    delay_when_flags_true_ps=delays[k_p - 1] * 1e12, delay_one_edge_earlier_ps=delays[k_p - 2] * 1e12,
                    vctrl_at_phase_flags_v=v_p, vctrl_left_to_go_mv=(v_p - final) * 1e3,
                    still_after_phase_flags_ns=None if s is None else s - t_p * 1e9)
    else:
        low = [n for n in flags if not gate[n + "_high_at_end"]]
        last = [t for t, _ in sig["t_" + low[0]]["events"] if t >= t_re][-2:]
        gate.update(phase_flags_true_ns=None, flags_low_at_end=low, last_two_flag_crossings_ns=[t * 1e9 for t in last])
    gate["still_after_window_end_ns"] = None if s is None else s - t_end * 1e9
    gate["still_after_5mV_settle_ns"] = None if s is None else s - within[0.005] * 1e9
    gate["good_to_lock_ns"] = None if g is None or rise_ns is None else rise_ns - g
    gate["sensor_lag_mv"] = [[k, round(edge(k) * 1e9, 3)] + [round(x * 1e3, 4) for x in sensor_taps(vals, k)]
                             for k in range(LAG_STEP, j_last + 1, LAG_STEP)
                             if t_re - 40e-9 <= edge(k) <= t_re + 420e-9 and sensor_taps(vals, k) is not None]
    re["gating"] = gate

    # first acquisition, from power-up to the disable: the same grading
    j_a = first_sustained(win, WINDOW, j_dis)
    if j_a is not None:
        t_end = win[j_a].qualified_at
        acq["qualifying"] = {"edge": j_a, "start_ns": t_ref[j_a - WINDOW] * 1e9}
        acq["assertion"] = assertion(sig["t_lock"]["start_high"], lock_ev, t_ref[j_a - WINDOW], t_end,
                                     t_end + LAG * PERIOD, t_dis, runs, run=run)
        acq["vctrl_first_cycle_v"] = (vhi[1] + vlo[1]) / 2
    else:
        faults = row12_faults(highs, runs, 0.0, t_dis, run)
        if faults:
            acq["row12_faults"] = faults
    return out


def sensor_corner(corner):
    vals = evidence.mvals(corner)
    cross = crossing_series(corner, SENSOR_STOP)
    vdd = corner["supply_v"]["Vdd"]
    out = {"corner": corner["corner_id"], "job_id": corner.get("job_id"), "vdd": vdd, "cases": {}}
    for name, start, slew in SENSOR_CASES:
        # The two samples check the history. The last one precedes the stop by 1 ns.
        samples = [(SLEW_START - 1e-9, value(corner, vals, f"still_{name}_pre") > vdd / 2),
                   (SENSOR_STOP - 1e-9, value(corner, vals, f"still_{name}_end") > vdd / 2)]
        slew_end = None if slew is None else SLEW_START + slew
        still = cross[f"t_still_{name}"]
        initial, evs = history(f"{corner['corner_id']}: t_still_{name}", still, samples)
        before = [e for e in evs if e[0] < SLEW_START]
        after = [e for e in evs if e[0] >= SLEW_START]
        pre_high = before[-1][1] == "rise" if before else initial
        end_high = level_at(initial, still["times"], SENSOR_STOP)
        rec = sustained_rise(after, end_high)
        fact = {
            "from_v": vals[f"vc_{name}_pre"], "to_v": vals[f"vc_{name}_end"],
            "slew_ns": None if slew is None else slew * 1e9, "slew_end_ns": None if slew_end is None else slew_end * 1e9,
            "still_before_slew": "high" if pre_high else "low", "still_at_end": "high" if end_high else "low",
            "settling_events_ns": [[round(t * 1e9, 3), kind] for t, kind in before],
            "events_ns": [[round(t * 1e9, 3), kind] for t, kind in after][:40], "event_count": len(after),
            "lag_pre_mv": vals[f"lag_{name}_pre"] * 1e3, "lag_end_mv": vals[f"lag_{name}_end"] * 1e3,
            "thh_pre_mv": vals[f"thh_{name}_pre"] * 1e3, "thl_pre_mv": vals[f"thl_{name}_pre"] * 1e3,
            "thh_end_mv": vals[f"thh_{name}_end"] * 1e3, "thl_end_mv": vals[f"thl_{name}_end"] * 1e3,
            "observed_after_slew_ns": None if slew_end is None else (SENSOR_STOP - slew_end) * 1e9,
        }
        if slew is None:
            fact["class"] = "control: no drop" if not after and end_high else "control: moved"
        elif not after and end_high and pre_high:
            fact["class"] = "no drop"
        elif rec is None:
            fact["class"] = "no recovery"
            fact["recovery_bound_ns"] = (SENSOR_STOP - slew_end) * 1e9
        else:
            falls = [t for t, kind in after if kind == "fall"]
            fact["class"] = "recovered"
            fact["drop_ns"] = falls[0] * 1e9 if falls else None
            fact["recovery_ns"] = rec * 1e9
            fact["recovery_after_slew_end_ns"] = (rec - slew_end) * 1e9
            g = cross[f"t_good_{name}"]["times"]
            fact["good_last_crossing_ns"] = g[-1] * 1e9 if g else None
        if name in LADDER_CASES:
            fact["lag_ladder_mv"] = [[d, round(vals[f"lag_{name}_p{d:03d}"] * 1e3, 4)] for d in LADDER_NS]
        out["cases"][name] = fact
    return out


def _read(path):
    with open(path, "rb") as fh:
        return fh.read()


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def split_sources(staged, sources):
    """The parts of a staged DUT, cut at line ends so that each hashes to its manifest identity.

    ``staged`` is the archived file ``dllbench.stage_dut`` wrote: the sources one after the other.
    Raises ProbeError when it is not exactly ``sources``."""
    parts, lines, at = [], staged.splitlines(keepends=True), 0
    for src in sources:
        digest, start = hashlib.sha256(), at
        while at < len(lines) and digest.hexdigest() != src["sha256"]:
            digest.update(lines[at])
            at += 1
        if digest.hexdigest() != src["sha256"]:
            raise ProbeError(f"the archived DUT does not contain {src['file']} at the manifest's sha256 {src['sha256']}")
        parts.append(b"".join(lines[start:at]))
    if at != len(lines):
        raise ProbeError("the archived DUT holds more than the sources its manifest names")
    return parts


def check_simulated(name, env, deck, included=()):
    """Raise ProbeError unless ENV records DECK, and the files it includes, as what was simulated.

    The client's closure names the deck and its includes. Each fleet worker records its own closure;
    it localises the include lines of a deck, so only a file without any keeps its hash there.
    klt keeps a null slot in ``fleet[]`` for a shard it lost. That slot records no closure, and the
    shard's units are error corners, which ``check_results`` refuses."""
    sim = env.get("environment") or {}
    want = {_sha(deck)} | {_sha(d) for d in included}
    if sim.get("netlist_sha256") != _sha(deck):
        raise ProbeError(f"{name}: the envelope did not simulate the archived deck")
    if {c.get("sha256") for c in sim.get("netlist_closure") or []} != want:
        raise ProbeError(f"{name}: the envelope's netlist closure is not the archived deck and DUT")
    remote = sim.get("remote") or {}
    for job in filter(None, remote.get("fleet") or [remote]):
        ran = job.get("runner_netlist_closure")
        if ran is not None and not {_sha(d) for d in (included or (deck,))} <= {c.get("sha256") for c in ran}:
            raise ProbeError(f"{name}: fleet job {job.get('job_id')} did not run the archived netlist")


def check_points(name, env, request, expected_units=3):
    """Check the model sections and match each requested PVT point to its result."""
    def point(process, unit):
        return process, sorted(unit["supply_v"].items()), unit["temperature_c"]

    # The envelope reports the process name even when the request loads a
    # different section. Check the selection before trusting or reusing it.
    if request.get("models") != MOS_MODELS:
        raise ProbeError(f"{name}: expected the SG13G2 LV MOS library {MOS_MODELS['lib']}")
    passives = [(p["lib"], p["section"]) for p in gridspec.PASSIVES]
    units = request["corners"]["units"]
    for unit in units:
        if problem := dllbench.process_section_problem(unit["process"], passives):
            raise ProbeError(f"{name}: {problem}")
    want = sorted(point(u["process"]["name"], u) for u in units)
    got = sorted(point(c["process"], c) for c in env.get("corners") or [])
    if len(want) != expected_units or got != want:
        raise ProbeError(f"{name}: the envelope does not hold each of the {expected_units} requested reduced-set corners exactly once")


def check_results(name, env, request, *, expected_units=3):
    """Accept limit misses only when the underlying observations are usable."""
    problems = evidence.basic_problems(name, env, result_status=("fail",))
    if problems:
        raise ProbeError("; ".join(problems))
    for diagnostic in env.get("diagnostics", []):
        if diagnostic.get("severity") not in evidence.NOTICE_SEVERITY:
            raise ProbeError(f"{name}: {diagnostic.get('message')}")
    check_points(name, env, request, expected_units)
    problems = evidence.check_sample_ids(name, env) + evidence.check_measurement_names(name, env)
    if problems:
        raise ProbeError("; ".join(problems))

    cards = {m["name"]: m for m in request["measurements"]}
    failed = 0
    for corner in env["corners"]:
        where = f"{name} {corner['corner_id']}"
        expected = evidence.pvt_id(corner)
        if corner["corner_id"] != expected:
            raise ProbeError(f"{where}: corner ID disagrees with process, supply or temperature (expected {expected})")
        if corner.get("status") not in ("pass", "fail"):
            raise ProbeError(f"{where}: status={corner.get('status')}")
        failures = evidence.engine_failures(corner)
        if failures:
            raise ProbeError(f"{where}: {', '.join(failures)}")
        if {m["name"] for m in corner["measurements"]} != cards.keys():
            raise ProbeError(f"{where}: measurement names disagree with the request")
        missed = False
        for m in corner["measurements"]:
            card = cards[m["name"]]
            if m.get("status") == "fail" and card.get("limits"):
                missed = True
            elif m.get("status") != "pass":
                raise ProbeError(f"{where}: {m['name']} status={m.get('status')}")
            if "crossings" in card:
                if not isinstance(m.get("crossings"), dict):
                    raise ProbeError(f"{where}: missing crossings for {m['name']}")
            elif type(m.get("value")) not in (int, float) or not math.isfinite(m["value"]):
                raise ProbeError(f"{where}: missing or nonfinite value for {m['name']}")
        if missed != (corner["status"] == "fail"):
            raise ProbeError(f"{where}: status disagrees with the measured limits")
        failed += missed
    n = len(env["corners"])
    if (env.get("errored") or env.get("inconclusive") or env.get("corner_count") != n
            or env.get("passed") != n - failed or env.get("failed") != failed
            or env["status"] != ("fail" if failed else "pass")):
        raise ProbeError(f"{name}: result summary disagrees with the completed corners")


def check_identity(out_dir, manifest, env, senv):
    """Raise ProbeError unless both envelopes simulated OUT_DIR's own decks and DUT.

    The result names the DUT from the manifest, so the manifest has to describe the netlists that
    ran. Only files under OUT_DIR are read: the detector in the checkout moves on, an archived run
    does not."""
    loop, sensor = os.path.join(out_dir, "loop"), os.path.join(out_dir, "sensor")
    deck = _read(os.path.join(loop, "decks", f"tb_{LOOP_TAG}.spice"))
    includes = [line.split()[1] for line in deck.decode("utf-8").splitlines() if line.startswith(".include ")]
    if len(includes) != 1:
        raise ProbeError(f"loop/{LOOP_TAG}: the archived deck includes {includes}, expected the staged DUT alone")
    dut = _read(os.path.join(loop, "decks", includes[0]))
    check_simulated(f"loop/{LOOP_TAG}", env, deck, [dut])
    sources = manifest["dut_netlists"]
    detector = [part for part, src in zip(split_sources(dut, sources), sources)
                if os.path.basename(src["file"]) == os.path.basename(DETECTOR)]
    if len(detector) != 1:
        raise ProbeError(f"loop/{LOOP_TAG}: the manifest does not name one {os.path.basename(DETECTOR)}")
    sdeck = _read(os.path.join(sensor, "decks", "slew.spice"))
    check_simulated("sensor/slew", senv, sdeck)
    if not sdeck.startswith(detector[0]):
        raise ProbeError("sensor/slew: the archived deck does not carry the loop's detector")

    def cards(text):
        return [line for line in text.splitlines() if line.strip() and not line.startswith("*")]

    expected = sensor_body(TRACK_SIGNATURE in detector[0].splitlines())
    if cards(sdeck[len(detector[0]):].decode("utf-8")) != cards(expected):
        raise ProbeError("sensor/slew: the archived deck does not carry the stimulus this tool grades")


def sample_time(request, name):
    """Time (s) at which the archived ``find ... at=`` card NAME samples."""
    spice = next(m["spice"] for m in request["measurements"] if m["name"] == name)
    try:
        return float(spice.rpartition(" at=")[2])
    except ValueError:
        raise ProbeError(f"{name}: the archived card does not name its sample time: {spice}") from None


def check_duration(name, env, request, stop, spelled, cards):
    """Raise ProbeError unless REQUEST runs from 0 to STOP (written SPELLED) and every corner got there.

    The grading takes STOP as the end of the capture. The duration is set in the request, outside the
    deck's hash, so the envelope has to show it too: CARDS are the ones that depend on the stop, and
    None stands for an original envelope, which recorded no capture end."""
    analysis = request["analysis"]
    if analysis.get("kind") != "tran" or analysis["args"].split()[1:3] != [spelled, "0"]:
        raise ProbeError(f"{name}: the requested analysis {analysis} does not run from 0 to {spelled}")
    if cards is None:
        return
    have = {m["name"]: m.get("spice") for m in request["measurements"]}
    for m in cards:
        if have.get(m["name"]) != m["spice"]:
            raise ProbeError(f"{name}: {m['name']} does not measure up to the stop; expected {m['spice']}")
    for corner in env["corners"]:
        end = value(corner, evidence.mvals(corner), "capture_end")
        if abs(end - stop) > dllbench.scalar_rounding(stop) + roundoff(stop):
            raise ProbeError(f"{name} {corner['corner_id']}: incomplete capture: capture_end={end}, "
                             f"but the graded stop is {spelled}")


def _load_run(out_dir):
    """Return the manifest, grading parameters and each checked (request, envelope) pair."""
    loop = os.path.join(out_dir, "loop")
    manifest = evidence.load(os.path.join(loop, "manifest.json"))
    request = evidence.load(os.path.join(loop, "requests", f"{LOOP_TAG}.request.json"))
    data = _read(os.path.join(loop, f"{LOOP_TAG}.envelope.json"))
    env = json.loads(data)
    historical = _sha(data) == HISTORICAL_LOOP_SHA256
    req = dict(manifest["requests"][0], lock_end_s=sample_time(request, "lock_end"), historical=historical)
    sdata = _read(os.path.join(out_dir, "sensor", "slew.envelope.json"))
    senv = json.loads(sdata)
    shistorical = _sha(sdata) == HISTORICAL_SENSOR_SHA256
    srequest = evidence.load(os.path.join(out_dir, "sensor", "requests", "slew.request.json"))
    check_results(f"loop/{LOOP_TAG}", env, request)
    check_results("sensor/slew", senv, srequest)
    check_identity(out_dir, manifest, env, senv)
    run = manifest["run_s"]
    check_duration(f"loop/{LOOP_TAG}", env, request, run, fnum(run), None if historical else [*stop_cards(run), end_card()])
    check_duration("sensor/slew", senv, srequest, SENSOR_STOP, _ns(SENSOR_STOP), None if shistorical else [end_card()])
    if historical:
        print("Historical replay only: VCTRL extrema end at 1999.050 ns, 950 ps before the stop.", file=sys.stderr)
    if shistorical:
        print("Historical replay only: the sensor run recorded no capture end; its last samples are at 1799 ns, "
              "1 ns before the requested stop.", file=sys.stderr)
    return manifest, req, (request, env), (srequest, senv)


def _f(x, fmt=".3f"):
    return "-" if x is None else format(x, fmt)


def short(corner_id):
    """mos_tt/Vdd=1.200_vic=...V/27C -> mos_tt/1.200V/27C (the start-state axes are the same in every unit)."""
    parts = corner_id.split("/")
    if len(parts) == 3 and parts[1].startswith("Vdd="):
        return f"{parts[0]}/{parts[1][4:].split('_')[0]}V/{parts[2]}"
    return corner_id


def fault_list(graded):
    return "; ".join(fault_text(f) for f in graded.get("row12_faults", ()))


def failed_row8_text(corner):
    grade = corner["row12"]
    if grade["row12_faults"]:
        return "**ROW 12 VIOLATED** (row 8 failed, whole run): " + fault_list(grade)
    return "row 8 failed, `LOCK` stayed low throughout"


def verdict_text(a, absent=None):
    """The table cell of one graded assertion: its verdict, then whatever else row 12 forbids.
    ``absent`` replaces the reason given for a LOCK that never rose."""
    verdict, faults = a["verdict"], fault_list(a)
    if verdict == "on time":
        return f"on time, {a['margin_ns']:.3f} ns early"
    if verdict == "violated":
        return f"**ROW 12 VIOLATED**: {faults}; the rise for the sustained window is {a['margin_ns']:.3f} ns early"
    if verdict == "late":
        text = f"**LATE by {a['late_by_ns']:.3f} ns**"
    elif verdict == "absent" and absent:
        text = f"**ABSENT** {absent}"
    elif verdict in ("absent", "premature"):
        text = f"**{verdict.upper()}**: {a['why']}"
    else:
        text = f"{verdict}: {a['why']}"
    early = a.get("premature_rises_ns")
    if early and verdict != "premature":
        text += "; also premature at " + ", ".join(f"{t:.3f}" for t in early) + " ns"
    return text + (f"; **also violated**: {faults}" if faults else "")


def flag_rise(gate, name):
    return "high, no rise" if name in gate.get("flags_high_since_reenable", ()) else _f(gate[name + "_last_rise_ns"])


def flag_names(names):
    return ", ".join(f"`{n.replace('s2n', 's2_n')}`" for n in names)


def tables(result):
    result = dict(result, loop=[dict(c, corner=short(c["corner"])) for c in result["loop"]])
    lines = ["### Mixed loop: row 8 on the final 64-cycle window", "",
             "| corner | T8 delay mean / min / max (ps) | ripple (mV) | VCTRL final (V) | clear of VSS / VDD (V) | row 8 |",
             "|---|---|---|---|---|---|"]
    for c in result["loop"]:
        w = c["final_window"]
        lines.append(f"| {c['corner']} | {w['delay_mean_ps']:.2f} / {w['delay_min_ps']:.2f} / {w['delay_max_ps']:.2f} | "
                     f"{w['ripple_mv']:.3f} | {c['vctrl']['final_v']:.4f} | {w['clear_low_v']:.3f} / {w['clear_high_v']:.3f} | "
                     f"{'pass' if w['row8_pass'] else 'FAIL'} |")
    lines += ["", "### Mixed loop: VCTRL after the re-enable", "",
              "| corner | before disable (V) | peak after re-enable (V) | below rail (mV) | within 50 mV of final (ns) | within 5 mV (ns) | final (V) |",
              "|---|---|---|---|---|---|---|"]
    for c in result["loop"]:
        v = c["vctrl"]
        lines.append(f"| {c['corner']} | {v['before_disable_v']:.4f} | {v['peak_after_reenable_v']:.4f} | "
                     f"{v['peak_below_rail_v'] * 1e3:.1f} | {v['within_50mV_of_final_ns']:.2f} | "
                     f"{v['within_5mV_of_final_ns']:.2f} | {v['final_v']:.4f} |")
    lines += ["", "### Mixed loop: assertion after the re-enable (times in ns)", "",
              "| corner | first false window launched after it | `LOCK` fall | first sustained window (edges) | window end | deadline | `LOCK` rise | verdict |",
              "|---|---|---|---|---|---|---|---|"]
    for c in result["loop"]:
        r = c["reenable"]
        q, a = r.get("qualifying"), r.get("assertion")
        if not c["final_window"]["row8_pass"]:
            lines.append(f"| {c['corner']} | {_f(r['first_false_ns'])} | {_f(r['lock_fall_ns'])} | - | - | - | - | "
                         f"{failed_row8_text(c)} |")
            continue
        lines.append(f"| {c['corner']} | {_f(r['first_false_ns'])} | {_f(r['lock_fall_ns'])} | {q['first_edge']}-{q['edge']} | "
                     f"{a['window_end_ns']:.3f} | {a['deadline_ns']:.3f} | {_f(a.get('lock_rise_ns'))} | {verdict_text(a)} |")
    lines += ["", "### Mixed loop: what gated the count (times in ns)", "",
              "| corner | `s1` last rise | `s2_n` last rise | `STILL` last rise | after 5 mV settle | after window end | `good` last rise | first time-outs | `good` to `LOCK` |",
              "|---|---|---|---|---|---|---|---|---|"]
    for c in result["loop"]:
        g = c["reenable"].get("gating")
        if not g:
            continue
        lines.append(f"| {c['corner']} | {flag_rise(g, 's1')} | {flag_rise(g, 's2n')} | {_f(g['still_last_rise_ns'])} | "
                     f"{_f(g['still_after_5mV_settle_ns'])} | {_f(g['still_after_window_end_ns'])} | {_f(g['good_last_rise_ns'])} | "
                     f"{', '.join(f'{t:.3f}' for t in g['to_rises_after_reenable_ns'][:2]) or '-'} | {_f(g['good_to_lock_ns'])} |")
    lines += ["", "### Mixed loop: when the phase flags `s1` and `s2_n` settled after the re-enable (times in ns)", "",
              "| corner | both flags high from | T8 delay then / one edge earlier (ps) | VCTRL then (V) | left to go (mV) | `STILL` returns after | final T8 delay (ps) |",
              "|---|---|---|---|---|---|---|"]
    for c in result["loop"]:
        g = c["reenable"].get("gating") or {}
        final_ps = f"{c['final_window']['delay_mean_ps']:.2f}"
        steady = g.get("flags_high_since_reenable", [])
        note = f" ({flag_names(steady)} high since before the re-enable)" if steady else ""
        if g.get("phase_flags_true_ns") is not None:
            if "phase_flags_true_edge" in g:
                then = (f"{g['delay_when_flags_true_ps']:.2f} / {g['delay_one_edge_earlier_ps']:.2f} | "
                        f"{g['vctrl_at_phase_flags_v']:.4f} | {g['vctrl_left_to_go_mv']:.1f}")
            else:
                then = "- | - | -"
            lines.append(f"| {c['corner']} | {g['phase_flags_true_ns']:.3f}{note} | {then} | "
                         f"{_f(g['still_after_phase_flags_ns'])} | {final_ps} |")
        elif g:
            low = g["flags_low_at_end"]
            n = g[low[0] + "_events_after_reenable"]
            pulse = " to ".join(f"{t:.3f}" for t in g["last_two_flag_crossings_ns"])
            crossed = f"crossed VDD/2 {n} times after the re-enable, last {pulse}" if n else "never crossed VDD/2 after the re-enable"
            lines.append(f"| {c['corner']} | **never**: {flag_names(low)} low at the end; "
                         f"{flag_names(low[:1])} {crossed}{note} | - | - | - | - | {final_ps} |")
    lines += ["", "### Mixed loop: the bench's sampled grade beside the exact one (times in ns)", "",
              "| corner | row 8 | sampled lock at | sampled deadline | graded sample | `LOCK` there | latency | end of run | exact window end | exact deadline |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    word = {True: "pass", False: "FAIL", None: "no evidence"}
    for c in result["loop"]:
        b, a = c["bench_grade"], c["reenable"].get("assertion") or {}
        lines.append(f"| {c['corner']} | {word[b['row8_pass']]} | {_f(b['sampled_lock_at_ns'])} | {_f(b['sampled_deadline_ns'])} | "
                     f"{_f(b.get('sample_ns'))} | {_f(b.get('sample_lock'))} | {word[b['lock_latency_ok']]} | {word[b['lock_end_ok']]} | "
                     f"{_f(a.get('window_end_ns'))} | {_f(a.get('deadline_ns'))} |")
    lines += ["", "### Mixed loop: first acquisition, before the disable (times in ns)", "",
              "| corner | VCTRL at start (V) | `LOCK` starts | first sustained window end | deadline | `LOCK` rise | verdict |", "|---|---|---|---|---|---|---|"]
    for c in result["loop"]:
        q = c["acquisition"]
        a = q.get("assertion")
        if not c["final_window"]["row8_pass"]:
            lines.append(f"| {c['corner']} | - | {'high' if q['lock_start_high'] else 'low'} | - | - | - | "
                         f"{failed_row8_text(c)} |")
            continue
        if not a:
            faults = "; **also violated**: " + fault_list(q) if q.get("row12_faults") else ""
            lines.append(f"| {c['corner']} | - | {'high' if q['lock_start_high'] else 'low'} | none | - | - | no qualifying window{faults} |")
            continue
        lines.append(f"| {c['corner']} | {q['vctrl_first_cycle_v']:.4f} | {'high' if q['lock_start_high'] else 'low'} | "
                     f"{a['window_end_ns']:.3f} | {a['deadline_ns']:.3f} | {_f(a.get('lock_rise_ns'))} | {verdict_text(a, 'to the disable')} |")
    lines += ["", "### Sensor alone: `STILL` after a slew to the lock bias (times in ns)", "",
              "| corner | case | VCTRL from -> to (V) | slew | `STILL` before | drop | sustained recovery | after slew end | observed after slew | class |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for c in result["sensor"]:
        for name, f in c["cases"].items():
            after = f.get("recovery_after_slew_end_ns")
            if f["class"] == "no recovery":
                after_txt = f"> {f['recovery_bound_ns']:.0f}"
            else:
                after_txt = _f(after)
            lines.append(f"| {c['corner']} | `{name}` | {f['from_v']:.4f} -> {f['to_v']:.4f} | {_f(f['slew_ns'], '.0f')} | "
                         f"{f['still_before_slew']} | {_f(f.get('drop_ns'))} | {_f(f.get('recovery_ns'))} | {after_txt} | "
                         f"{_f(f['observed_after_slew_ns'], '.0f')} | {f['class']} |")
    lines += ["", "### Sensor alone: filter lag `vsa - vsb` after the 1 ns slews (mV), and the settled thresholds", "",
              "| corner | case | " + " | ".join(f"+{d}" for d in LADDER_NS) + " | end | `vsah - vsa` / `vsa - vsal` at end |",
              "|---|---|" + "---|" * (len(LADDER_NS) + 2)]
    for c in result["sensor"]:
        for name in LADDER_CASES:
            f = c["cases"][name]
            lines.append(f"| {c['corner']} | `{name}` | " + " | ".join(f"{v:.2f}" for _, v in f["lag_ladder_mv"])
                         + f" | {f['lag_end_mv']:.3f} | {f['thh_end_mv']:.2f} / {f['thl_end_mv']:.2f} |")
    return lines


def evaluate(out_dir, output):
    dst = os.path.join(out_dir, output)
    manifest, req, (_, env), (_, senv) = _load_run(out_dir)
    result = {
        "issue": 557 if "#557" in (manifest.get("dut_note") or "") else 554,
        "note": "SIMULATED, never measured. Mixed model, diagnostic; reduced set, not a spec result.",
        "dut": manifest["dut_netlists"], "period_s": PERIOD, "window_cycles": WINDOW, "lag_cycles": LAG,
        "tol": TOL, "span_limit_v": SPAN_LIMIT,
        "loop": [loop_corner(c, req, manifest) for c in env["corners"]],
        "sensor": [sensor_corner(c) for c in senv["corners"]],
    }
    try:
        with open(dst, "x", encoding="utf-8") as fh:
            json.dump(result, fh, indent=1)
            fh.write("\n")
    except FileExistsError as exc:
        raise ProbeError(f"{dst} exists; results are append-only (pass --output NAME)") from exc
    print("\n".join(tables(result)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("out_dir")
    m.add_argument("--osdi-dir", default=os.environ.get("SG13G2_OSDI_DIR", ""))
    e = sub.add_parser("evaluate")
    e.add_argument("out_dir")
    e.add_argument("--output", default="timings.json")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "make":
            return make(a.out_dir, a.osdi_dir)
        return evaluate(a.out_dir, a.output)
    except (ProbeError, dllbench.BenchError, gridspec.GridError, OSError, KeyError, StopIteration) as exc:
        print(f"assert_probe.py: FAIL -- {exc!r}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
