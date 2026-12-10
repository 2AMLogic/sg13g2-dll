#!/usr/bin/env python3
"""Summarize a sim/mc-spacing run: sigma of the adjacent spacings sp0..sp7 and of
the worst spacing, per corner, from the `klt sim` Monte Carlo envelopes.

Reads <out>/manifest.json and <out>/<tag>.envelope.json; writes <out>/record.md.
Reports sigma only. It proposes and grades no limit (decision 0017; issue #173).
A draw is locked by sim/phase's predicate (dllbench.grade_corner) with every
spacing measured; a draw that does not lock is counted and listed with its
figures, never dropped.

Exit 0 when every request has at least 2 locked draws with a stated sigma
interval and every control shows exactly zero spread; 1 otherwise.
Stdlib only.
"""
import glob
import math
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "harness"))

import dllbench  # noqa: E402
import evidence  # noqa: E402

SPACINGS = dllbench.TAPS - 1
TAPS = [f"T{k}" for k in range(dllbench.TAPS)]
FANOUT = ("T4", "T8")
SI = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "": 1.0, "k": 1e3, "meg": 1e6, "g": 1e9, "t": 1e12}
DRAW_HEAD = ["| draw | seed | T8 after REF (ps) | T8 / T | T8 drift over the window (ps) | perr (%) | vc min (V) | vc max (V) | vc pp (mV) | "
             "at the start preset | LOCK at end | sp0 .. sp7 (ps) | ngspice run (s) |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]


def chi2_interval(s, n):
    """Approximate 95 % interval of sigma from n samples: s*sqrt((n-1)/chi2) with
    the Wilson-Hilferty chi-square quantile. Stated as an approximation."""
    k = n - 1
    if k < 2:
        return None

    def q(z):
        return k * (1 - 2 / (9 * k) + z * math.sqrt(2 / (9 * k))) ** 3

    return s * math.sqrt(k / q(1.959964)), s * math.sqrt(k / q(-1.959964))


def farads(token):
    m = re.fullmatch(r"([0-9.]+(?:[eE][+-]?[0-9]+)?)([a-zA-Z]*)", token)
    return float(m.group(1)) * SI[m.group(2).lower()]


def tap_capacitance(deck):
    """{tap: capacitance to AC ground in fF} of the staged extracted DUT: every
    capacitor from the tap port to the substrate net or VSS."""
    out = {t: 0.0 for t in TAPS}
    with open(deck, encoding="utf-8") as fh:
        for line in fh:
            tok = line.split()
            if len(tok) == 4 and tok[0].startswith("C") and tok[1] in out and tok[2] in ("vsubs", "VSS", "0"):
                out[tok[1]] += farads(tok[3]) * 1e15
    return out


def spacings(vals):
    return [vals.get(f"sp{k}") for k in range(SPACINGS)]


def is_locked(vals, facts):
    return facts["locked"] and all(x is not None for x in spacings(vals))


def preset_voltage(state, corner):
    """The control voltage the start state presets, in V; None without a preset."""
    frac = state["ic"]["vic"]
    vdd = (corner.get("supply_v") or {}).get("Vdd")
    return None if frac < 0 or vdd is None else frac * vdd


def at_preset(vals, preset_v):
    """VCTRL stayed within the rail margin of its start preset through the window."""
    lo, hi = vals.get("vcmin"), vals.get("vcmax")
    return (preset_v is not None and lo is not None and hi is not None
            and lo >= preset_v - dllbench.RAIL_MARGIN and hi <= preset_v + dllbench.RAIL_MARGIN)


def unlocked_why(vals, tol):
    """The lock criteria a draw missed, or the missing figure that left them unevaluated."""
    if any(x is None for x in spacings(vals)):
        return "spacings not all measured"
    parts = []
    if vals.get("perr") is None:
        parts.append("perr absent")
    elif vals["perr"] > tol:
        parts.append(f"perr {100 * vals['perr']:.2f} % > {100 * tol:.0f} %")
    if vals.get("vcpp") is None:
        parts.append("vc pp absent")
    elif vals["vcpp"] > dllbench.VC_PP_MAX:
        parts.append(f"vc pp {vals['vcpp'] * 1e3:.2f} mV > {dllbench.VC_PP_MAX * 1e3:.0f} mV")
    return ", ".join(parts)


def _ps(x):
    return "-" if x is None else f"{x * 1e12:.1f}"


def drift(vals):
    """T8's delay at the last cycle of the window less its first, formatted in ps."""
    first, last = vals.get("d8_01"), vals.get(f"d8_{dllbench.WINDOW:02d}")
    return None if first is None or last is None else f"{(last - first) * 1e12:.1f}"


def _rng(xs, fmt):
    xs = [x for x in xs if x is not None]
    if not xs:
        return "-"
    lo, hi = fmt(min(xs)), fmt(max(xs))
    return lo if lo == hi else f"{lo}..{hi}"


def draw_row(period, state, c, vals):
    mc = c.get("monte_carlo") or {}
    lk = vals.get("lock_end")
    s8 = vals.get("s8")
    return [
        f"mc{mc['sample_index']}" if mc.get("sample_index") is not None else c.get("corner_id", "-"),
        "-" if mc.get("seed") is None else str(mc["seed"]),
        _ps(s8), "-" if s8 is None else f"{s8 / period:.2f}", drift(vals) or "-",
        "-" if vals.get("perr") is None else f"{100 * vals['perr']:.2f}",
        "-" if vals.get("vcmin") is None else f"{vals['vcmin']:.4f}",
        "-" if vals.get("vcmax") is None else f"{vals['vcmax']:.4f}",
        "-" if vals.get("vcpp") is None else f"{vals['vcpp'] * 1e3:.2f}",
        "yes" if at_preset(vals, preset_voltage(state, c)) else "no",
        "-" if lk is None else "high" if lk > 0.5 else "low",
        " / ".join(_ps(x) for x in spacings(vals)),
        "-" if c.get("runtime_s") is None else f"{c['runtime_s']:.0f}",
    ]


def sigma_table(name, locked, period, problems):
    """Markdown rows: mean, sigma and its 95 % interval of each spacing and of the
    worst spacing over the locked draws."""
    rows = ["| spacing | mean (ps) | sigma (ps) | sigma 95 % (ps) |", "|---|---|---|---|"]

    def row(label, xs):
        s = statistics.stdev(xs)
        ci = chi2_interval(s, len(xs))
        if ci is None:
            problems.append(f"{name}: sigma interval of {label} not statable at n = {len(xs)}")
        rows.append(f"| {label} | {statistics.mean(xs) * 1e12:.2f} | {s * 1e12:.3f} | "
                    + (f"{ci[0] * 1e12:.3f} .. {ci[1] * 1e12:.3f}" if ci else "n/a") + " |")

    for k in range(SPACINGS):
        row(f"sp{k}", [sp[k] for _, sp in locked])
    row("worst abs error vs T/8", [max(abs(x - period / 8) for x in sp) for _, sp in locked])
    return rows


def parked_reading(state, missed, period, tol):
    """The record line for draws that all stayed on the minimum-delay preset with T8
    past one period; None for any other outcome."""
    if state["name"] != "s1_min_rail" or not missed:
        return None
    if not all(at_preset(v, preset_voltage(state, c)) and (v.get("s8") or 0) > period * (1 + tol) for c, v in missed):
        return None
    s8 = [v.get("s8") for _, v in missed]
    return (f"Every draw sat at its start preset through the window (VCTRL = {preset_voltage(state, missed[0][0]):.3f} V, the "
            f"minimum-delay end that start state {state['name']} presets), so the line never left its shortest delay: T8 sits "
            f"{_rng(s8, lambda x: f'{x * 1e12:.0f}')} ps after REF, {_rng(s8, lambda x: f'{x / period:.2f}')} periods of the "
            f"{period * 1e12:.0f} ps period.")


def steered_reading(missed, state, period, run_s):
    """The record line for draws that all left the minimum-delay preset without
    settling at one period; None when any draw stayed on the preset."""
    if state["name"] != "s1_min_rail" or not missed:
        return None
    preset = {preset_voltage(state, c) for c, _ in missed}
    if len(preset) != 1:
        return None
    preset = preset.pop()
    if preset is None or any(at_preset(v, preset) for _, v in missed):
        return None
    s8 = [v.get("s8") for _, v in missed]
    vc = [v.get(k) for _, v in missed for k in ("vcmin", "vcmax")]
    return (f"No draw sat at its start preset: VCTRL ended at {_rng(vc, lambda x: f'{x:.4f}')} V against the {preset:.3f} V "
            f"preset, and T8 sits {_rng(s8, lambda x: f'{x * 1e12:.0f}')} ps after REF, {_rng(s8, lambda x: f'{x / period:.2f}')} periods, "
            f"in the final window of the {run_s * 1e6:g} us run.")


def control_verdict(env, draws):
    """What a negative control's per-measurement roll-up says about its spread."""
    sig = evidence.mc_sigmas(env)
    known = [s for s in sig.values() if s is not None]
    top = max(known, default=0.0)
    if len(known) != len(sig):
        return f"negative control: {len(draws)} draws, {len(sig) - len(known)} of {len(sig)} measurements without a spread statistic"
    if top == 0 and draws:
        return f"negative control: {len(draws)} identical draws, spread exactly 0 over all {len(sig)} measurements"
    return f"negative control: {len(draws)} draws, spread up to {top:.4g} over {len(sig)} measurements"


def request_section(out, manifest, req):
    """(summary row or None, record lines, problems, notices) of one built request."""
    tag, period, tol = req["tag"], req["period_s"], manifest["tol"]
    problems, notices = [], []
    path = os.path.join(out, f"{tag}.envelope.json")
    if not os.path.isfile(path):
        return None, [], [f"{tag}: no envelope (not submitted, or klt sim failed before reporting; see {tag}.stderr)"], []
    env = evidence.load(path)
    name = f"{tag}.envelope.json"
    problems += evidence.basic_problems(name, env, result_status=("fail", "pass_partial"),
                                        notice_severity=evidence.NOTICE_SEVERITY)
    if "error" in env:
        return None, [], problems, []
    notices += evidence.diagnostic_notices(name, env)
    problems += dllbench.axis_problems(tag, env, req) + evidence.check_mc_recorded(tag, env)
    facts = evidence.mc_facts(env)
    if req["control"]:
        problems += evidence.check_negative_control(tag, env)
    elif (facts.get("n") or 0) >= 2:
        problems += evidence.check_signal_present(tag, env)
    state = req["states"][0]
    draws = []
    for c in env.get("corners", []):
        vals = evidence.mvals(c)
        lock = dllbench.grade_corner(manifest["profile"], period, dllbench.state_of(req, c) or state, vals, tol)
        draws.append((c, vals, lock))
    locked = [(c, spacings(v)) for c, v, lk in draws if is_locked(v, lk)]
    missed = [(c, v) for c, v, lk in draws if not is_locked(v, lk)]
    counted = f"- draws: {len(draws)}; locked: {len(locked)}; not locked: {len(missed)}"
    if missed:
        counted += " -- " + "; ".join(f"mc{(c.get('monte_carlo') or {}).get('sample_index')} ({unlocked_why(v, tol)})"
                                      for c, v in missed)
    lines = [f"## {tag}" + (" (negative control, mos_<corner> without mismatch)" if req["control"] else ""), "",
             f"- corner: {evidence.corners_of(env)}",
             f"- seed {facts.get('seed')}, n {facts.get('n')}, vary {facts.get('vary')}, seed_scope {facts.get('seed_scope')}"]
    lines += evidence.environment_lines({tag: env.get("environment") or {}})
    lines += [counted, ""] + DRAW_HEAD + ["| " + " | ".join(draw_row(period, state, c, v)) + " |" for c, v, _ in draws] + [""]
    reading = None
    if len(missed) == len(draws):
        reading = parked_reading(state, missed, period, tol) or steered_reading(missed, state, period, manifest["run_s"])
    if reading:
        lines += [reading, ""]
    if req["control"]:
        lines += [control_verdict(env, draws), ""]
    elif len(locked) < 2:
        lines += [f"No spacing sigma for this request: {len(locked)} locked draw(s), and a standard deviation needs two.", ""]
        problems.append(f"{tag}: {len(locked)} locked draw(s): no sigma")
    else:
        lines += sigma_table(tag, locked, period, problems) + [""]
    summary = (tag, evidence.corners_of(env), len(draws), len(locked),
               _rng([v.get(k) for _, v, _ in draws for k in ("vcmin", "vcmax")], lambda x: f"{x:.4f}"),
               _rng([v.get("s8") for _, v, _ in draws], lambda x: f"{x * 1e12:.0f}"))
    return summary, lines, problems, notices


def main(out):
    manifest = evidence.load(os.path.join(out, "manifest.json"))
    tol = manifest["tol"]
    ex = manifest.get("dut_extracted_from")
    problems, notices, summary, body = [], [], [], []
    lines = ["# mc-spacing record", "",
             ("**Simulated, post-layout extracted.**" if ex else "**Simulated.**")
             + " Spacing statistics use locked draws. Decision 0017 reserves limit selection for a separate record.", "",
             f"- DUT: `{manifest['dut']}`; netlists: "
             + ", ".join(f"`{n['file']}` sha256 `{n['sha256'][:16]}`" for n in manifest["dut_netlists"])]
    if ex:
        lines.append(f"- Extraction: `{ex['gds']}` sha256 `{ex['gds_sha256']}`; {ex['run']}; run record `{ex['run_record']}`")
    else:
        problems.append("the DUT descriptor records no extraction: not a post-layout result")
    states = sorted({st["name"] for r in manifest["requests"] for st in r["states"]})
    scope = ("- Scope: spacing is for ports T0..T8 of the extracted `dll_top`, from the layout as committed: the tap buffers, their top-level "
             "routes and whatever the netlist connects to them included, not the `delay_line` tap pins.")
    decks = glob.glob(os.path.join(out, "decks", "dut", "*.spice"))
    if ex and len(decks) != 1:
        problems.append(f"staged DUT is not one deck: {[os.path.basename(d) for d in decks]}")
    elif ex:
        cap = tap_capacitance(decks[0])
        others = statistics.median(cap[t] for t in TAPS if t not in FANOUT)
        scope += (" Capacitance to AC ground (the substrate net and VSS) in the staged netlist is "
                  + ", ".join(f"{t} {cap[t]:.1f}" for t in TAPS)
                  + f" fF: the fan-out taps T4 and T8 carry {cap['T4'] / others:.1f}x and {cap['T8'] / others:.1f}x the median of the other seven. "
                  "`klt extract` models no lateral coupling on the sg13g2 deck (2AMLogic/klayout-tools#9653).")
    lines += [f"- f0 {manifest['f0_hz']:.6g} Hz, run {manifest['run_s']:.6g} s, tmax {manifest['tmax_s']:.3g} s, start state {', '.join(states)} "
              f"(lock assessment window = the last {dllbench.WINDOW} cycles; tap delays are its means)",
              f"- Locked: every spacing measured, worst |T8 delay - T| / T <= {tol:.2f} and VCTRL span <= {dllbench.VC_PP_MAX * 1e3:.0f} mV over the window "
              "(the predicate sim/phase grades); any other draw is counted and listed, never dropped",
              "- Estimator: sample standard deviation (n-1) of each adjacent spacing sp_k = s(k+1)-s(k) over the n draws, and of the per-draw worst |sp_k - T/8|; "
              "sigma uncertainty approximated by the chi-square 95 % interval (Wilson-Hilferty).",
              scope, ""]
    for req in manifest["requests"]:
        row, section, faults, notes = request_section(out, manifest, req)
        problems += faults
        notices += notes
        body += section
        if row:
            summary.append(row)
    if summary:
        lines += ["| request | corner | draws | locked | VCTRL over the windows (V) | T8 after REF (ps) |", "|---|---|---|---|---|---|"] \
            + ["| " + " | ".join(str(x) for x in row) + " |" for row in summary] + [""]
    lines += body
    if notices:
        lines += ["## Simulator notices", ""] + [f"- {n}" for n in dict.fromkeys(notices)] + [""]
    if problems:
        lines += ["## Problems", ""] + [f"- {p}" for p in dict.fromkeys(problems)]
    with open(os.path.join(out, "record.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"summarize: {out}/record.md ({len(problems)} problems)", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
