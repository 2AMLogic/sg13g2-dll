#!/usr/bin/env python3
"""Grade the charge-pump / cp_bias bench (issue #30) and write record.md.

    summarize.py OUT_DIR DELAY_SANITY_RUN_DIR KLT_EXIT_CODE [--pulse-sweep] [--up-open]

Reads OUT_DIR/cp.envelope.json (one `klt sim` request, three reduced_set corners).
Criteria, fixed before any result existed (change them only through a decision record):
  K1 current    |I_up| and |I_dn| each in 5..40 uA at every corner (0008: "a few tens of uA")
  K2 mismatch   | |I_up| - |I_dn| | / mean(|I_up|, |I_dn|) <= 0.25
  K3 leakage    |i_leak| (idle, VOUT = 0.6 V) <= 2 % of min(|I_up|, |I_dn|)
  K4 bounded    K_dl * max(|I_up|, |I_dn|) / C_loop <= 0.1 per corner (0008 "Bounded step":
                the relative delay change for a full-period pulse, required << 1).
                K_dl = secant |d(d8)/dVc| at the 1 GHz Vc step whose mid delay is nearest
                T = 1 ns, read from the 1GHz_<corner>.envelope.json files of the pinned
                delay-sanity run (same corner); C_loop = 1.0 pF
                (26 um x 26 um MIM, nominal density, NOT extracted).
  K5 dump       VDUMP follows VOUT: (vd_hi - vd_lo) / 0.6 V in 0.8..1.2 (offset reported)
  K6 present    every measurement has a value at every corner
Decision 0025 adds K7 pulse gain/linearity, K8 periodic charge balance, and late charge and current limits.
A historical envelope with only q_up/q_dn is graded against K1-K6.
Exit 0 for a passing DUT or a detected UP-open control, 6 otherwise (NOT-RUN included).
Simulated, never measured.
"""
import argparse
import math
import os
import sys
from itertools import pairwise
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness"))

import evidence
import gridspec
from pulses import (
    CHARGE_FROM_NS,
    CHARGE_TO_NS,
    ISOLATED_MEASUREMENTS,
    LATE_TO_NS,
    LOCK_WIDTHS_PS,
    OFFSETS_PS,
    PHASE_BUDGET_PS,
    SAMPLED_CYCLES,
    WIDTHS_PS,
    pulses,
)

HERE = Path(__file__).resolve().parent
C_LOOP = 1.0e-12
T = 1.0e-9
PHASE_BUDGET_S = PHASE_BUDGET_PS * 1e-12
NEEDED = ["i_up", "i_dn", "i_leak", "i_both", "i_vdd_idle", "vd_mid", "vd_lo", "vd_hi"]
CORNERS = ("ss", "tt", "ff")
DELAY_CROSSINGS = {f"d{k}" for k in range(1, 9)}
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def cite(path):
    """`path` relative to the repo root when it is inside it, else absolute."""
    rel = os.path.relpath(os.path.abspath(path), REPO)
    return os.path.abspath(path) if rel.startswith(os.pardir) else rel


def kdl_from_envelopes(run_dir):
    """Return K_dl by corner (s/V), problems and notices for a delay-sanity run.

    Reads run_dir/1GHz_<corner>.envelope.json: the Vc of each corner unit
    (supply_v.VC) against its d8 measurement, the same two numbers
    sim/delay-sanity/summarize.py renders into its record.md -- at full
    precision, rather than re-parsing that table's rounded picoseconds.
    """
    out, bad, notices = {}, [], []
    for corner in CORNERS:
        p = os.path.join(run_dir, f"1GHz_{corner}.envelope.json")
        name = f"delay-sanity input {cite(p)}"
        try:
            env = evidence.load(p)
        except (OSError, ValueError) as exc:
            bad.append(f"{name} unreadable: {exc}")
            continue
        if "error" in env:
            bad.extend(evidence.basic_problems(name, env))
            continue
        notices.extend(evidence.diagnostic_notices(name, env))
        pts = []
        screened = []
        expected_error = False
        for cr in env.get("corners", []):
            vc = (cr.get("supply_v") or {}).get("VC")
            values = evidence.mvals(cr)
            d8 = values.get("d8")
            if vc is not None and d8 is not None:
                pts.append((vc, d8))
            # The delay sweep can run out of time for a crossing at low Vc.
            # Only those missing cards are expected, and only outside K4's usable points.
            kept = []
            missing_crossing = False
            for diag in cr.get("diagnostics", []):
                card = evidence.measurement_diagnostic_name(diag)
                if (d8 is None and card in DELAY_CROSSINGS and values.get(card) is None
                        and diag.get("severity") not in evidence.NOTICE_SEVERITY):
                    missing_crossing = True
                else:
                    kept.append(diag)
            if cr.get("status") == "error":
                if missing_crossing:
                    expected_error = True
                else:
                    bad.append(f"{name} {cr.get('corner_id', '?')}: status=error")
            screened.append({**cr, "diagnostics": kept})
        result_status = ("fail", "error") if expected_error else ("fail",)
        bad.extend(evidence.basic_problems(name, {**env, "corners": screened},
                                           result_status=result_status))
        pts.sort()
        if len(pts) < 2:
            bad.append(f"{name}: {len(pts)} Vc point(s) with a d8 value, need 2 for a secant")
            continue
        secants = [(abs((d0 + d1) / 2 - T), abs(d1 - d0) / (v1 - v0))
                   for (v0, d0), (v1, d1) in pairwise(pts)]
        out[corner] = min(secants, key=lambda s: s[0])[1]
    return out, bad, notices


def grade_periodic(v, name, lines, fails, allowance):
    """Grade signed whole-period charges with both pump legs switching."""
    spread_limit = 0.01 * allowance
    lines += ["", "K8 signed charge ranges over cycles 32 and 61–64, in fC. Offsets give UP width minus DN width."]
    if allowance > 0:
        lines.append(f"The equal-width allowance is {allowance*1e15:.4g} fC. "
                     f"The settling limit at each offset is {spread_limit*1e15:.4g} fC.")
    lines += ["", "| overlap (ps) | −20 ps (min … max) | 0 ps (min … max) | +20 ps (min … max) | grade |",
              "|---:|---:|---:|---:|---|"]
    for width in LOCK_WIDTHS_PS:
        ranges = {}
        for extension in OFFSETS_PS:
            samples = [v[f"qcycle_{width}_{extension}_{cycle}"] for cycle in SAMPLED_CYCLES]
            ranges[extension] = (min(samples), max(samples))
        spread = max(hi - lo for lo, hi in ranges.values())
        dn_max = ranges["dn"][1]
        up_min = ranges["up"][0]
        problems = []
        if allowance <= 0:
            problems.append("nonpositive isolated-leg gain")
        else:
            if spread > spread_limit:
                problems.append(f"unsettled cycle charge (spread {spread*1e15:.4g} fC)")
            if max(abs(q) for q in ranges["equal"]) > allowance:
                problems.append("equal-width charge exceeds the allowance")
        if not (dn_max <= 0 <= up_min and dn_max < up_min):
            problems.append("endpoints do not bracket zero in the correcting direction")
        fails.extend(f"{name}: K8 {width} ps: {problem}" for problem in problems)
        cells = [str(width), *(f"{lo*1e15:.4g} … {hi*1e15:.4g}" for lo, hi in ranges.values()),
                 "FAIL" if problems else "PASS"]
        lines.append("| " + " | ".join(cells) + " |")


def grade_k7(charge, current, end_ns, name, lines, fails):
    """Fit each leg through this window's end using the same K7 criteria."""
    gains = {}
    up_failed = False
    span = (WIDTHS_PS[-1] - WIDTHS_PS[0]) * 1e-12
    for leg, i in current.items():
        qs = [charge[leg, width] for width in WIDTHS_PS]
        gain = (qs[-1] - qs[0]) / span
        gains[leg] = gain
        intercept = qs[0] - gain * WIDTHS_PS[0] * 1e-12
        residual = max(abs(q - gain * w * 1e-12 - intercept) for q, w in zip(qs, WIDTHS_PS))
        gain_error = abs(gain - i) * span
        allowance = i * PHASE_BUDGET_S
        monotone = all(a < b for a, b in pairwise(qs))
        passed = 5e-6 <= gain <= 40e-6 and max(gain_error, residual) <= allowance and monotone
        lines.append(f"| {leg.upper()} | +{end_ns} | {gain*1e6:.3f} | {intercept*1e15:.3f} | {gain_error*1e15:.3f} | "
                     f"{residual*1e15:.3f} | {allowance*1e15:.3f} | {'PASS' if passed else 'FAIL'} |")
        if not passed:
            fails.append(f"{name}: K7 {leg.upper()} failed through +{end_ns} ns (G={gain*1e6:.3f} µA, "
                         f"gain error={gain_error*1e15:.3f} fC, residual={residual*1e15:.3f} fC, "
                         f"allowance={allowance*1e15:.3f} fC, increasing={monotone})")
            if leg == "up":
                up_failed = True

    return gains, up_failed


def grade_pulses(v, name, lines, fails):
    """Append the pulse tables and failures. Return whether UP failed a K7 fit."""
    idle_min, idle_max = v["i_pulse_idle_min"], v["i_pulse_idle_max"]
    idle = (idle_min + idle_max) / 2
    idle_uncertainty = (idle_max - idle_min) / 2
    tail_duration = (LATE_TO_NS - CHARGE_TO_NS) * 1e-9
    tail_uncertainty = idle_uncertainty * tail_duration
    current = {"up": v["i_up"], "dn": -v["i_dn"]}
    weaker = min(abs(i) for i in current.values())
    late_limit = 0.02 * weaker
    lines += [f"### {name}", "",
              (f"Before drive, idle current spans {idle_min*1e9:.4g} to {idle_max*1e9:.4g} nA. "
               f"The reference is {idle*1e9:.4g} nA with ±{idle_uncertainty*1e9:.4g} nA observed variation, "
               f"equivalent to ±{tail_uncertainty*1e15:.4g} fC over 13 ns."), "",
              ("| pins | width at VDD/2 (ps) | Q to +4 ns (fC) | I × width (fC) | Q_tail (fC) | "
               "worst-case tail magnitude (fC) | tail allowance (fC) | Q to +17 ns (fC) | "
               "late min / max (nA) | late current excursion |"),
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    short_charge = {}
    extended_charge = {}
    for leg, width, _ in pulses():
        suffix = f"{leg}_{width}"
        sign = -1 if leg == "dn" else 1
        q = sign * (v[f"q_{suffix}"] - idle * (CHARGE_TO_NS - CHARGE_FROM_NS) * 1e-9)
        tail = sign * (v[f"qtail_{suffix}"] - idle * tail_duration)
        tail_magnitude = abs(tail) + tail_uncertainty
        short_charge[leg, width] = q
        extended_charge[leg, width] = q + tail
        tail_allowance = abs(current.get(leg, weaker)) * PHASE_BUDGET_S
        reference = "—" if leg == "both" else f"{current[leg] * width * 1e3:.3f}"
        low, high = v[f"min_{suffix}"], v[f"max_{suffix}"]
        late = max(abs(low - idle), abs(high - idle)) + idle_uncertainty > late_limit
        lines.append(f"| {leg.upper()} | {width} | {q*1e15:.3f} | {reference} | "
                     f"{tail*1e15:.3f} | {tail_magnitude*1e15:.3f} | {tail_allowance*1e15:.3f} | "
                     f"{(q+tail)*1e15:.3f} | "
                     f"{low*1e9:.2f} / {high*1e9:.2f} | {'yes' if late else 'no'} |")
        if tail_magnitude > tail_allowance:
            fails.append(f"{name}: {suffix} tail charge {tail*1e15:.4g} fC with ±{tail_uncertainty*1e15:.4g} fC "
                         f"idle uncertainty exceeds ±{tail_allowance*1e15:.4g} fC")
        if late:
            fails.append(f"{name}: {suffix} late excursion beyond idle ± {late_limit*1e9:.2f} nA")

    lines += ["", ("| K7 leg | window end (ns) | G (µA) | extrapolated B (fC) | gain error over span (fC) | "
              "max residual (fC) | allowance (fC) | grade |"), "|---|---:|---:|---:|---:|---:|---:|---|"]
    gains, short_up_failed = grade_k7(short_charge, current, CHARGE_TO_NS, name, lines, fails)
    _, extended_up_failed = grade_k7(extended_charge, current, LATE_TO_NS, name, lines, fails)
    grade_periodic(v, name, lines, fails, min(gains.values()) * PHASE_BUDGET_S)
    lines.append("")
    return short_up_failed or extended_up_failed


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out")
    parser.add_argument("delay_run")
    parser.add_argument("klt_rc", type=int)
    parser.add_argument("--pulse-sweep", action="store_true", help="require all decision 0025 measurements")
    parser.add_argument("--up-open", action="store_true", help="verify the disconnected-UP negative control")
    args = parser.parse_args(argv[1:])
    out, delay_run, klt_rc = args.out, args.delay_run, args.klt_rc
    try:
        env = evidence.load(os.path.join(out, "cp.envelope.json"))
    except (OSError, ValueError):
        env = None
    lines = ["# cp-currents record", "",
             ("Charge pump (`design/cp.sch`) with `cp_bias`, VOUT held by an ideal source at 0.6 V, "
             f"{evidence.corners_of(env)}, one `klt sim` request."),
             "Simulated, never measured. Criteria K1-K6 are in `sim/cp-currents/summarize.py`.", ""]
    kdl, errs, notices = kdl_from_envelopes(delay_run)
    if env is None:
        errs.append(f"no envelope written (klt exit {klt_rc}); see cp.stderr")
    else:
        errs += evidence.basic_problems("cp", env, result_status=("fail",))
        errs += evidence.check_measurement_names("cp", env)
        notices += evidence.diagnostic_notices("cp", env)
    corners = env.get("corners", []) if env else []
    vals = [(c, evidence.mvals(c)) for c in corners]
    # The pre-0025 deck alone emits the unqualified q_up/q_dn pair. Keep its
    # documented invocation usable without awarding historical data K7 or K8.
    legacy = bool(vals) and not (args.pulse_sweep or args.up_open) and all(
        "q_up" in v and "q_dn" in v and not any(n.startswith("q_up_") for n in v) for _, v in vals)
    if legacy:
        needed = NEEDED + ["q_up", "q_dn"]
    else:
        needed = NEEDED + ["i_pulse_idle_min", "i_pulse_idle_max"]
        needed += [f"{metric}_{leg}_{w}" for leg, w, _ in pulses() for metric, *_ in ISOLATED_MEASUREMENTS]
        needed += [f"qcycle_{w}_{extension}_{cycle}" for w in LOCK_WIDTHS_PS
                   for extension in OFFSETS_PS for cycle in SAMPLED_CYCLES]
    if env and "error" not in env and not legacy and evidence.backend_of(env.get("environment")) != "batch":
        errs.append("pulse sweep requires a recorded batch backend")
    if klt_rc:
        errs.append(f"klt sim exited {klt_rc}; see cp.stderr")
    corners_file = os.path.join(out, "corners.json")
    if not os.path.exists(corners_file):
        corners_file = os.path.join(HERE, "../corners.json")
    expected = gridspec.load_reduced_set(corners_file)["units"]

    def pvt(c):
        return c.get("process"), c.get("temperature_c"), (c.get("supply_v") or {}).get("Vdd")

    if len(corners) != len(expected) or {pvt(c) for c in corners} != {pvt(c) for c in expected}:
        errs.append(f"expected one unit per reduced corner, got {[pvt(c) for c in corners]}")
    for c, v in vals:
        if c.get("status") == "error":
            errs.append(f"{c.get('corner_id', '?')}: status=error")
        missing = [n for n in needed if not isinstance(v.get(n), (int, float)) or not math.isfinite(v[n])]
        if missing:
            errs.append(f"{c.get('corner_id', '?')}: missing or nonfinite: {', '.join(missing)}")
        elif not legacy and v["i_pulse_idle_min"] > v["i_pulse_idle_max"]:
            errs.append(f"{c.get('corner_id', '?')}: inverted pulse idle current range")
    if errs:
        if notices:
            lines += ["## Simulator notices", ""] + [f"- {n}" for n in notices] + [""]
        lines += ["RESULT: NOT-RUN or incomplete (K6)", "", "Errors (verbatim):", ""]
        lines += ["    " + e for e in errs]
        Path(out, "record.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n".join(lines))
        return 6
    lines += [(f"Delay-sanity run for K_dl: `{cite(delay_run)}` "
              f"(1GHz_{{{','.join(CORNERS)}}}.envelope.json; copies in `delay-sanity/`)."), "",
              ("| corner | I_up uA | I_dn uA | mismatch | leak nA | I(Vdd) idle uA | both-on net uA | "
              "VDUMP-VOUT mV (0.3/0.6/0.9 V) | dump slope | "
              "K_dl ns/V | K_dl*I/C |"), "|" + "---|" * 11]
    fails = []
    pulse_lines = []
    up_failed = []
    dc_fails = []
    for c, v in vals:
        pr = c.get("process") or c.get("corner") or ""
        name = f"{pr}/{c.get('supply_v', {}).get('Vdd', '?')}V/{c.get('temperature_c', '?')}C"
        key = {"mos_tt": "tt", "mos_ss": "ss", "mos_ff": "ff"}.get(str(pr).split("/")[0], None)
        iu, idn = v["i_up"], -v["i_dn"]
        mean = (abs(iu) + abs(idn)) / 2
        mis = abs(abs(iu) - abs(idn)) / mean if mean else float("inf")
        slope = (v["vd_hi"] - v["vd_lo"]) / 0.6
        k = kdl.get(key)
        ratio = k * max(abs(iu), abs(idn)) / C_LOOP if k is not None else float("nan")
        if not all(5e-6 <= abs(x) <= 40e-6 for x in (iu, idn)):
            dc_fails.append(f"{name}: K1 current {iu*1e6:.1f}/{idn*1e6:.1f} uA outside 5..40 uA")
        if mis > 0.25:
            dc_fails.append(f"{name}: K2 mismatch {mis:.2f} > 0.25")
        if abs(v["i_leak"]) > 0.02 * min(abs(iu), abs(idn)):
            dc_fails.append(f"{name}: K3 leakage {v['i_leak']*1e9:.1f} nA")
        if not (ratio <= 0.1):
            dc_fails.append(f"{name}: K4 K_dl*I/C = {ratio:.3f} > 0.1")
        if not (0.8 <= slope <= 1.2):
            dc_fails.append(f"{name}: K5 dump slope {slope:.2f}")
        off = [(v['vd_lo'] - 0.3) * 1e3, (v['vd_mid'] - 0.6) * 1e3, (v['vd_hi'] - 0.9) * 1e3]
        lines.append(f"| {name} | {iu*1e6:.2f} | {idn*1e6:.2f} | {mis:.2f} | {v['i_leak']*1e9:.2f} | "
                     f"{-v['i_vdd_idle']*1e6:.1f} | {v['i_both']*1e6:.2f} | "
                     f"{off[0]:.0f}/{off[1]:.0f}/{off[2]:.0f} | {slope:.2f} | "
                     f"{(k*1e9 if k is not None else float('nan')):.2f} | {ratio:.3f} |")
        if legacy:
            pulse_lines.append(f"- {name}: UP {v['q_up']*1e15:.2f} fC (I × 300 ps = {iu*300e-12*1e15:.2f} fC), "
                               f"DN {-v['q_dn']*1e15:.2f} fC ({idn*300e-12*1e15:.2f} fC).")
        else:
            up_failed.append(grade_pulses(v, name, pulse_lines, fails))
    lines += ["", "K1–K6: " + ("FAIL" if dc_fails else "PASS") + " (pinned delay line)."]
    fails = dc_fails + fails
    if legacy:
        lines += ["", ("Historical 300 ps half-amplitude pulses (200 ps flat top). Charge is informational. "
                  "The envelope has no settled late-current windows or pulse-width sweep."), ""]
    else:
        lines += ["", "## Pulse charge (decision 0025)", "",
                  "Negative control (UP leg disconnected)." if args.up_open else "DUT with both legs connected.",
                  ("Widths are at half supply. Q through +4 ns and Q_tail subtract 5 ns and 13 ns, respectively, "
                  "of the midpoint idle current from 25–35 ns with both pins low. Tail charge and late current "
                  "must meet their limits across the full idle range. Single-leg charges are positive in the "
                  "intended direction. BOTH and the late extrema are signed into VOUT. K7 grades both window "
                  "ends. K8 integrates complete 1 GHz periods."), ""]
    lines += pulse_lines + [""]
    lines += [("K_dl is a secant between the two 1 GHz Vc points of the delay-sanity envelopes whose mid "
              "delay is nearest T; the ss line does not reach T at 1 GHz (decision 0010), so its K_dl is at the fastest-reachable end."), ""]
    lines += evidence.environment_lines({"cp": env.get("environment") or {}}) + [""]
    if notices:
        lines += ["## Simulator notices", ""] + [f"- {n}" for n in notices] + [""]
    lines += ["RESULT: " + ("PASS" if not fails else "FAIL")] + [f"- {f}" for f in fails]
    rc = 6 if fails else 0
    if args.up_open:
        detected = all(up_failed)
        lines += ["", "UP-open negative control: " + ("DETECTED" if detected else "MISSED") +
                  " (requires K7 UP failure at every reduced corner)."]
        rc = 0 if detected else 6
    Path(out, "record.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
