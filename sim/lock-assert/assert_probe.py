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
  time-out; the maximum and minimum of VCTRL in every input cycle; and the
  sensor's four tap nodes every 16 cycles (filter lag and thresholds).
* ``sensor/`` -- ``vmov_cmp`` alone (five copies, one per stimulus, each loaded
  with the detector's own ``nand3_lv`` + ``inv_lv``): VCTRL held at a rail,
  slewed linearly to the lock bias, then held. Reduced-set corners.

Both are submitted by hand through ``klt sim`` with ``--report-out`` naming
``loop/f100.envelope.json`` and ``sensor/slew.envelope.json`` (README.md).
``evaluate`` reads those two envelopes and the loop manifest, writes
``timings.json`` (or ``--output NAME``, never replacing a file) and prints the
tables of the record.

Predicate, as ``spec/target-spec.md`` "Locked": at REF edge j the 64 edges
j-63 .. j each pair with the T8 edge of the same index within 2 % of T of one
period, and VCTRL moves less than 5 mV peak to peak over input cycles
j-63 .. j (cycle k runs from ideal REF edge k to edge k+1, so it ends where
T8 edge k arrives). The window ends at T8 edge j. Simulated, never measured.
A probe on a mixed model, not a graded spec result.
"""

import argparse
import hashlib
import json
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

F0 = 1e9
PERIOD = 1 / F0
TOL = 0.02
WINDOW = 64
LAG = 128
SPAN_LIMIT = 5e-3
RAIL_MARGIN = 0.05
EDGE0 = 0.05e-9  # the testbench's 100 ps input edge crosses VDD/2 50 ps into the period
LAG_STEP = 16
LOOP_TAG = "f100"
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
    "(vhi_k / vlo_k, cycle k from ideal REF edge k to k+1); the sensor's four tap nodes vsa, vsb, vsah and vsal "
    "every 16 cycles (filter lag vsa-vsb, thresholds vsah-vsa and vsa-vsal). Not a graded spec result. "
    "Submitted --wait-for-capacity 600."
)


def _ns(t):
    return f"{t * 1e9:.6g}n"


def sensor_pwl(start, slew):
    if slew is None:
        return f"PWL(0 {start:g} {_ns(SENSOR_STOP)} {start:g})"
    end = SLEW_START + slew
    return f"PWL(0 {start:g} {_ns(SLEW_START)} {start:g} {_ns(end)} {LOCK_FRAC:g} {_ns(SENSOR_STOP)} {LOCK_FRAC:g})"


def sensor_body():
    lines = [
        "",
        "",
        "* vmov_cmp slew-recovery probe body (issue #554). Not a design.",
        "* Deck = design/netlist/lock_detector.spice (the committed export, for its vmov_cmp, nand3_lv and",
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
            f"X{name} vc_{name} still_{name} vdd 0 vmov_cmp",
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
    return {
        "_comment": [
            "vmov_cmp slew-recovery probe (issue #554): a diagnostic, NOT a graded spec result (the reduced set is",
            "never a recorded result). Deck = design/netlist/lock_detector.spice + the body of decks/slew.spice:",
            "five copies of the committed vmov_cmp, each behind its own VCTRL stimulus (a fraction of the corner's",
            f"VDD): rail held to {_ns(SLEW_START)}, linear slew to {LOCK_FRAC:g} x VDD, held to {_ns(SENSOR_STOP)}. Cases: "
            + "; ".join(f"{n} = {'no slew' if s is None else f'{a:g} -> {LOCK_FRAC:g} in {_ns(s)}'}" for n, a, s in SENSOR_CASES) + ".",
            "Capture = VDD/2 crossings of each STILL and of the `good` it gates; levels, filter lag (vsa-vsb) and the",
            "two thresholds before the slew and at the end; the lag on a ladder after the 1 ns slews.",
            "Submitted --backend batch --wait-for-capacity 600. Simulated, never measured.",
            "Regenerate: python3 -I sim/lock-assert/assert_probe.py make <new dir>",
        ],
        "engine": "ngspice",
        "netlist": "../decks/slew.spice",
        "netlist_source": "schematic",
        "models": {"pdk": "ihp-sg13g2", "lib": "libs.tech/ngspice/models/cornerMOSlv.lib"},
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


def make(out_dir, osdi_dir):
    if os.path.exists(out_dir):
        raise ProbeError(f"{out_dir} exists; results are append-only")
    missing = next((m for m in (os.path.join(osdi_dir, n + ".osdi") for n in OSDI) if not os.path.isfile(m)), None)
    if missing:
        raise ProbeError(f"OSDI model {missing} is missing; set --osdi-dir or SG13G2_OSDI_DIR")
    os.makedirs(out_dir)
    loop = os.path.join(out_dir, "loop")
    dllbench.build(HERE, loop, DUT, F0, TOL, 5.0, osdi_dir, reduced=True)
    req_path = os.path.join(loop, "requests", f"{LOOP_TAG}.request.json")
    req = evidence.load(req_path)
    req["_comment"] = list(req.get("_comment") or []) + [LOOP_COMMENT]
    req["measurements"] += loop_cards(dllbench.run_length(F0))
    sreq = sensor_request(osdi_dir)
    for name, r in ((LOOP_TAG, req), ("slew", sreq)):
        if par_calls(r) > PAR_LIMIT:
            raise ProbeError(f"{name}: {par_calls(r)} par() calls; ngspice aborts a deck above {PAR_LIMIT}")
    gridspec.write_request(req, req_path)
    sensor = os.path.join(out_dir, "sensor")
    os.makedirs(os.path.join(sensor, "decks"))
    with open(DETECTOR, encoding="utf-8") as fh:
        netlist = fh.read()
    with open(os.path.join(sensor, "decks", "slew.spice"), "w", encoding="utf-8") as fh:
        fh.write(netlist + sensor_body())
    gridspec.write_request(sreq, os.path.join(sensor, "requests", "slew.request.json"))
    digest = hashlib.sha256(netlist.encode("utf-8")).hexdigest()
    print(f"assert_probe.py: wrote {loop} and {sensor}")
    print(f"assert_probe.py: detector {os.path.relpath(DETECTOR, ROOT)} sha256 {digest}")
    return 0


# ---- evaluation -----------------------------------------------------------

def level_at(start_high, times, t):
    """Level (bool) at time t of a signal that starts ``start_high`` and toggles at each of ``times``."""
    return start_high ^ (sum(1 for x in times if x <= t) % 2 == 1)


def events(start_high, times):
    """[(time, "rise" | "fall")] of a two-level signal from its start level and crossing times."""
    out, high = [], start_high
    for t in times:
        high = not high
        out.append((t, "rise" if high else "fall"))
    return out


def sustained_rise(evs, stop_high):
    """Time of the last rise after which the signal never falls, or None when it ends low
    or never crossed (``stop_high`` is the level at the end of the record)."""
    if not stop_high or not evs:
        return None
    return evs[-1][0] if evs[-1][1] == "rise" else None


def predicate(delays, vhi, vlo, j):
    """(holds, worst |delay - T|, VCTRL span) of the 64-cycle window ending at edge j (1-based).
    ``delays[j]`` is T8 edge j minus REF edge j; ``vhi[k]`` / ``vlo[k]`` the extremes of VCTRL in cycle k."""
    idx = range(j - WINDOW + 1, j + 1)
    if any(i not in delays or i not in vhi or i not in vlo for i in idx):
        return None, None, None
    err = max(abs(delays[i] - PERIOD) for i in idx)
    span = max(vhi[i] for i in idx) - min(vlo[i] for i in idx)
    return (err <= TOL * PERIOD and span < SPAN_LIMIT), err, span


def windows(delays, vhi, vlo):
    """{j: (holds, err, span)} for every edge with a complete 64-cycle history."""
    out = {}
    for j in range(WINDOW, max(delays, default=0) + 1):
        ok, err, span = predicate(delays, vhi, vlo, j)
        if ok is not None:
            out[j] = (ok, err, span)
    return out


def first_sustained(win, j_from, j_to):
    """First edge j in [j_from, j_to] from which the predicate holds at every edge up to j_to."""
    found = None
    for j in range(j_to, j_from - 1, -1):
        if j not in win or not win[j][0]:
            break
        found = j
    return found


def assertion(start_high, lock_events, t_first, t_end, deadline, stop):
    """Grade ``LOCK`` against one qualifying window (first edge at ``t_first``, ending at ``t_end``).

    ``lock_events`` is every (time, "rise" | "fall") of the run and ``start_high`` the level before
    the first. On time: high at the deadline on a rise that happened inside or after the window. A
    ``LOCK`` that was already high when the window began shows no assertion at all, so it is
    "not demonstrated", never a pass; so is a run that stops before the deadline."""
    out = {"window_end_ns": t_end * 1e9, "deadline_ns": deadline * 1e9}
    if deadline > stop:
        out.update(verdict="inconclusive", why="the run ends before the deadline")
        return out
    level, since = start_high, None
    for t, kind in lock_events:
        if t > deadline:
            break
        level, since = kind == "rise", (t if kind == "rise" else None)
    out["lock_high_at_deadline"] = level
    if level and (since is None or since < t_first):
        out.update(verdict="not demonstrated", lock_rise_ns=None if since is None else since * 1e9,
                   why="LOCK was already high when the window began")
    elif level:
        out.update(verdict="on time", lock_rise_ns=since * 1e9, margin_ns=(deadline - since) * 1e9,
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
    cross = {m["name"]: (m.get("crossings") or {}) for m in corner.get("measurements", []) if "crossings" in m}
    for name, c in cross.items():
        if c.get("truncated"):
            raise ProbeError(f"{corner['corner_id']}: crossing series {name} is truncated")
    vdd = corner["supply_v"]["Vdd"]
    run = manifest["run_s"]
    st = dllbench.state_of(req, corner)
    t_dis, t_re = st["ic"]["vtdis"] * 1e-9, st["ic"]["vtre"] * 1e-9
    t_ref, t_t8 = cross["t_ref"]["times"], cross["t_t8"]["times"]
    delays = {i + 1: t_t8[i] - t_ref[i] for i in range(min(len(t_ref), len(t_t8)))}
    vhi = {int(n[4:]): v for n, v in vals.items() if n.startswith("vhi_") and v is not None}
    vlo = {int(n[4:]): v for n, v in vals.items() if n.startswith("vlo_") and v is not None}
    win = windows(delays, vhi, vlo)
    j_last = max(win)
    sig = {}
    for name, level in LEVEL_OF.items():
        start = vals[level] > vdd / 2
        sig[name] = {"start_high": start, "events": events(start, cross[name]["times"])}
        sig[name]["end_high"] = level_at(start, cross[name]["times"], run)
    lock_ev = sig["t_lock"]["events"]
    t_to = cross["t_to"]["times"]

    # re-enable: the first edge whose window breaks after the re-enable, then the first sustained one
    j_re = next(j for j in sorted(win) if t_ref[j - 1] >= t_re)
    j_break = next((j for j in sorted(win) if j >= j_re and not win[j][0]), None)
    j_q = first_sustained(win, (j_break or j_re) + 1, j_last) if j_break else None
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
    # row 8 on the final window (this tool's cards) beside the bench's own cards
    ok, err, span = win[j_last]
    tail = [delays[i] for i in range(j_last - WINDOW + 1, j_last + 1)]
    out["final_window"] = {
        "edge": j_last, "predicate": ok, "delay_mean_ps": sum(tail) / WINDOW * 1e12, "delay_min_ps": min(tail) * 1e12,
        "delay_max_ps": max(tail) * 1e12, "worst_err_ps": err * 1e12, "ripple_mv": span * 1e3,
        "clear_low_v": min(vlo[k] for k in range(j_last - WINDOW + 1, j_last + 1)),
        "clear_high_v": vdd - max(vhi[k] for k in range(j_last - WINDOW + 1, j_last + 1)),
    }
    out["final_window"]["rails_clear"] = min(out["final_window"]["clear_low_v"], out["final_window"]["clear_high_v"]) > RAIL_MARGIN
    out["final_window"]["row8_pass"] = bool(ok and round(tail[-1] / PERIOD) == 1 and out["final_window"]["rails_clear"])
    f = dllbench.grade_corner(manifest["profile"], req["period_s"], st, vals, manifest["tol"], req["window"]["j_end"],
                              dllbench.lock_limit(manifest["f0_hz"]))
    sampled_lock = None if f["lock_time_s"] is None else f["lock_time_s"] + st["ref_ns"] * 1e-9
    out["bench_grade"] = {
        "row8_pass": f["row8_pass"], "perr": vals.get("perr"), "vcpp_mv": None if vals.get("vcpp") is None else vals["vcpp"] * 1e3,
        "d8_64_ps": None if vals.get("d8_64") is None else vals["d8_64"] * 1e12,
        "rail_hi_v": vals.get("rail_hi"), "rail_lo_v": vals.get("rail_lo"), "lock_end": vals.get("lock_end"),
        "lock_end_ok": f["lock_ok"], "lock_time_ns": None if f["lock_time_s"] is None else f["lock_time_s"] * 1e9,
        "lock_time_ok": f["lock_time_ok"], "lock_latency_ok": f["lock_latency_ok"],
        "sampled_lock_at_ns": None if sampled_lock is None else sampled_lock * 1e9,
        "sampled_deadline_ns": None if sampled_lock is None else (sampled_lock + LAG * PERIOD) * 1e9,
    }
    if sampled_lock is not None:
        deadline_s = sampled_lock + LAG * PERIOD
        j_s = next((j for j in range(dllbench.SAMPLE_STEP, req["window"]["j_end"] + 1, dllbench.SAMPLE_STEP)
                    if vals.get(f"te_{j}") is not None and vals[f"te_{j}"] >= deadline_s), None)
        out["bench_grade"].update(sample_edge=j_s, sample_ns=None if j_s is None else vals[f"te_{j_s}"] * 1e9,
                                  sample_lock=None if j_s is None else vals.get(f"ls_{j_s}"))
    # re-enable assertion
    re = {"first_edge_after_reenable": j_re, "first_false_edge": j_break,
          "first_false_ns": None if j_break is None else t_t8[j_break - 1] * 1e9}
    falls = [t for t, kind in lock_ev if kind == "fall" and t >= t_re]
    re["lock_fall_ns"] = falls[0] * 1e9 if falls else None
    if j_break is not None:
        re["release_deadline_ns"] = (t_t8[j_break - 1] + LAG * PERIOD) * 1e9
    if j_q is None:
        re["qualifying"] = None
    else:
        t_end = t_t8[j_q - 1]
        first_any = next(j for j in sorted(win) if j > j_break and win[j][0])
        re["qualifying"] = {"edge": j_q, "first_edge": j_q - WINDOW + 1, "start_ns": t_ref[j_q - WINDOW] * 1e9,
                            "first_true_edge_any": first_any, "worst_err_ps": win[j_q][1] * 1e12,
                            "span_mv": win[j_q][2] * 1e3}
        re["assertion"] = assertion(sig["t_lock"]["start_high"], lock_ev, t_ref[j_q - WINDOW], t_end, t_end + LAG * PERIOD, run)
        # what gated the count
        def last_rise_before(name, limit):
            rises = [t for t, kind in sig[name]["events"] if kind == "rise" and t_re <= t <= limit]
            return rises[-1] if rises else None
        stop = (re["assertion"].get("lock_rise_ns") or run * 1e9) * 1e-9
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
        flags = [gate["s1_last_rise_ns"], gate["s2n_last_rise_ns"]]
        gate["phase_flags_high_at_end"] = gate["s1_high_at_end"] and gate["s2n_high_at_end"]
        if None not in flags and gate["phase_flags_high_at_end"]:
            # the flags are sampled on REF edge k, which is where T8 edge k-1 arrives
            t_p = max(flags) * 1e-9
            k_p = min(max(int((t_p - EDGE0) / PERIOD) + 1, 2), j_last)
            v_p = (vhi[k_p] + vlo[k_p]) / 2
            gate.update(phase_flags_true_ns=t_p * 1e9, phase_flags_true_edge=k_p - 1,
                        delay_when_flags_true_ps=delays[k_p - 1] * 1e12, delay_one_edge_earlier_ps=delays[k_p - 2] * 1e12,
                        vctrl_at_phase_flags_v=v_p, vctrl_left_to_go_mv=(v_p - final) * 1e3,
                        still_after_phase_flags_ns=None if s is None else s - t_p * 1e9)
        else:
            low = [n for n in ("s1", "s2n") if not gate[n + "_high_at_end"]]
            last = [t for t, _ in sig["t_" + (low[0] if low else "s2n")]["events"]][-2:]
            gate.update(phase_flags_true_ns=None, flags_low_at_end=low, last_two_flag_crossings_ns=[t * 1e9 for t in last])
        gate["still_after_window_end_ns"] = None if s is None else s - t_end * 1e9
        gate["still_after_5mV_settle_ns"] = None if s is None else s - within[0.005] * 1e9
        gate["good_to_lock_ns"] = None if g is None or "lock_rise_ns" not in re["assertion"] else re["assertion"]["lock_rise_ns"] - g
        gate["sensor_lag_mv"] = [[k, round(edge(k) * 1e9, 3)] + [round(x * 1e3, 4) for x in sensor_taps(vals, k)]
                                 for k in range(LAG_STEP, j_last + 1, LAG_STEP)
                                 if t_re - 40e-9 <= edge(k) <= t_re + 420e-9 and sensor_taps(vals, k) is not None]
        re["gating"] = gate
    out["reenable"] = re
    # first acquisition, from power-up to the disable: the same grading
    j_dis = max(j for j in sorted(win) if t_t8[j - 1] <= t_dis)
    j_a = first_sustained(win, WINDOW, j_dis)
    acq = {"last_edge_before_disable": j_dis, "lock_start_high": sig["t_lock"]["start_high"]}
    if j_a is not None:
        t_end = t_t8[j_a - 1]
        acq["qualifying"] = {"edge": j_a, "start_ns": t_ref[j_a - WINDOW] * 1e9}
        acq["assertion"] = assertion(sig["t_lock"]["start_high"], [e for e in lock_ev if e[0] <= t_dis],
                                     t_ref[j_a - WINDOW], t_end, t_end + LAG * PERIOD, t_dis)
        acq["vctrl_first_cycle_v"] = (vhi[1] + vlo[1]) / 2
    out["acquisition"] = acq
    out["lock_events_ns"] = [[round(t * 1e9, 4), kind] for t, kind in lock_ev]
    out["still_events_ns"] = [[round(t * 1e9, 4), kind] for t, kind in sig["t_still"]["events"]][:60]
    out["good_events_ns"] = [[round(t * 1e9, 4), kind] for t, kind in sig["t_good"]["events"]][:60]
    out["lock_end_high"] = sig["t_lock"]["end_high"]
    return out


def sensor_corner(corner):
    vals = evidence.mvals(corner)
    cross = {m["name"]: (m.get("crossings") or {}) for m in corner.get("measurements", []) if "crossings" in m}
    vdd = corner["supply_v"]["Vdd"]
    out = {"corner": corner["corner_id"], "job_id": corner.get("job_id"), "vdd": vdd, "cases": {}}
    for name, start, slew in SENSOR_CASES:
        c = cross[f"t_still_{name}"]
        if c.get("truncated"):
            raise ProbeError(f"{corner['corner_id']}: t_still_{name} is truncated")
        pre_high = vals[f"still_{name}_pre"] > vdd / 2
        end_high = vals[f"still_{name}_end"] > vdd / 2
        slew_end = None if slew is None else SLEW_START + slew
        before = [t for t in c["times"] if t < SLEW_START]
        start_high = pre_high ^ (len(before) % 2 == 1)
        evs = events(start_high, c["times"])
        after = [e for e in evs if e[0] >= SLEW_START]
        rec = sustained_rise(after, end_high)
        fact = {
            "from_v": vals[f"vc_{name}_pre"], "to_v": vals[f"vc_{name}_end"],
            "slew_ns": None if slew is None else slew * 1e9, "slew_end_ns": None if slew_end is None else slew_end * 1e9,
            "still_before_slew": "high" if pre_high else "low", "still_at_end": "high" if end_high else "low",
            "settling_events_ns": [[round(t * 1e9, 3), kind] for t, kind in evs if t < SLEW_START],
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


def _load_run(out_dir):
    loop = os.path.join(out_dir, "loop")
    manifest = evidence.load(os.path.join(loop, "manifest.json"))
    req = manifest["requests"][0]
    env = evidence.load(os.path.join(loop, f"{LOOP_TAG}.envelope.json"))
    senv = evidence.load(os.path.join(out_dir, "sensor", "slew.envelope.json"))
    for name, e in ((f"loop/{LOOP_TAG}", env), ("sensor/slew", senv)):
        if "error" in e:
            raise ProbeError(f"{name}: error envelope: {e['error']}")
        bad = [c["corner_id"] for c in e.get("corners", []) if c.get("status") == "error"]
        if bad:
            raise ProbeError(f"{name}: errored corners {bad}")
        if len(e.get("corners", [])) != 3:
            raise ProbeError(f"{name}: {len(e.get('corners', []))} corners, expected the 3 of the reduced set")
    return manifest, req, env, senv


def _f(x, fmt=".3f"):
    return "-" if x is None else format(x, fmt)


def short(corner_id):
    """mos_tt/Vdd=1.200_vic=...V/27C -> mos_tt/1.200V/27C (the start-state axes are the same in every unit)."""
    parts = corner_id.split("/")
    if len(parts) == 3 and parts[1].startswith("Vdd="):
        return f"{parts[0]}/{parts[1][4:].split('_')[0]}V/{parts[2]}"
    return corner_id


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
              "| corner | first false window | `LOCK` fall | first sustained window (edges) | window end | deadline | `LOCK` rise | verdict |",
              "|---|---|---|---|---|---|---|---|"]
    for c in result["loop"]:
        r = c["reenable"]
        q, a = r.get("qualifying"), r.get("assertion")
        if not q:
            lines.append(f"| {c['corner']} | {_f(r['first_false_ns'])} | {_f(r['lock_fall_ns'])} | none | - | - | - | no qualifying window |")
            continue
        if a["verdict"] == "on time":
            verdict = f"on time, {a['margin_ns']:.3f} ns early"
        elif a["verdict"] == "late":
            verdict = f"**LATE by {a['late_by_ns']:.3f} ns**"
        elif a["verdict"] == "absent":
            verdict = "**ABSENT**: " + a["why"]
        else:
            verdict = a["verdict"] + ": " + a["why"]
        lines.append(f"| {c['corner']} | {_f(r['first_false_ns'])} | {_f(r['lock_fall_ns'])} | {q['first_edge']}-{q['edge']} | "
                     f"{a['window_end_ns']:.3f} | {a['deadline_ns']:.3f} | {_f(a.get('lock_rise_ns'))} | {verdict} |")
    lines += ["", "### Mixed loop: what gated the count (times in ns)", "",
              "| corner | `s1` last rise | `s2_n` last rise | `STILL` last rise | after 5 mV settle | after window end | `good` last rise | first time-outs | `good` to `LOCK` |",
              "|---|---|---|---|---|---|---|---|---|"]
    for c in result["loop"]:
        g = c["reenable"].get("gating")
        if not g:
            continue
        lines.append(f"| {c['corner']} | {_f(g['s1_last_rise_ns'])} | {_f(g['s2n_last_rise_ns'])} | {_f(g['still_last_rise_ns'])} | "
                     f"{_f(g['still_after_5mV_settle_ns'])} | {_f(g['still_after_window_end_ns'])} | {_f(g['good_last_rise_ns'])} | "
                     f"{', '.join(f'{t:.3f}' for t in g['to_rises_after_reenable_ns'][:2]) or '-'} | {_f(g['good_to_lock_ns'])} |")
    lines += ["", "### Mixed loop: when the phase flags `s1` and `s2_n` settled after the re-enable (times in ns)", "",
              "| corner | both flags high from | T8 delay then / one edge earlier (ps) | VCTRL then (V) | left to go (mV) | `STILL` returns after | final T8 delay (ps) |",
              "|---|---|---|---|---|---|---|"]
    for c in result["loop"]:
        g = c["reenable"].get("gating") or {}
        final_ps = f"{c['final_window']['delay_mean_ps']:.2f}"
        if g.get("phase_flags_true_ns") is not None:
            lines.append(f"| {c['corner']} | {g['phase_flags_true_ns']:.3f} | {g['delay_when_flags_true_ps']:.2f} / "
                         f"{g['delay_one_edge_earlier_ps']:.2f} | {g['vctrl_at_phase_flags_v']:.4f} | "
                         f"{g['vctrl_left_to_go_mv']:.1f} | {_f(g['still_after_phase_flags_ns'])} | {final_ps} |")
        elif g:
            n = g["s2n_events_after_reenable"]
            pulse = " to ".join(f"{t:.3f}" for t in g["last_two_flag_crossings_ns"])
            lines.append(f"| {c['corner']} | **never**: `{'`, `'.join(x.replace('s2n', 's2_n') for x in g['flags_low_at_end'])}` low at the end; "
                         f"`s2_n` crossed VDD/2 {n} times after the re-enable, last {pulse} | - | - | - | - | {final_ps} |")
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
        if not a:
            lines.append(f"| {c['corner']} | - | {'high' if q['lock_start_high'] else 'low'} | none | - | - | no qualifying window |")
            continue
        verdict = {"on time": f"on time, {a.get('margin_ns', 0):.3f} ns early", "late": f"**LATE by {a.get('late_by_ns', 0):.3f} ns**",
                   "absent": "**ABSENT** to the disable"}.get(a["verdict"], f"{a['verdict']}: {a.get('why')}")
        lines.append(f"| {c['corner']} | {q['vctrl_first_cycle_v']:.4f} | {'high' if q['lock_start_high'] else 'low'} | "
                     f"{a['window_end_ns']:.3f} | {a['deadline_ns']:.3f} | {_f(a.get('lock_rise_ns'))} | {verdict} |")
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
    if os.path.exists(dst):
        raise ProbeError(f"{dst} exists; results are append-only (pass --output NAME)")
    manifest, req, env, senv = _load_run(out_dir)
    result = {
        "issue": 554, "note": "SIMULATED, never measured. Mixed model, diagnostic; reduced set, not a spec result.",
        "dut": manifest["dut_netlists"], "period_s": PERIOD, "window_cycles": WINDOW, "lag_cycles": LAG,
        "tol": TOL, "span_limit_v": SPAN_LIMIT,
        "loop": [loop_corner(c, req, manifest) for c in env["corners"]],
        "sensor": [sensor_corner(c) for c in senv["corners"]],
    }
    with open(dst, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1)
        fh.write("\n")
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
