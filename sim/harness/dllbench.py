#!/usr/bin/env python3
"""Build and grade the DLL row benches (issue #28).

A bench directory (`sim/<row>/`) holds a `bench.json` naming what it measures;
this module turns it into `klt sim` grid requests through `gridspec.py` (one
request per input frequency; nothing here launches a simulator) and grades the
returned envelopes against `spec/target-spec.md`.

  dllbench.py build BENCH_DIR OUT [--dut sim/dut/dll_top.json] [--f0 HZ] [--tol 0.02] [--reduced-set]
  dllbench.py check OUT                    # structural check of a built bench, no simulator
  dllbench.py units OUT                    # "<units> <per-unit bound in s or ->" of a built bench
  dllbench.py grade BENCH_DIR OUT          # reads the manifest, envelopes and required waveforms in OUT
  dllbench.py rows                         # the spec rows, from spec/target-spec.md

The DUT is a descriptor (sim/dut/dll_top.json: the item-1 netlist behind its
bench wrapper; sim/standin/dut.json: the behavioural stand-in). Besides the
netlist and the subckt it names the extra model sections every corner needs,
the nominal delay law that places start state 4, which rail is the short-delay
end, the per-unit simulator bound, and whether the DUT draws supply current.
`--reduced-set` builds the fast-iteration form: the corners of sim/corners.json
`reduced_set` at the bench's `reduced_freq_scales` (default: f0 only),
from its `reduced_states`, in `corners.units` requests. That form is never a
recorded spec result (0001) and its record says so.

Measurement scheme (all times are of rising edges at Vdd/2 of the corner's own
supply; the deck normalises every measured node by Vdd):
  * The delay cards compare rise j of REF and tap k for 64 consecutive
    cycles ending TAIL_CYCLES before the stop. Extra or missing rises can
    shift these ordinal pairs. Rows 8 and 12 instead trace each REF launch
    through T1..T8 in the solver samples and check through the capture stop.
  * Locked predicate (spec "Locked"): |d_8,n - T| <= tol*T for all 64 cycles
    and the control voltage moves < 5 mV over them.
  * Row 12 in a row-8 run uses the loaded pin's whole-run maximum and, for
    a passing row-8 corner, the solver samples from the first transient point.
  * "profile" selects the extra measurements: `predicate` (rows 2, 8, 12),
    `samples` (row 7: every 16th cycle for the lock time), `phase` (rows 3-5),
    `power` (row 10). The `power` profile grades `pavg` against the column's
    limit only when the DUT descriptor declares `supply_current: true`; on a
    DUT that draws no supply current the value is recorded and the row is
    reported NOT GRADED, never passed vacuously against a 0 mW reading.
Stdlib only. Every number is simulated, never measured.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
ROOT = os.path.dirname(SIM)
sys.path.insert(0, HERE)

import evidence  # noqa: E402
import gridspec  # noqa: E402
import lock_history  # noqa: E402
from lock_history import LOCK_LATENCY_CYCLES, TAIL_CYCLES, VC_PP_MAX, WINDOW  # noqa: E402
from waveform import REF_RISE_OFFSET_S, clock_start_s  # noqa: E402

DEFAULT_DUT = os.path.join(SIM, "dut", "dll_top.json")

# Spec "Locked": a graded run lasts 2 x the column's lock-time limit (row 7).
# Column f0 (Hz) -> lock-time limit (s): 1 GHz target 1 us, 500 MHz fallback 5 us, 2 GHz stretch 1 us.
LOCK_LIMIT = {1e9: 1e-6, 5e8: 5e-6, 2e9: 1e-6}
SAMPLE_STEP = 16
RAIL_MARGIN = 0.05
TAPS = 9  # tap0 .. tap8
AXES = ("vic", "vton", "vtdis", "vtre", "vtclk")
AXIS_NODE = {"vic": "vic", "vton": "ton", "vtdis": "tdis", "vtre": "tre", "vtclk": "tclk"}
NEVER = 100000
# Transient step of the rendered deck: tstep, and the tmax every DUT gets
# unless its descriptor sets `tmax_s` (a transistor-level DUT's step is a
# cost decision, see sim/dut/dll_top.json).
TSTEP_S = 5e-12
TMAX_S = 1e-11
# The batch fleet kills a whole job at this age and every unit of it is lost
# (klt sim docs, "Three budgets, and the fleet's whole-job ceiling"; 2am's
# BATCH_MAX_JOB_SECONDS). klt binds one unit at options.timeout_s + 120 s, so
# a DUT whose unit cannot run inside that is refused at build, not an hour
# into a fleet job. $KLT_BATCH_MAX_JOB_SECONDS is klt's own override of the
# ceiling (batch.max_job_seconds in a request wins over it; neither is used here).
FLEET_JOB_CEILING_S = float(os.environ.get("KLT_BATCH_MAX_JOB_SECONDS") or 3600)

# Row-8 start states (spec "False-lock criterion"). Values for the five swept
# sources; state 4's preset depends on the frequency and the DUT's delay law.
STATES = ("s1_min_rail", "s2_max_rail", "s3_mid", "s4a_half_T", "s4b_one_and_half_T",
          "s5a_power_up", "s5b_enable_while_running", "s5c_reenable", "s5d_clock_late")


class BenchError(ValueError):
    pass


def fnum(x):
    return f"{x:.9g}"


def lock_limit(f0):
    """Row-7 lock-time limit (s) of the column named by f0."""
    for col, limit in LOCK_LIMIT.items():
        if abs(f0 - col) <= 1e-6 * col:
            return limit
    raise BenchError(f"--f0 {f0:g} matches no column ({', '.join(f'{c:g}' for c in LOCK_LIMIT)} Hz)")


def run_length(f0):
    """Run length (s) of the column named by f0: 2 x its lock-time limit."""
    return 2 * lock_limit(f0)


def window_end(period, run, tclk_s=0.0):
    """Last edge index of the 64-cycle window, ending with the run. Edge indices
    count the input's rising edges, so a clock that starts at `tclk_s` has
    only (run - tclk_s) / period of them."""
    return int((run - tclk_s) / period) - TAIL_CYCLES


def delay_law_points(dut):
    """The DUT's nominal tap-N delay law as [(vc/Vdd, delay in s)], ascending in vc.

    `min_s` + `span_s` is the linear law (delay rises with vc); `points` is a
    measured table, in either order."""
    law = dut["delay_law"]
    if "points" in law:
        return sorted((float(x), float(d)) for x, d in law["points"])
    return [(0.0, law["min_s"]), (1.0, law["min_s"] + law["span_s"])]


def vc_at_min_delay(dut):
    """vc/Vdd of the law's short-delay end: 0 for a law that rises with vc,
    the high rail for a DUT whose control voltage is inverted (dll_top)."""
    return min(delay_law_points(dut), key=lambda p: p[1])[0]


def vc_for_delay(dut, period, mult):
    """vc/Vdd at which the DUT's nominal tap-N delay is mult*T, interpolated
    on its delay law; a delay outside the law's range is clipped to the law's
    nearest end, so a harmonic boundary the DUT cannot reach starts at a rail
    or at the edge of its delay range instead."""
    target = mult * period
    pts = delay_law_points(dut)
    delays = [d for _, d in pts]
    if min(delays) <= target <= max(delays):
        for (x0, d0), (x1, d1) in zip(pts, pts[1:]):
            if min(d0, d1) <= target <= max(d0, d1) and d0 != d1:
                return x0 + (target - d0) * (x1 - x0) / (d1 - d0)
    return min(pts, key=lambda p: abs(p[1] - target))[0]


def state_axes(name, period, dut):
    """The five start-state source values for a named row-8 start state."""
    base = {"vic": -1.0, "vton": -1.0, "vtdis": NEVER, "vtre": NEVER, "vtclk": -1.0}
    short = vc_at_min_delay(dut)
    over = {
        "s1_min_rail": {"vic": short},
        "s2_max_rail": {"vic": 1.0 - short},
        "s3_mid": {"vic": 0.5},
        "s4a_half_T": {"vic": vc_for_delay(dut, period, 0.5)},
        "s4b_one_and_half_T": {"vic": vc_for_delay(dut, period, 1.5)},
        "s5a_power_up": {},
        "s5b_enable_while_running": {"vton": 200.0},
        "s5c_reenable": {"vtdis": 800.0, "vtre": 900.0},
        "s5d_clock_late": {"vtclk": 200.0},
    }
    if name not in over:
        raise BenchError(f"unknown start state {name!r}; known: {', '.join(STATES)}")
    base.update(over[name])
    return base


def enable_ref_ns(axes):
    """Reference time for lock time: the later of enable assertion and the first
    input edge; the re-enable time when the state re-enables."""
    if axes["vtre"] < NEVER:
        return axes["vtre"]
    return max(axes["vton"], axes["vtclk"], 0.0)


# ---- measurements ---------------------------------------------------------

def meas(name, spice, unit, optional=False, **limits):
    """One `.meas` card. `optional` marks a figure whose absence is data, not a
    simulator failure: an edge-triggered card on a tap that has no edge in its
    window (a delay line parked where it produces none) reports `absent` and
    the corner grades from its other measurements."""
    m = {"name": name, "spice": f".meas tran {name} {spice}", "unit": unit}
    if optional:
        m["optional"] = True
    if limits:
        m["limits"] = limits
    return m


def delay_window(k, j0):
    """Tap k's WINDOW delay cards in cycle order: card n (from 1) pairs rise
    j0 + n - 1 of REF with the same rise of the tap. The predicate set (tap 8)
    and the phase set (taps 0-7) both take their cards from here, so the
    feedback tap and the intermediate taps are always measured on the same
    cycles."""
    out = []
    for n in range(1, WINDOW + 1):
        j = j0 + n - 1
        out.append(meas(f"d{k}_{n:02d}", f"trig v(inn) val=0.5 rise={j} targ v(tn{k}) val=0.5 rise={j}", "s", optional=True))
    return out


def predicate_measurements(period, tol, t0, t1, j0):
    out = delay_window(8, j0)
    out.append(meas("c_01", f"param='abs(d8_01-{fnum(period)})'", "s", optional=True))
    for n in range(2, WINDOW + 1):
        out.append(meas(f"c_{n:02d}", f"param='max(c_{n-1:02d},abs(d8_{n:02d}-{fnum(period)}))'", "s", optional=True))
    out.append(meas("perr", f"param='c_{WINDOW:02d}/{fnum(period)}'", "", max=tol, optional=True))
    out.append(meas("vcmax", f"max v(vc) from={fnum(t0)} to={fnum(t1)}", "V"))
    out.append(meas("vcmin", f"min v(vc) from={fnum(t0)} to={fnum(t1)}", "V"))
    out.append(meas("vcpp", "param='vcmax-vcmin'", "V", max=VC_PP_MAX))
    out.append(meas("rail_hi", f"min v(vrh) from={fnum(t0)} to={fnum(t1)}", "V", min=RAIL_MARGIN))
    out.append(meas("rail_lo", f"min v(vc) from={fnum(t0)} to={fnum(t1)}", "V", min=RAIL_MARGIN))
    out.append(meas("lock_end", f"find v(lockn) at={fnum(t1)}", ""))
    return out


def sample_measurements(j_end):
    out = []
    for j in range(SAMPLE_STEP, j_end + 1, SAMPLE_STEP):
        out.append(meas(f"te_{j}", f"when v(inn)=0.5 rise={j}", "s"))
        out.append(meas(f"ds_{j}", f"trig v(inn) val=0.5 rise={j} targ v(tn8) val=0.5 rise={j}", "s", optional=True))
        out.append(meas(f"ls_{j}", f"find v(lockn) when v(inn)=0.5 rise={j}", ""))
    return out


def phase_measurements(period, tol, j0):
    out = []
    for k in range(TAPS - 1):  # tap8 is already in the predicate set
        out += delay_window(k, j0)
    for k in range(TAPS):
        terms = "+".join(f"d{k}_{n:02d}" for n in range(1, WINDOW + 1))
        out.append(meas(f"s{k}", f"param='({terms})/{WINDOW}'", "s", optional=True))
    for k in range(TAPS - 1):
        out.append(meas(f"sp{k}", f"param='s{k+1}-s{k}'", "s", optional=True))
        out.append(meas(f"sperr{k}", f"param='abs(sp{k}-{fnum(period/8)})/{fnum(period)}'", "", max=tol, optional=True))
    out.append(meas("sterr", f"param='abs(s8-{fnum(period)})/{fnum(period)}'", "", max=tol, optional=True))
    return out


def power_measurements(pmax_mw, t0, t1, supply_current):
    """Row-10 average supply power. The limit is attached only when the DUT
    descriptor declares `supply_current: true`. On a DUT that draws no supply
    current (the stand-in) the deck's v(pw) is identically zero, so grading it
    against a max would pass vacuously: record the value, grade nothing."""
    limits = {"max": pmax_mw} if supply_current else {}
    return [meas("pavg", f"avg v(pw) from={fnum(t0)} to={fnum(t1)}", "mW", **limits)]


def evidence_measurements():
    out = [meas("ic_seen", "find v(icseen) at=50p", "")]
    for a in AXES[1:]:
        out.append(meas(f"{a}_seen", f"find v({AXIS_NODE[a]}) at=50p", ""))
    out.append(meas("tclk_edge", "when v(inn)=0.5 rise=1", "s"))
    return out


def measurements(profile, period, tol, pmax_mw, run, supply_current, tclk_s=0.0, *, history=False):
    j_end = window_end(period, run, tclk_s)
    j0 = j_end - WINDOW + 1
    # Only the ordinal delay cards need room for the last T8 crossing
    # when the trace supplies launch attribution through the stop.
    t0 = run - WINDOW * period if history else tclk_s + (j0 - 1) * period
    t1 = run if history else tclk_s + j_end * period
    out = predicate_measurements(period, tol, t0, t1, j0)
    if profile == "samples":
        out += sample_measurements(j_end)
    elif profile == "phase":
        out += phase_measurements(period, tol, j0)
    elif profile == "power":
        out += power_measurements(pmax_mw, t0, t1, supply_current)
    elif profile != "predicate":
        raise BenchError(f"unknown profile {profile!r}")
    return out + evidence_measurements()


# ---- build ----------------------------------------------------------------

def render_deck(template, period, dut, include_rel):
    sub = {
        "PERIOD_NS": fnum(period * 1e9),
        "HALF_NS": fnum(period * 1e9 / 2),
        "DUT_NAME": dut["name"],
        "DUT_NOTE": "STAND-IN, not the item-1 netlist" if dut.get("stand_in") else "item-1 netlist",
        "DUT_INCLUDE": f".include {include_rel}",
        "DUT_SUBCKT": dut["subckt"],
    }
    text = template
    for k, v in sub.items():
        text = text.replace(f"@{k}@", v)
    left = re.findall(r"@[A-Z_]+@", text)
    if left:
        raise BenchError(f"unfilled deck placeholders: {sorted(set(left))}")
    return text


BENCH_COMMENT = (
    "DLL row bench base request (issue #28), written by sim/harness/dllbench.py.",
    "Limits are the spec's target-column pass windows; a stand-in DUT result is a result about the stand-in only. Simulated, never measured.",
)


def base_request(deck_rel, cards, comment, run, osdi_dir="@OSDI_DIR@", timeout_s=None, tmax=TMAX_S, *,
                 netlist_source="schematic"):
    """A DLL transient base request. The caller supplies the final measurement
    cards and request comments; the transient options, model preload, timeout
    and batch split are set here."""
    req = {
        "_comment": comment,
        "engine": "ngspice",
        "netlist": deck_rel,
        "netlist_source": netlist_source,
        "models": {"pdk": "ihp-sg13g2", "lib": "libs.tech/ngspice/models/cornerMOSlv.lib"},
        "analysis": {"kind": "tran", "args": f"{fnum(TSTEP_S)} {fnum(run)} 0 {fnum(tmax)}"},
        "measurements": cards,
        "options": {
            "osdi_preload": [f"{osdi_dir}/{m}" for m in ("psp103.osdi", "psp103_nqs.osdi", "r3_cmc.osdi", "mosvar.osdi")],
            "stage_model_inputs": True,
            "keep_artifacts": True,
        },
    }
    if timeout_s is not None:
        # The DUT's per-unit simulator bound (klt options.timeout_s). A
        # transistor-level DUT runs minutes per unit where the stand-in runs
        # seconds, and klt's default (120 s) would kill every unit of it.
        req["options"]["timeout_s"] = timeout_s
        # ... which no longer fits the batch fleet's whole-job ceiling as one
        # job, so the client splits the grid into jobs that do (klt sim docs,
        # "Three budgets, and the fleet's whole-job ceiling").
        req["batch"] = {"job_ceiling_check": "split"}
    return req


def dut_files(dut, dut_dir):
    """The DUT's netlist files, absolute, in staging order."""
    net = dut["netlist"]
    names = [net] if isinstance(net, str) else list(net)
    if not names:
        raise BenchError(f"DUT {dut['name']!r} names no netlist")
    return [os.path.join(dut_dir, n) for n in names]


def stage_dut(dut, dut_dir, out):
    """Stage the DUT under OUT/decks/dut and return its filename and ordered
    {file, sha256} entries, each computed from the bytes copied for that source.

    One file is copied under its own name. A list is concatenated, in order,
    into <name>.spice: the item-1 netlist first, then the bench wrapper that
    gives it the testbench's port contract, so a built request set carries the
    exact netlist it ran against."""
    files = dut_files(dut, dut_dir)
    staged = os.path.basename(files[0]) if len(files) == 1 else f"{dut['name']}.spice"
    root = os.path.realpath(ROOT)
    netlists = []
    with open(os.path.join(out, "decks", "dut", staged), "wb") as dst:
        for path in files:
            # realpath, not abspath: collapsing ".." after a symlink names another file.
            real = os.path.realpath(path)
            rel = os.path.relpath(real, root)
            if rel.startswith(".."):
                rel = real  # a source outside the repo
            digest = hashlib.sha256()
            with open(path, "rb") as src:
                while chunk := src.read(64 * 1024):
                    dst.write(chunk)
                    digest.update(chunk)
            netlists.append({"file": rel.replace(os.sep, "/"), "sha256": digest.hexdigest()})
    return staged, netlists


def reduced_units(reduced_corners, axes, sections):
    """`corners.units` of a reduced-set build: every corner of the validated
    reduced set (`gridspec.load_reduced_set(...)["units"]`, which build reads
    once so the manifest's count and every request group share one grid)
    crossed with the start states, each unit carrying the passive model
    sections the DUT needs beside its MOS section (the units form, because a
    start-state axis cannot cross `units` as supply rows)."""
    units = []
    for corner in reduced_corners:
        for a in axes:
            units.append({
                "process": gridspec.process_bundle(corner["process"], sections),
                "temperature_c": corner["temperature_c"],
                "supply_v": dict(corner["supply_v"], **{k: a[k] for k in AXES}),
            })
    return units


def mc_requests(base, mc, axes, sections):
    """[(tag, request)] for a Monte Carlo bench: per corner of `mc["corners"]`
    ({"tag", "process", "temperature_c", "Vdd"}), the mismatch request and its
    negative control. The mismatch section is `<process>_mismatch`. No control
    is built when `mc["control"]` is false."""
    out = []
    ic = {a: [row[a] for row in axes] for a in AXES}
    block = {k: mc[k] for k in ("n", "seed", "vary", "seed_scope") if k in mc}
    for c in mc["corners"]:
        grid = {"process": [c["process"] + "_mismatch"], "temperature_c": [c["temperature_c"]],
                "supply_v": {"Vdd": [c["Vdd"]]}}
        req = gridspec.build_request(base, grid, ic, mc=block, sections=sections or None)
        out.append((c["tag"], req))
        if mc.get("control", True):
            quiet = [gridspec.process_bundle(c["process"], sections)]
            ctl = gridspec.negative_control(req, quiet)
            if mc.get("control_n"):
                ctl["monte_carlo"]["n"] = mc["control_n"]
            out.append((c["tag"] + "_ctl", ctl))
    return out


def mc_config(mc, override):
    """The bench's `mc` block under a runner's overrides (`n`, `corners` as a
    list of tags, `control`): the corner set and the draw count are the
    runner's choice within the fleet budget (issue #173), and the manifest
    records the block that was built."""
    if not override:
        return mc
    if not mc:
        raise BenchError(f"mc overrides {sorted(override)} on a bench without an mc block")
    mc = dict(mc)
    tags = override.get("corners")
    if tags is not None:
        known = [c["tag"] for c in mc["corners"]]
        unknown = [t for t in tags if t not in known]
        if unknown or not tags:
            raise BenchError(f"mc corners {','.join(tags) or '(none)'}: the bench names {', '.join(known)}")
        mc["corners"] = [c for c in mc["corners"] if c["tag"] in tags]
    mc.update({k: v for k, v in override.items() if k != "corners"})
    if not mc.get("control", True):
        mc.pop("control_n", None)
    return mc


def build(bench_dir, out, dut_path, f0, tol, pmax_mw, osdi_dir, corners=None, reduced=False, mc=None, *,
          save_vectors=None):
    run = run_length(f0)
    cfg = evidence.load(os.path.join(bench_dir, "bench.json"))
    mc = mc_config(cfg.get("mc"), mc)
    dut = evidence.load(dut_path)
    dut_dir = os.path.dirname(os.path.abspath(dut_path))
    with open(os.path.join(HERE, "dll_tb.spice.in"), encoding="utf-8") as fh:
        template = fh.read()
    if os.path.exists(out):
        raise BenchError(f"{out} exists; results are append-only")
    for sub in ("decks/dut", "base", "requests"):
        os.makedirs(os.path.join(out, sub))
    staged, netlists = stage_dut(dut, dut_dir, out)
    corner_path = corners or os.path.join(SIM, "corners.json")
    sections = list(dut.get("sections") or [])
    states = list(STATES) if cfg["start_states"] == "all" else list(cfg["start_states"])
    scales = list(cfg["freq_scales"])
    if reduced:
        wanted = cfg.get("reduced_freq_scales")
        if wanted is None:
            scales = [s for s in scales if abs(s - 1.0) < 1e-9]
        elif set(wanted).issubset(scales):
            scales = [s for s in scales if s in wanted]
        else:
            raise BenchError(f"{bench_dir}: reduced_freq_scales must select from freq_scales {scales}")
        states = list(cfg.get("reduced_states") or states[:1])
    if not scales:
        raise BenchError(f"{bench_dir}: no frequencies selected")
    unknown = [s for s in states if s not in STATES]
    if unknown:
        raise BenchError(f"{bench_dir}: unknown start states {unknown}")
    corner_set = gridspec.load_corners(corner_path)
    if reduced:
        # Read once: the manifest's count and every request group below (row 8
        # emits a second group for the late-clock start) come from this one
        # validated list, so they cannot disagree (issue #499).
        reduced_corners = gridspec.load_reduced_set(corner_path)["units"]
        n_corners = len(reduced_corners)
    else:
        # load_corners has already refused supply axes of unequal length
        n_corners = (len(corner_set["process"]) * len(corner_set["temperature_c"])
                     * len(next(iter(corner_set["supply_v"].values()))))
    supply_current = bool(dut.get("supply_current"))
    timeout_s = dut.get("timeout_s")
    tmax = dut.get("tmax_s", TMAX_S)
    if timeout_s is not None:
        # The descriptor's timeout_s is the bound for a run of `timeout_run_s`
        # (default: the 1 GHz column's 2 us). A longer transient costs
        # proportionally more simulator time, so the bound scales with the
        # run, and a column whose scaled bound cannot run one unit inside the
        # fleet's job ceiling is refused here, before any submit.
        ref_run = dut.get("timeout_run_s", run_length(1e9))
        timeout_s = timeout_s * max(1.0, run / ref_run)
        if timeout_s + 120 > FLEET_JOB_CEILING_S:
            raise BenchError(f"DUT {dut['name']!r}: a {run:.6g} s run needs a per-unit bound of {timeout_s:.0f} s "
                             f"(timeout_s scaled from its {ref_run:.6g} s basis), which cannot run one unit inside the "
                             f"fleet's {FLEET_JOB_CEILING_S:.0f} s job ceiling; this column is unsupported on this DUT")
    manifest = {"bench": cfg["bench"], "rows": cfg["rows"], "profile": cfg["profile"], "f0_hz": f0, "run_s": run,
                "tol": tol, "dut": dut["name"], "stand_in": bool(dut.get("stand_in")),
                "supply_current": supply_current, "corners_per_state": n_corners, "reduced_set": reduced,
                "sections": sections, "timeout_s": timeout_s, "tmax_s": tmax, "dut_note": dut.get("note"),
                "dut_netlists": netlists, "dut_extracted_from": dut.get("extracted_from"),
                "requests": []}
    for scale in scales:
        freq = f0 * scale
        period = 1.0 / freq
        tag = f"f{int(round(scale * 100)):03d}"
        deck_rel = f"decks/tb_{tag}.spice"
        with open(os.path.join(out, deck_rel), "w", encoding="utf-8") as fh:
            fh.write(render_deck(template, period, dut, f"dut/{staged}"))
        # Two start states can ask for the same preset on a DUT whose delay
        # range does not reach a harmonic boundary (dll_top at 1 GHz: 0.5 T is
        # below its minimum delay, so state 4a is the minimum-delay rail of
        # state 1). That preset is run once and the manifest names the alias.
        kept, seen, aliases = [], {}, {}
        for s in states:
            a = state_axes(s, period, dut)
            key = tuple(a[x] for x in AXES)
            if key in seen:
                aliases[s] = seen[key]
            else:
                seen[key] = s
                kept.append((s, a))
        # The measurement cards are shared by every state of a request, and
        # their edge indices and voltage windows count from the input clock's
        # first edge, so states that start the clock at different times (5d)
        # are separate requests, each windowed on its own clock.
        groups = {}
        for s, a in kept:
            groups.setdefault(clock_start_s(a), []).append((s, a))
        for tclk_s, members in groups.items():
            rtag = tag if tclk_s == 0 else f"{tag}c{int(round(tclk_s * 1e9))}"
            axes = [a for _, a in members]
            history = 8 in cfg["rows"] and 12 in cfg["rows"]
            cards = measurements(cfg["profile"], period, tol, pmax_mw, run, supply_current, tclk_s, history=history)
            capture = list(save_vectors or [])
            if history:
                # Keep ordinal perr as a diagnostic only. Startup can shift the
                # T8 edge count even on a subsequently locked delay line.
                next(m for m in cards if m["name"] == "perr").pop("limits")
                cards.append(meas("lock_peak", f"max v(lockn) from=0 to={fnum(run)}", ""))
                capture.extend(v for v in lock_history.VECTORS if v not in capture)
            base = base_request(f"../{deck_rel}", cards, list(BENCH_COMMENT), run, osdi_dir, timeout_s, tmax,
                                netlist_source=dut.get("netlist_source", "schematic"))
            base_path = os.path.join(out, "base", f"{rtag}.base.request.json")
            if capture or save_vectors is not None:
                base["options"].update(waveforms=True, save_vectors=capture)
            gridspec.write_request(base, base_path)
            if mc:
                # Monte Carlo bench (issue #173): one request per named corner, each
                # drawing the mismatch section of that corner's process, plus its
                # deterministic negative control (the non-mismatch section). Pass/fail
                # limits are dropped: this bench reports sigma, it grades nothing.
                for m in base["measurements"]:
                    m.pop("limits", None)
                mc_reqs = mc_requests(base, mc, axes, sections)
                for ctag, creq in mc_reqs:
                    cpath = os.path.join(out, "requests", f"{rtag}_{ctag}.request.json")
                    gridspec.write_request(gridspec.rebase_netlist(creq, os.path.dirname(base_path), cpath), cpath)
                    manifest["requests"].append({
                        "tag": f"{rtag}_{ctag}", "freq_hz": freq, "period_s": period, "clock_start_s": tclk_s,
                        "mc": mc, "control": ctag.endswith("_ctl"),
                        "window": {"j_end": window_end(period, run, tclk_s), "samples": False},
                        "states": [{"name": s, "ic": a, "ref_ns": enable_ref_ns(a)} for s, a in members],
                        "state_aliases": aliases,
                    })
                continue
            if reduced:
                req = gridspec.build_request(base, {"units": reduced_units(reduced_corners, axes, sections)})
            else:
                req = gridspec.build_request(base, corner_set, {a: [row[a] for row in axes] for a in AXES},
                                             sections=sections or None)
            req_path = os.path.join(out, "requests", f"{rtag}.request.json")
            gridspec.write_request(gridspec.rebase_netlist(req, os.path.dirname(base_path), req_path), req_path)
            manifest["requests"].append({
                "tag": rtag, "freq_hz": freq, "period_s": period, "clock_start_s": tclk_s,
                "window": {"j_end": window_end(period, run, tclk_s), "samples": cfg["profile"] == "samples"},
                "states": [{"name": s, "ic": a, "ref_ns": enable_ref_ns(a)} for s, a in members],
                "state_aliases": aliases,
            })
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")


# ---- grading --------------------------------------------------------------

def rows_graded(manifest):
    """Whether this bench's rows can be graded on the DUT the manifest names.
    The row-10 power bench cannot be: on a DUT that does not declare
    `supply_current: true`, the deck's v(pw) is identically zero, `pavg`
    carries no limit (see power_measurements) and no verdict on the row is
    available from the run."""
    return manifest["profile"] != "power" or bool(manifest.get("supply_current"))


def state_of(manifest_req, corner):
    sv = corner.get("supply_v") or {}
    for st in manifest_req["states"]:
        if all(abs(sv.get(a, math.nan) - st["ic"][a]) < 1e-6 for a in AXES):
            return st
    return None


def finite_value(vals, name):
    """The value, or None unless it is a finite number. `grade` reports a value that
    is present but unusable as a fault: read as absent, it could move a deadline
    or select the rule for a failing row 8."""
    value = vals.get(name)
    return value if type(value) in (int, float) and math.isfinite(value) else None


def scalar_rounding(value):
    """Half the last place of an ngspice scalar printed to six significant digits."""
    return 0.5 * 10 ** (math.floor(math.log10(abs(value))) - 5) if value else 0.0


def rail_parked(*margins):
    """Does any observed distance fail the strict rail clearance? Use both
    margins for roundoff because the high-side one comes from VDD - VCTRL."""
    return lock_history.snap(min(margins), RAIL_MARGIN, lock_history.roundoff(*margins)) <= RAIL_MARGIN


def delay_in_range(delay, period, tol):
    """The delay cards report a difference directly, without a launch time."""
    return lock_history.delay_error(0.0, delay, period, tol) <= tol * period


def lock_time(period, st, vals, tol, j_end):
    """First sampled time at which the predicate holds and keeps holding to the
    end, counted from the later of enable and the first input edge. Resolution
    is SAMPLE_STEP cycles. None when it never settles."""
    ref = st["ref_ns"] * 1e-9
    tail = None
    for j in reversed(range(SAMPLE_STEP, j_end + 1, SAMPLE_STEP)):
        te, ds = finite_value(vals, f"te_{j}"), finite_value(vals, f"ds_{j}")
        if te is None or ds is None or not delay_in_range(ds, period, tol):
            break
        if te >= ref:
            tail = te
    perr = finite_value(vals, "perr")
    if tail is None or perr is None or perr > tol:
        return None
    return tail - ref


def latency_deadline(period, st, lock_time_s):
    """Time (s) by which LOCK is due after the sampled lock time."""
    return lock_time_s + st["ref_ns"] * 1e-9 + LOCK_LATENCY_CYCLES * period


def deadline_sample(vals, j_end, deadline):
    """(edge, time, LOCK or None) of the first timestamped sample at or after
    `deadline`, or None. The deadline is a sum of sample times and periods, so
    a sample that equals it to within roundoff is due."""
    due = deadline - lock_history.roundoff(deadline)
    for j in range(SAMPLE_STEP, j_end + 1, SAMPLE_STEP):
        te = finite_value(vals, f"te_{j}")
        if te is not None and te >= due:
            return j, te, finite_value(vals, f"ls_{j}")
    return None


def lock_latency_ok(period, st, vals, j_end, row8_pass, lock_time_s):
    """Row 12 from the ls_<j> LOCK samples (resolution SAMPLE_STEP cycles).
    A run that fails row 8 must read LOCK low at every sample. A run that
    passes must read LOCK high at the first sample at or after the lock time
    plus LOCK_LATENCY_CYCLES input cycles.

    Three outcomes, like `lock_ok`: True (pass), False (a measured sample
    shows the wrong level) and None (insufficient evidence: a missing sample,
    no lock time, or no timestamped sample at or after the deadline)."""
    if not row8_pass:
        levels = [finite_value(vals, f"ls_{j}") for j in range(SAMPLE_STEP, j_end + 1, SAMPLE_STEP)]
        if any(ls is not None and ls > 0.5 for ls in levels):
            return False
        return True if levels and None not in levels else None
    if lock_time_s is None:
        return None
    sample = deadline_sample(vals, j_end, latency_deadline(period, st, lock_time_s))
    return None if sample is None or sample[2] is None else sample[2] > 0.5


def limit_figures(profile):
    """The limit-bearing measurements that are optional (absent when a tap has no
    edge): a corner missing any of them has not been graded on that limit."""
    names = ["perr"]
    if profile == "phase":
        names += [f"sperr{k}" for k in range(TAPS - 1)] + ["sterr"]
    return names


def grade_corner(profile, period, st, vals, tol, j_end=None, limit=None):
    """Per-corner facts: predicate, delay in periods, rails, LOCK, lock time
    (row 7 against `limit` when given) and the row-12 LOCK latency."""
    f = {}
    perr, vcpp = finite_value(vals, "perr"), finite_value(vals, "vcpp")
    f["locked"] = perr is not None and vcpp is not None and perr <= tol and vcpp < VC_PP_MAX
    d = finite_value(vals, "d8_64")
    f["delay_periods"] = None if d is None else round(d / period)
    lo, hi = finite_value(vals, "rail_lo"), finite_value(vals, "rail_hi")
    f["on_rail"] = lo is None or hi is None or rail_parked(lo, hi)
    f["one_period"] = f["locked"] and f["delay_periods"] == 1
    f["row8_pass"] = f["one_period"] and not f["on_rail"]
    lk = finite_value(vals, "lock_end")
    f["lock_ok"] = None if lk is None else (lk > 0.5) == f["row8_pass"]
    if profile == "samples":
        f["lock_time_s"] = lock_time(period, st, vals, tol, j_end) if f["locked"] else None
        f["lock_time_ok"] = f["lock_time_s"] is not None and (limit is None or f["lock_time_s"] <= limit)
        f["lock_latency_ok"] = lock_latency_ok(period, st, vals, j_end, f["row8_pass"], f["lock_time_s"])
    return f


def history_corner(out, manifest, req, st, corner, vals, remote=None):
    """Grade the same traced launches for the summary, end check and history."""
    period, tol = req["period_s"], manifest["tol"]
    peak = vals.get("lock_peak")
    trace = missing = None
    try:
        trace = lock_history.replay(out, req, corner, vals, manifest, remote)
    except (OSError, EOFError, ValueError, KeyError, TypeError) as error:
        # An archived envelope can independently disprove lock, but ordinal
        # delays alone cannot establish it. Never trust a malformed capture.
        if not isinstance(error, FileNotFoundError) or not lock_history.excludes_lock(vals, period, tol):
            missing = f"unavailable LOCK history ({error})"
    # Leave ordinal figures visible as diagnostics when no trace is available.
    if trace is not None:
        vals.update(perr=trace.perr, d8_64=trace.last_delay, vcmin=trace.vcmin, vcmax=trace.vcmax,
                    vcpp=trace.vcpp, rail_lo=trace.vcmin, rail_hi=corner["supply_v"]["Vdd"] - trace.vcmax)
        if vals.get("lock_end") is not None:
            vals["lock_end"] = trace.lock_end
    measured = vals if trace else dict(vals, perr=None, d8_64=None)
    facts = grade_corner(manifest["profile"], period, st, measured, tol)
    facts["traced"] = trace is not None
    if missing:
        facts["row8_pass"] = facts["lock_ok"] = None
    if type(peak) not in (int, float) or not math.isfinite(peak):
        return facts, "missing whole-run LOCK maximum"
    if missing:
        return facts, missing
    if not facts["row8_pass"]:
        return facts, f"LOCK high in failing row-8 run (peak {peak:g} VDD)" if peak >= 0.5 else "pass"
    if peak < 0.5:
        return facts, "LOCK stayed low in passing row-8 run"
    return facts, lock_history.check_trace(trace, period)


def axis_problems(name, env, manifest_req):
    """The start-state axes took effect (each swept source reads back its value,
    over as many distinct values as the request declares for that axis).

    The arity expectation is per axis and comes from the manifest, not a fixed
    floor: the phase and power benches sweep one start state, so every axis
    declares 1 there, while the nine-state benches declare 5-6 on `vic` and 2
    on the four time axes. Counting states instead would be wrong in both
    directions."""
    problems = []
    probes = {a: ("ic_seen" if a == "vic" else f"{a}_seen") for a in AXES}
    for src, m in probes.items():
        declared = len({st["ic"][src] for st in manifest_req["states"]})
        tol = 0.02 if src == "vic" else 1e-6
        problems += evidence.check_ic_applied(name, env, src, m, tol=tol, min_states=declared)
    for c in env.get("corners", []):
        st = state_of(manifest_req, c)
        if st is None:
            problems.append(f"{name} {c['corner_id']}: corner's start-state sources match no state in the manifest")
            continue
        edge = evidence.mvals(c).get("tclk_edge")
        want = max(st["ic"]["vtclk"], 0.0) * 1e-9
        if edge is not None and not (want <= edge <= want + 0.5 * manifest_req["period_s"]):
            problems.append(f"{name} {c['corner_id']}: first input edge at {edge:.3g} s, expected near {want:.3g} s")
    return problems


def fmt_ps(x):
    """A time in seconds as a picosecond table cell, to 0.1 ps; `-` for a value
    a run did not produce. The one rule for this harness and the reports that
    import it (sim/mc-spacing), so their picosecond columns cannot disagree."""
    return "-" if x is None else f"{x * 1e12:.1f}"


def _pct(x):
    return "-" if x is None else f"{100 * x:.2f} %"


def corner_table(profile, corners):
    """Markdown, one row per simulated corner with the figures the bench's rows
    grade. `corners` holds (tag, start state, period, corner block, values,
    facts) in envelope order; a value a run did not produce reads `-`."""
    head = ["request", "corner", "start state", "delay (ps)", "delay / T", "perr", "vc min (V)", "vc max (V)",
            "vc pp (mV)", "on a rail", "LOCK at end"]
    # delay / T is the measured ratio to two decimals; the whole-period count
    # the row-8 verdict uses is the summary table's "exactly 1 T" column.
    if profile == "samples":
        head.insert(4, "lock time (ns)")
    if profile == "phase":
        head += ["tap delays s0..s8 (ps)", "worst spacing error", "static error"]
    if profile == "power":
        head += ["pavg (mW)"]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for tag, state, period, c, v, f in corners:
        supply = c.get("supply_v") or {}
        corner = " / ".join(str(x) for x in (c.get("process"), f"{supply['Vdd']:g} V" if supply.get("Vdd") is not None else None,
                                             f"{c.get('temperature_c'):g} C" if c.get("temperature_c") is not None else None) if x)
        row = [tag, corner, state, fmt_ps(v.get("d8_64")), "-" if v.get("d8_64") is None else f"{v['d8_64'] / period:.2f}",
               _pct(v.get("perr")),
               "-" if v.get("vcmin") is None else f"{v['vcmin']:.4f}", "-" if v.get("vcmax") is None else f"{v['vcmax']:.4f}",
               "-" if v.get("vcpp") is None else f"{v['vcpp'] * 1e3:.2f}", "yes" if f["on_rail"] else "no",
               "-" if v.get("lock_end") is None else "high" if v["lock_end"] > 0.5 else "low"]
        if profile == "samples":
            row.insert(4, "-" if f["lock_time_s"] is None else f"{f['lock_time_s'] * 1e9:.1f}")
        if profile == "phase":
            spacing = [v[f"sperr{k}"] for k in range(TAPS - 1) if v.get(f"sperr{k}") is not None]
            row += [" / ".join(fmt_ps(v.get(f"s{k}")) for k in range(TAPS)), _pct(max(spacing) if spacing else None),
                    _pct(v.get("sterr"))]
        if profile == "power":
            row.append("-" if v.get("pavg") is None else f"{v['pavg']:.3f}")
        out.append("| " + " | ".join(row) + " |")
    return out


def absent_optional(m, optional):
    """An explicit no-edge result on a card that permits it."""
    return m["name"] in optional and m.get("status") == "absent" and m.get("value") is None


def normalize_sample_times(vals, period, j_end, start):
    """Validate the ideal input train before using it for lock time and latency.

    The deck prints the period in ns to nine significant digits. ngspice
    reports each crossing to six. After checking the observed edge indices,
    use their unrounded nominal times so independent rounding of two samples
    cannot put the sample exactly 128 cycles later before its own deadline.
    Return a fault instead of normalizing a conflicting series.
    """
    edges = range(SAMPLE_STEP, j_end + 1, SAMPLE_STEP)
    if not any(f"te_{j}" in vals for j in edges):
        return None  # no timestamps at all is insufficient evidence
    first = start + REF_RISE_OFFSET_S
    deck_period = float(fnum(period * 1e9)) * 1e-9
    times = {}
    for j in (1, *edges):
        name = "tclk_edge" if j == 1 else f"te_{j}"
        measured = finite_value(vals, name)
        expected = first + (j - 1) * deck_period
        if measured is None or abs(measured - expected) > scalar_rounding(expected) + lock_history.roundoff(expected):
            return f"{name}={measured} disagrees with REF edge {j} at {expected:g} s"
        times[name] = first + (j - 1) * period
    vals.update(times)
    return None


def optional_absence_only(env, cards, expected_corners):
    """Recognize klt's pass_partial for a complete run with absent optional cards."""
    corners = env.get("corners", [])
    if (env.get("passed") != expected_corners or env.get("corner_count") != expected_corners
            or len(corners) != expected_corners or env.get("failed") or env.get("errored") or env.get("inconclusive")):
        return False

    coverage = env.get("coverage") or {}
    skips = coverage.get("skipped")
    if (coverage.get("known") is not True or coverage.get("unknown") or not skips
            or any(skip.get("reason") != "unavailable_measurement" for skip in skips)):
        return False

    declared = {card["name"] for card in cards}
    optional = {card["name"] for card in cards if card.get("optional")}
    found_absence = False
    seen_corners = set()
    for corner in corners:
        cid = corner.get("corner_id")
        if not cid or cid in seen_corners or corner.get("status") != "pass":
            return False
        seen_corners.add(cid)
        measurements = corner.get("measurements", [])
        if len(measurements) != len(declared) or {m.get("name") for m in measurements} != declared:
            return False
        for m in measurements:
            if m.get("status") == "pass" and m.get("value") is not None:
                continue
            if not absent_optional(m, optional):
                return False
            found_absence = True
    return found_absence


def grade_values(corner, optional, sample_series):
    """Return displayable values and faults, retaining status until absence is checked.

    Only a card declared optional can report no edge. A null marked pass,
    even on such a card, says nothing about whether an edge occurred.
    """
    vals, faults = {}, []
    for m in corner.get("measurements", []):
        name = m["name"]
        if name in vals:
            faults.append(f"duplicate measurement {name}")
        if absent_optional(m, optional):
            vals[name] = None
            continue
        vals[name] = finite_value(m, "value")
        if vals[name] is None:
            faults.append(f"{name}={m.get('value')!r} is not a finite number")
        elif m.get("status", "pass") not in ("pass", "fail"):
            faults.append(f"{name} status={m['status']}")

    # A missing clearance would select the low-LOCK rule. A hole in a
    # series could move the settled suffix or skip the deadline. A run
    # without a series at all still grades as insufficient evidence.
    missing = {"rail_lo", "rail_hi"} - vals.keys()
    if sample_series and vals.get("perr") is not None and vals.get("d8_64") is None:
        faults.append("perr reported without its final delay d8_64")
    # Edges are counted from the start of the run, so a tap that stops is absent
    # from some edge to the end. An absence before a later arrival is a gap.
    delays = [name for name in vals if sample_series and name.startswith("ds_")]
    later = "d8_64" if vals.get("d8_64") is not None else None
    for name in sorted(delays, key=lambda name: int(name[3:]), reverse=True):
        if vals[name] is not None:
            later = name
        elif later:
            faults.append(f"{name} has no delay, but {later} records a later edge of the same tap")
    for expected in sample_series:
        if not expected.isdisjoint(vals):
            missing.update(expected.difference(vals))
    if missing:
        faults.append(f"missing measurements: {', '.join(sorted(missing))}")
    return vals, faults


def grade(out):
    """Grade the saved manifest, envelopes and any required LOCK waveforms.
    The manifest fixes the bench name and rows so edits to bench.json cannot
    change the verdict on the same evidence (#252)."""
    manifest = evidence.load(os.path.join(out, "manifest.json"))
    tol = manifest["tol"]
    problems, items, lines, notices = [], [], [], []
    summary, corners = {}, []
    # Per-corner causes of a miss for the benches whose rows are figures:
    # over the row's own limit, or not locked in the window (then no figure is
    # the row's, whatever its value).
    over = unlocked = 0
    own = {"power": {"pavg"}, "phase": {"sterr", *(f"sperr{k}" for k in range(TAPS - 1))}}
    r7_bad = r12_end_bad = r12_end_absent = r12_lat_bad = r12_lat_absent = 0
    history_misses = []
    r12_end_unknown = 0
    grade_history = 8 in manifest["rows"] and 12 in manifest["rows"]
    # Corners where a limit-bearing figure is absent. klt does not evaluate a
    # limit on an absent optional measurement, so nothing else notices: the
    # corner reads "pass" with the predicate never evaluated.
    unevaluated = []
    limit = lock_limit(manifest["f0_hz"])
    for req in manifest["requests"]:
        path = os.path.join(out, f"{req['tag']}.envelope.json")
        if not os.path.isfile(path):
            problems.append(f"{req['tag']}: no envelope (klt sim failed before reporting; see {req['tag']}.stderr)")
            continue
        env = evidence.load(path)
        items.append((path, env))
        # "fail" is klt's graded-result token -- a corner missed its limit --
        # so its status line must not screen as a harness fault; the token or
        # the failed count below drives the row verdict instead.
        # "pass_partial" is a result too when the declared-optional tap
        # measurements are the only thing absent (a DUT whose taps carry no
        # edge reads perr=absent: row 8 fails, it is not a harness fault); any
        # other partial result, and "inconclusive", stay faults: #74 owns
        # whether they become row verdicts.
        # A warning or info diagnostic -- ngspice recovering an operating
        # point by source stepping, an optional measurement that was absent --
        # is quoted as a notice, never a fault (evidence.NOTICE_SEVERITY).
        results = ("fail",)
        rpath = os.path.join(out, "requests", f"{req['tag']}.request.json")
        cards = evidence.load(rpath)["measurements"] if os.path.isfile(rpath) else []
        optional = {card["name"] for card in cards if card.get("optional")}
        if env.get("status") == "pass_partial":
            expected = manifest_corners(manifest) * len(req["states"])
            if cards and optional_absence_only(env, cards, expected):
                results = ("fail", "pass_partial")
        problems += evidence.basic_problems(os.path.basename(path), env, result_status=results,
                                            notice_severity=evidence.NOTICE_SEVERITY)
        if "error" in env:
            continue
        notices += evidence.diagnostic_notices(os.path.basename(path), env)
        sample_series = []
        if manifest["profile"] == "samples":
            edges = range(SAMPLE_STEP, req["window"]["j_end"] + 1, SAMPLE_STEP)
            sample_series = [{f"{prefix}_{j}" for j in edges} for prefix in ("te", "ds", "ls")]
        remote = (env.get("environment") or {}).get("remote")
        invalid = False
        for c in env.get("corners", []):
            where = f"{os.path.basename(path)} {c.get('corner_id')}"
            problems += [f"{where}: {failure}" for failure in evidence.engine_failures(c)]
            vals, faults = grade_values(c, optional, sample_series)
            if faults:
                invalid = True
                problems += [f"{where}: {fault}" for fault in faults]
            st = state_of(req, c)
            if st is None:
                continue
            if sample_series and not faults:
                fault = normalize_sample_times(vals, req["period_s"], req["window"]["j_end"], clock_start_s(st["ic"]))
                if fault:
                    problems.append(f"{where}: {fault}")
                    continue
            if grade_history:
                f, history = history_corner(out, manifest, req, st, c, vals, remote)
                if history != "pass":
                    history_misses.append(f"{req['tag']}/{st['name']} {c['corner_id']}: {history}")
            else:
                f = grade_corner(manifest["profile"], req["period_s"], st, vals, tol, req["window"]["j_end"], limit)
            corners.append((req["tag"], st["name"], req["period_s"], c, vals, f))
            # A traced, missing mature arrival is a proven row-8 miss even
            # if no numeric error can be reported for that launch.
            absent_limits = [n for n in limit_figures(manifest["profile"])
                             if vals.get(n) is None and not (n == "perr" and f.get("traced"))]
            if absent_limits:
                unevaluated.append(f"{req['tag']}/{st['name']} {c['corner_id']}: {', '.join(absent_limits[:3])}"
                                   f"{', ...' if len(absent_limits) > 3 else ''} absent")
            if manifest["profile"] in own:
                over += any(m.get("status") == "fail" and m.get("name") in own[manifest["profile"]]
                            for m in c.get("measurements", []))
                unlocked += not f["locked"]
            key = (req["tag"], st["name"])
            s = summary.setdefault(key, {"n": 0, "locked": 0, "one_period": 0, "row8": 0, "lock_ok": 0,
                                         "lock_time_max": None, "no_lock_time": 0, "multi": 0})
            s["n"] += 1
            s["locked"] += f["locked"]
            s["one_period"] += f["one_period"]
            s["row8"] += bool(f["row8_pass"])
            s["lock_ok"] += bool(f["lock_ok"])
            r12_end_bad += f["lock_ok"] is False
            r12_end_absent += vals.get("lock_end") is None
            r12_end_unknown += f["lock_ok"] is None and vals.get("lock_end") is not None
            if f["locked"] and f["delay_periods"] not in (None, 1):
                s["multi"] += 1
            if "lock_time_s" in f:
                if f["lock_time_s"] is None:
                    s["no_lock_time"] += 1
                else:
                    s["lock_time_max"] = max(s["lock_time_max"] or 0.0, f["lock_time_s"])
                # r7_bad already counts the no-lock-time corners (lock_time_ok is False for them)
                r7_bad += not f["lock_time_ok"]
                r12_lat_bad += f["lock_latency_ok"] is False
                r12_lat_absent += f["lock_latency_ok"] is None
        # Axis readback does arithmetic on the raw measurements.
        if not invalid:
            problems += axis_problems(os.path.basename(path), env, req)
    standin = manifest["stand_in"]
    lines += [f"# {manifest['bench']} bench record", "", "SIMULATED results, never measured.", ""]
    if standin:
        lines += ["**DUT is the behavioural STAND-IN, not the item-1 netlist.** These numbers describe the model "
                  "in `sim/standin/`; they do not grade the block and do not satisfy T1 item 9.", ""]
    if manifest.get("reduced_set"):
        frequencies = sorted({r["freq_hz"] for r in manifest["requests"]})
        points = "f0" if frequencies == [manifest["f0_hz"]] else ", ".join(f"{f / 1e9:g} GHz" for f in frequencies)
        lines += [f"**REDUCED SET.** The fast-iteration corners of `sim/corners.json` at {points}, from the bench's "
                  "`reduced_states`: never a recorded spec result (spec/decisions/0001), and no corner count here "
                  "is the spec's.", ""]
    if manifest.get("dut_note"):
        lines += [f"- DUT: {manifest['dut_note']}", ""]
    traced = sum(bool(f.get("traced")) for *_, f in corners)
    window = (f"the 64 input cycles ending {TAIL_CYCLES} cycles before the end of the run "
              "(edge indices, rising edges at Vdd/2 of each corner's own supply)")
    if traced:
        window = ("last 64 REF launches with closed tolerance windows, plus later observed arrivals. "
                  "VCTRL ripple is the larger of the launch-window and final 64-period excursions")
    lines += [f"- spec rows: {', '.join(str(r) for r in manifest['rows'])}; profile `{manifest['profile']}`; "
              f"tolerance {tol:g} of T; f0 {manifest['f0_hz']:.6g} Hz; DUT `{manifest['dut']}`",
              f"- run {manifest['run_s']:.6g} s (2 x the column lock-time limit); window: {window}",
              f"- corners per start state: {manifest_corners(manifest)}"
              + (f"; per-unit simulator bound {manifest['timeout_s']:g} s" if manifest.get("timeout_s") else "")
              + (f"; transient max step {manifest['tmax_s'] * 1e12:g} ps" if manifest.get("tmax_s") else ""), ""]
    if manifest.get("dut_netlists"):
        lines += ["- DUT netlist as run: " + "; ".join(f"`{n['file']}` (`sha256:{n['sha256']}`)" for n in manifest["dut_netlists"]), ""]
    aliases = sorted({(a, b) for req in manifest["requests"] for a, b in (req.get("state_aliases") or {}).items()})
    if aliases:
        lines += ["- start-state presets that coincide on this DUT (each run once): "
                  + ", ".join(f"`{a}` = `{b}`" for a, b in aliases), ""]
    lines += ["| request | start state | corners | locked | exactly 1 T | row-8 pass | LOCK consistent at end | delay != 1 T | lock time max (s) | no lock time |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for (tag, name), s in sorted(summary.items()):
        lt = "-" if s["lock_time_max"] is None else f"{s['lock_time_max']:.4g}"
        lines.append(f"| {tag} | {name} | {s['n']} | {s['locked']} | {s['one_period']} | {s['row8']} | "
                     f"{s['lock_ok']} | {s['multi']} | {lt} | {s['no_lock_time']} |")
    if corners:
        pairing = "tap N's against the input edge of the same index, at the last cycle of the window"
        if traced:
            pairing = "the last observed delay traced from REF through T1..T8 in the window"
            if traced < len(corners):
                pairing += " (ordinal diagnostics only for corners without a usable trace)"
        lines += ["", "Per corner (SIMULATED; rising edges at VDD/2 of the corner's own supply; delay is "
                  f"{pairing}; errors are fractions of T):"]
        lines += corner_table(manifest["profile"], corners)
    if items:
        lines += [""] + evidence.render_envelopes(items)[:-1]
    if notices:
        lines += ["", "Simulator notices the envelopes recorded (no error-severity diagnostic; graded anyway):", ""]
        lines += [f"- {n}" for n in notices]
    # An ERRORED corner is a harness fault, not a row result: it counts into
    # `problems` (exit 1) and can never produce the row verdict's result
    # wording. Only a FAILED corner -- klt status "fail" -- is a result, and
    # the token or the failed count drives `failing` below.
    for path, env in items:
        if "error" not in env and env.get("errored", 0):
            problems.append(f"{os.path.basename(path)}: {env['errored']} corner(s) errored "
                            f"(a harness fault: the simulator could not run them)")
    # a "fail" token with failed == 0 is klt's Monte Carlo sigma-window failure
    # (a mean +/- k*sigma window outside the limits, sim.py:4705): a real limit
    # violation with no individual sample failing. The token alone decides.
    failing = [env.get("failed", 0) or (1 if env.get("status") == "fail" else 0)
               for _, env in items if "error" not in env]
    rows = list(manifest["rows"])
    sampled = manifest["profile"] == "samples"
    row8_misses = sum(s["n"] - s["row8"] for s in summary.values()) if 8 in rows else 0
    row8_unknown = sum(f["row8_pass"] is None for *_, f in corners)
    limits_ok = not (problems or any(failing) or unevaluated or row8_misses or unlocked or over)
    rows_ok = (limits_ok and not history_misses
               and not (7 in rows and sampled and r7_bad)
               and not (12 in rows and (r12_end_bad or r12_end_absent or r12_end_unknown or r12_lat_bad or r12_lat_absent)))
    graded = rows_graded(manifest)

    def result(bad, what):
        if problems:
            return "NO VERDICT -- a harness fault above outranks the row limits"
        return "all corners pass" if not bad else f"NOT all corners pass ({what}; a result, not a harness fault)"

    row_lines = []
    limit_rows = [r for r in rows if r not in (7, 12)]
    if limit_rows:
        if not graded:
            rows_verdict = ("NOT GRADED on this DUT -- it does not declare `supply_current: true`, so the deck's "
                            "v(pw) is identically zero: `pavg` carries no limit and is recorded, not graded")
        elif limits_ok:
            rows_verdict = "all corners pass"
        elif problems:
            # a fault outranks the row verdict: an errored corner, an unreadable
            # coverage token or a missing envelope leaves the rows without a
            # verdict at all. "inconclusive"/"pass_partial" land here too -- #74
            # owns whether they become row verdicts.
            rows_verdict = "NO VERDICT -- a harness fault above outranks the row limits"
        else:
            why = []
            if row8_misses and not unevaluated:
                if row8_misses > row8_unknown:
                    why.append(f"{row8_misses - row8_unknown} corner(s) failed row 8")
                if row8_unknown:
                    why.append(f"{row8_unknown} corner(s) lack row-8 launch evidence")
            if over:
                what = "the power limit" if manifest["profile"] == "power" else "a phase-spacing or static-phase limit"
                why.append(f"{over} corner(s) over {what}")
            if unlocked:
                why.append(f"{unlocked} corner(s) not locked in the window, so no figure there is the row's")
            if unevaluated:
                why.append(f"{len(unevaluated)} corner(s) where a limit-bearing figure was absent, so its limit was "
                           f"never evaluated: {'; '.join(unevaluated[:6])}{'; ...' if len(unevaluated) > 6 else ''}")
            rows_verdict = "NOT all corners pass (" + ("; ".join(why) + "; " if why else "") + "a result, not a harness fault)"
        row_lines.append(f"- rows {', '.join(str(r) for r in limit_rows)} on this DUT: {rows_verdict}")
    elif any(failing) and not problems:
        row_lines.append(f"- {sum(failing)} corner(s) failed the predicate limits every profile carries "
                         f"(rows 2, 8, 12 measurements)")
    if 7 in rows:
        if sampled:
            row_lines.append(f"- row 7 on this DUT (lock time <= {limit:.4g} s at f0 {manifest['f0_hz']:.6g} Hz, "
                             f"{SAMPLE_STEP}-cycle resolution): "
                             + result(r7_bad, f"{r7_bad} corner(s) with no lock time or a lock time over the limit"))
        else:
            row_lines.append("- row 7 on this DUT: NOT GRADED -- this bench records no lock-time samples")
    if 12 in rows:
        end_why = []
        if r12_end_bad:
            end_why.append(f"{r12_end_bad} corner(s) with LOCK inconsistent with the row-8 result at the end of the run")
        if r12_end_absent:
            end_why.append(f"{r12_end_absent} corner(s) with no lock_end measurement")
        if r12_end_unknown:
            end_why.append(f"{r12_end_unknown} corner(s) without a proven row-8 result")
        end = result(end_why, ", ".join(end_why))
        row_lines.append(f"- row 12 end-of-run LOCK on this DUT: {end}")
        if grade_history:
            deadlines = "assertion and release deadlines" if traced else "assertion deadline"
            row_lines.append(f"- row 12 whole-run LOCK history and 128-cycle {deadlines} on this DUT: "
                             + result(history_misses, f"{len(history_misses)} corner(s) failed or lack evidence"))
            row_lines.extend(f"  - {miss}" for miss in history_misses)
        if sampled:
            lat_why = []
            if r12_lat_bad:
                lat_why.append(f"{r12_lat_bad} corner(s) with the wrong LOCK timing")
            if r12_lat_absent:
                lat_why.append(f"{r12_lat_absent} corner(s) with insufficient LOCK evidence "
                               "(missing ls_* sample or no lock time)")
            row_lines.append(f"- row 12 {LOCK_LATENCY_CYCLES}-cycle LOCK latency on this DUT ({SAMPLE_STEP}-cycle sample "
                             "resolution; LOCK low at every sample of a run failing row 8, high at the first sample "
                             f"at or after lock time + {LOCK_LATENCY_CYCLES} cycles of a passing run): "
                             + result(r12_lat_bad + r12_lat_absent, ", ".join(lat_why)))
        elif not grade_history:
            row_lines.append(f"- row 12 {LOCK_LATENCY_CYCLES}-cycle LOCK latency on this DUT: NOT GRADED -- this bench "
                             "takes no ls_* samples; sim/lock-time grades it")
    lines += ["", "## Verdict", "",
              f"- harness: {'FAIL' if problems else 'PASS'}"] + row_lines
    if not graded and any(failing):
        lines.append(f"- {sum(failing)} corner(s) failed on the limits every profile carries "
                     f"(rows 2, 8, 12); that is not a row-{', '.join(str(r) for r in limit_rows)} verdict")
    if problems:
        lines += [""] + [f"- {p}" for p in problems]
    with open(os.path.join(out, "record.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    rows_name = ", ".join(str(r) for r in limit_rows)
    if not graded:
        print(f"dllbench: rows {rows_name} are NOT GRADED on DUT {manifest['dut']!r} "
              f"(no `supply_current: true`); see {os.path.join(out, 'record.md')}", file=sys.stderr)
    for p in problems:
        print(f"dllbench: {p}", file=sys.stderr)
    if problems:
        return 1
    # 0 is documented as "pass" at every bench: never return it for a row that
    # received no verdict. 6 is the repo's "ran, but no passing verdict" code:
    # a NOT-GRADED row, or a corner that FAILED its limits -- a result. A
    # corner the simulator ERRORED on is 1, a harness fault; record.md says which.
    return 0 if graded and rows_ok else 6


def process_sections(entry):
    """[(lib or None for models.lib, section)] a `corners.process` entry selects."""
    if isinstance(entry, str):
        return [(None, entry)]
    sections = entry["sections"]
    if not isinstance(sections, list):
        raise TypeError("process sections must be an array")
    out = []
    for sec in sections:
        out.append((None, sec) if isinstance(sec, str) else (sec["lib"], sec["section"]))
    return out


def process_section_problem(entry, extra):
    """Check the named MOS section and the DUT's required model sections."""
    name = entry.get("name") if isinstance(entry, dict) else entry
    if isinstance(name, str) and name:
        try:
            if process_sections(entry) == [(None, name)] + extra:
                return None
        except (KeyError, TypeError):
            pass
    return f"process entry {name!r} does not select {name} plus the DUT's sections"


def manifest_corners(manifest):
    """Corners per start state of a built bench. A manifest written before the
    builder recorded `corners_per_state` (base revision cd26222) is the full
    grid of sim/corners.json, so it is derived the way that builder counted."""
    n = manifest.get("corners_per_state")
    if n is not None:
        return n
    corners = gridspec.load_corners(os.path.join(SIM, "corners.json"))
    return len(corners["process"]) * len(corners["temperature_c"]) * len(corners["supply_v"]["Vdd"])


def check(out):
    """Structural check of a built bench (no simulator): every request is the
    manifest's corner count crossed with its start states, every process
    entry selects its MOS section plus the DUT's extra sections, measurement
    names are unique, the start-state axes are all present, and a DUT with a
    per-unit bound carries it with the batch split it needs."""
    manifest = evidence.load(os.path.join(out, "manifest.json"))
    n_corners = manifest_corners(manifest)
    n_vdd = len(gridspec.load_corners(os.path.join(SIM, "corners.json"))["supply_v"]["Vdd"])
    extra = [(e["lib"], e["section"]) for e in manifest.get("sections") or []]
    timeout_s = manifest.get("timeout_s")
    problems = []
    for req in manifest["requests"]:
        r = evidence.load(os.path.join(out, "requests", f"{req['tag']}.request.json"))
        names = [m["name"] for m in r["measurements"]]
        if len(names) != len(set(names)):
            problems.append(f"{req['tag']}: duplicate measurement names")
        grid = r["corners"]
        if "units" in grid:
            processes = [u["process"] for u in grid["units"]]
            supplies = [u["supply_v"] for u in grid["units"]]
            units = len(grid["units"])
        else:
            processes = grid["process"]
            supplies = None
            sv = grid["supply_v"]
            if set(sv) != {"Vdd", *AXES}:
                problems.append(f"{req['tag']}: supply_v axes {sorted(sv)}")
            want = n_vdd * len(req["states"])
            if {len(v) for v in sv.values()} != {want}:
                problems.append(f"{req['tag']}: supply_v rows != {want}")
            units = len(grid["process"]) * len(grid["temperature_c"]) * want
        if supplies is not None and any(set(u) != {"Vdd", *AXES} for u in supplies):
            problems.append(f"{req['tag']}: a unit's supply_v is not Vdd plus the axes {list(AXES)}")
        if units != n_corners * len(req["states"]):
            problems.append(f"{req['tag']}: {units} units, expected {n_corners * len(req['states'])}")
        for p in processes:
            if problem := process_section_problem(p, extra):
                problems.append(f"{req['tag']}: {problem}")
        if not any("limits" in m for m in r["measurements"]):
            problems.append(f"{req['tag']}: no measurement carries a limit")
        if timeout_s is not None and (r["options"].get("timeout_s") != timeout_s or r.get("batch", {}).get("job_ceiling_check") != "split"):
            problems.append(f"{req['tag']}: per-unit timeout_s {timeout_s} without its batch split")
        print(f"check: {req['tag']}: {units} units, {len(names)} measurements", file=sys.stderr)
    for p in problems:
        print(f"dllbench: {p}", file=sys.stderr)
    return 1 if problems else 0


def units(out):
    """(unit count, per-unit bound or None) of a built bench, from its manifest.
    A DUT with a bound runs one fleet job per unit, so the count is also the
    number of jobs a full run launches."""
    manifest = evidence.load(os.path.join(out, "manifest.json"))
    return manifest_corners(manifest) * sum(len(r["states"]) for r in manifest["requests"]), manifest.get("timeout_s")


def spec_rows(path=None):
    """Row numbers present in spec/target-spec.md's table."""
    with open(path or os.path.join(ROOT, "spec", "target-spec.md"), encoding="utf-8") as fh:
        return sorted({int(m.group(1)) for m in re.finditer(r"^\| (\d+) \|", fh.read(), re.M)})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("bench_dir")
    b.add_argument("out")
    b.add_argument("--dut", default=DEFAULT_DUT, help="DUT descriptor (default: the item-1 netlist, sim/dut/dll_top.json)")
    b.add_argument("--reduced-set", action="store_true",
                   help="fast-iteration form: sim/corners.json reduced_set at the bench's reduced_freq_scales (default f0), from its reduced_states; never a recorded result")
    b.add_argument("--f0", type=float, default=1e9, help="column frequency in Hz (1e9 target, 5e8 fallback, 2e9 stretch)")
    b.add_argument("--tol", type=float, default=0.02, help="phase tolerance as a fraction of T (0.02 target, 0.05 fallback, 0.01 stretch)")
    b.add_argument("--pmax-mw", type=float, default=5.0)
    b.add_argument("--osdi-dir", default="@OSDI_DIR@")
    b.add_argument("--corners")
    b.add_argument("--mc-n", type=int, help="Monte Carlo bench: draws per corner, in place of the bench's mc.n")
    b.add_argument("--mc-corners", help="Monte Carlo bench: comma-separated corner tags, in place of the bench's mc.corners")
    b.add_argument("--mc-no-control", action="store_true", help="Monte Carlo bench: build no negative control")
    g = sub.add_parser("grade")
    g.add_argument("bench_dir", help="ignored (kept for compatibility with bench-run.sh)")
    g.add_argument("out", help="saved run directory containing manifest.json")
    c = sub.add_parser("check")
    c.add_argument("out")
    u = sub.add_parser("units")
    u.add_argument("out")
    sub.add_parser("rows")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "build":
            mc = {k: v for k, v in (("n", a.mc_n), ("corners", a.mc_corners.split(",") if a.mc_corners else None),
                                    ("control", False if a.mc_no_control else None)) if v is not None}
            build(a.bench_dir, a.out, a.dut, a.f0, a.tol, a.pmax_mw, a.osdi_dir, a.corners, a.reduced_set, mc)
        elif a.cmd == "check":
            return check(a.out)
        elif a.cmd == "units":
            n, bound = units(a.out)
            print(n, "-" if bound is None else f"{bound:g}")
        elif a.cmd == "grade":
            return grade(a.out)
        else:
            print(" ".join(str(r) for r in spec_rows()))
    except (BenchError, gridspec.GridError, OSError, KeyError, json.JSONDecodeError) as exc:
        print(f"dllbench: FAIL -- {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
