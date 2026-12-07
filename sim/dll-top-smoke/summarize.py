#!/usr/bin/env python3
"""Grade the dll_top smoke run and write its record.md (simulated, never measured).

    summarize.py OUT_DIR KLT_EXIT_CODE

Reads OUT_DIR/dll.envelope.json and grades each corner against gates S1-S9
below. The gates were fixed here, in sim/harness/tests/test_dll_top_smoke_summarize.py,
before the first recorded run; they are smoke gates, not spec numbers, and the
reduced corner set is never a recorded spec result (spec/decisions/0001).

Every measurement is a min, max or avg over a stated window or a REF-rise-to-
tap-N-rise delay at one REF edge, so a corner where nothing happens still
grades. When a gate fails the record names the first stage that stopped the
loop; that attribution is an order of precedence on the same measurements, not
a second simulation.

Exit 0 every gate passed at every corner, 6 a gate failed, 1 a harness fault
(no envelope, an errored corner, a diagnostic), which record.md names.
"""

import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SIM, "harness"))

import evidence  # noqa: E402

T = 1e-9                     # REF period: 1 GHz, the target
D8_CYCLES = (5, 10, 20, 40, 60, 80, 90, 100, 150, 200, 250, 297)
MEASUREMENTS = (
    "rst_min_a", "rst_min_b", "rst_min_c", "rst_min_late", "rst_max_late",
    "rst_max_20_60", "rst_max_60_120", "rst_max_120_300",
    "over_max_early", "b_up_max_early", "a_up_max_early", "a_dn_max_early", "over_max_late",
    "refm_min_late", "refm_max_late", "t8_max_late", "t8_min_late",
    "vc_max_late", "vc_min_late", "vcn_min_late", "vcn_max_late",
    "lock_min_late", "lock_max_all", "i_vdd_late",
) + tuple(f"d8_c{n}" for n in D8_CYCLES)
HIGH, LOW = 0.9, 0.1         # a digital node read as 1, as 0 (fractions of VDD); between is neither
RAIL = 0.1                   # VCTRL at least 0.1 VDD from either rail: 100 mV or more at every reduced-set corner
RIPPLE = 5e-3                # the Locked predicate's control-voltage ripple
LOCK_TOL = 0.02 * T          # the Locked predicate's tap-N tolerance (target column)
RELEASE_WINDOWS = (("rst_min_a", "5", "6"), ("rst_min_b", "6", "10"), ("rst_min_c", "10", "20"))
RESET_WINDOWS = (("rst_max_20_60", "20", "60"), ("rst_max_60_120", "60", "120"), ("rst_max_120_300", "120", "300"))


def _bit(v):
    return 1 if v >= HIGH else 0 if v <= LOW else "?"


def _ns(v):
    return f"{v * 1e9:.3f}"


def _trajectory(m):
    return ", ".join(f"{_ns(m[f'd8_c{n}'])} ns at cycle {n}" for n in D8_CYCLES)


def _release(m):
    """The first window after EN in which RST is low, as "between <a> and <b> ns"."""
    for name, a, b in RELEASE_WINDOWS:
        if m[name] < LOW:
            return f"between {a} and {b} ns"
    return None


def _reset(m):
    """The first window after 20 ns in which RST is high."""
    for name, a, b in RESET_WINDOWS:
        if m[name] > HIGH:
            return f"between {a} and {b} ns"
    return "between 20 and 300 ns"


def grade(m):
    """Gates, verdict and the first failing stage for one corner's measurements."""
    missing = [n for n in MEASUREMENTS if m.get(n) is None]
    if missing:
        return {"verdict": "NOT-GRADED", "gates": [],
                "first_failure": {"stage": "harness", "detail": "no value for " + ", ".join(missing)}}
    released = _release(m)
    d8_end = m["d8_c297"]
    checks = [
        ("S1", "RST falls within 20 ns of EN rising", released is not None),
        ("S2", "RST stays low from 20 ns to the end", m["rst_max_late"] < LOW),
        ("S3", "OVER is not asserted at power-up", m["over_max_early"] < LOW),
        ("S4", "REFM toggles after the release", m["refm_max_late"] > HIGH and m["refm_min_late"] < LOW),
        ("S5", "tap N lags REF by one period at cycle 297 (within 2 % of T)", abs(d8_end - T) <= LOCK_TOL),
        ("S6", "VCTRL is at least 0.1 VDD from both rails in the last 64 cycles",
         m["vcn_min_late"] >= RAIL and m["vcn_max_late"] <= 1 - RAIL),
        ("S7", "VCTRL moves less than 5 mV peak to peak in the last 64 cycles",
         m["vc_max_late"] - m["vc_min_late"] <= RIPPLE),
        ("S8", "tap N toggles through the last 64 cycles", m["t8_max_late"] - m["t8_min_late"] >= 0.8),
        ("S9", "LOCK is high through the last 64 cycles", m["lock_min_late"] >= HIGH),
    ]
    gates = [{"id": i, "text": t, "passed": bool(ok)} for i, t, ok in checks]
    failed = {g["id"] for g in gates if not g["passed"]}
    failure = None
    if "S3" in failed:
        samples = ", ".join(f"{k}={_bit(m[f'{k}_max_early'])}" for k in ("b_up", "a_up", "a_dn"))
        failure = {"stage": "supervisor.win_det", "detail": (
            f"OVER is asserted before EN rises, with the delay line at its minimum delay: the "
            f"power-up samples are {samples} (1, 0 in fractions of VDD; ? is neither), so "
            f"OVER = b_up & a_up & ~a_dn holds, `set` is held and RST cannot release. Tap N sits "
            f"{_ns(m['d8_c5'])} ns after REF at cycle 5.")}
    elif "S1" in failed:
        failure = {"stage": "supervisor", "detail": (
            f"OVER is clear at power-up but RST never falls in the 20 ns after EN: the minimum of "
            f"v(rst)/VDD there is {min(m[n] for n, _, _ in RELEASE_WINDOWS):.3f}, so the reset latch "
            f"was not cleared.")}
    elif "S2" in failed:
        where = _reset(m)
        if m["over_max_late"] > HIGH:
            failure = {"stage": "supervisor.win_det", "detail": (
                f"RST is released {released} and re-asserted {where}, with OVER high: the "
                f"over-delay window detector fired while the loop was still acquiring, and the "
                f"reset returned the delay line to its minimum delay. Tap N after REF: {_trajectory(m)}.")}
        else:
            failure = {"stage": "supervisor.rail_timeout", "detail": (
                f"RST is released {released} and re-asserted {where} with OVER low, so the set "
                f"came from the rail time-out, not the window detector. Tap N after REF: {_trajectory(m)}.")}
    elif "S4" in failed:
        failure = {"stage": "supervisor.refmask", "detail": (
            "RST is released but REFM never toggles, so the PFD received no reference edge.")}
    elif "S5" in failed:
        if d8_end > T:
            floor = m["d8_c5"]
            how = ("the line's minimum delay already exceeds one period at this corner"
                   if floor > T else "the loop did not bring the delay down to one period")
            failure = {"stage": "delay_line" if floor > T else "loop", "detail": (
                f"RST stays low but tap N lags REF by {_ns(d8_end)} ns at cycle 297, more than one "
                f"period: {how} ({_ns(floor)} ns at cycle 5). VCTRL is {m['vc_min_late']:.3f} to "
                f"{m['vc_max_late']:.3f} V in the last 64 cycles.")}
        else:
            failure = {"stage": "loop", "detail": (
                f"RST stays low but tap N lags REF by only {_ns(d8_end)} ns at cycle 297: the loop "
                f"did not raise the delay to one period. VCTRL is {m['vc_min_late']:.3f} to "
                f"{m['vc_max_late']:.3f} V in the last 64 cycles.")}
    elif "S6" in failed or "S7" in failed:
        failure = {"stage": "loop", "detail": (
            f"The tap delay is inside the predicate window but VCTRL is not settled: "
            f"{m['vc_min_late']:.4f} to {m['vc_max_late']:.4f} V in the last 64 cycles, "
            f"{(m['vc_max_late'] - m['vc_min_late']) * 1e3:.2f} mV peak to peak.")}
    elif "S8" in failed:
        failure = {"stage": "delay_line", "detail": (
            f"Tap N does not swing rail to rail in the last 64 cycles: v(t8)/VDD is "
            f"{m['t8_min_late']:.3f} to {m['t8_max_late']:.3f}.")}
    elif "S9" in failed:
        failure = {"stage": "lock_detector", "detail": (
            "The loop is inside the predicate window for the last 64 cycles but LOCK is not high: "
            f"LOCK reached {m['lock_max_all']:.3f} of VDD at any time in the run.")}
    return {"verdict": "FAIL" if failed else "PASS", "gates": gates, "first_failure": failure}


def _diagnostics(env):
    """(harness faults, notices) of an envelope: its error and its error-severity
    diagnostics fault the run; a warning or info, such as ngspice recovering the
    operating point by source stepping, is quoted in the record and graded."""
    if "error" in env:
        return [f"dll: {env['error'].get('code')}: {env['error'].get('message')}"], []
    if not env.get("corners"):
        return ["dll: no corners in the simulation envelope"], []
    faults, notices = [], []
    for corner in env["corners"]:
        for d in corner.get("diagnostics", []):
            text = f"{corner.get('corner_id')}: [{d.get('code')}] {d.get('message')}"
            if d.get("recovered_via"):
                text += f" (recovered via {d['recovered_via']})"
            (faults if d.get("severity") == "error" else notices).append(text)
    return faults, notices


def _identity(path):
    with open(path, "rb") as fh:
        return "sha256:" + hashlib.sha256(fh.read()).hexdigest()


def build_record(out, klt_rc):
    """Return (record lines, exit code) for the run in `out`."""
    lines = ["# dll_top smoke record", "",
             "Simulated, never measured. The DUT is the item-1 netlist `design/netlist/dll_top.spice`, closed loop, "
             "1 GHz, from the minimum-delay start (EN low for the first 5 ns). The gates are smoke gates fixed in "
             "`sim/dll-top-smoke/summarize.py` before this run, not spec numbers; the reduced corner set is never a "
             "recorded spec result (spec/decisions/0001). `VBP` is driven at VDD - VCTRL by an ideal source in the "
             "deck, because no cell of the design generates the delay line's PMOS-head bias.", ""]
    env_path = os.path.join(out, "dll.envelope.json")
    try:
        env = evidence.load(env_path)
    except (OSError, ValueError):
        env = None
    faults, notices = _diagnostics(env) if env is not None else ([], [])
    if env is None:
        faults = [f"no envelope written (klt exit {klt_rc}); see dll.stderr"]
    if faults:
        return lines + ["RESULT: NOT-RUN", "", "Harness fault (verbatim):", ""] + ["    " + p for p in faults], 1
    lines += evidence.provenance_lines(os.path.dirname(SIM), [(env_path, env)])
    if notices:
        lines += ["", "Simulator notices the envelope recorded (no error: the gates below were still graded):", ""]
        lines += [f"    - {n}" for n in notices] + [""]
    netlist = os.path.join(SIM, "..", "design", "netlist", "dll_top.spice")
    lines += [f"- DUT netlist `design/netlist/dll_top.spice`: `{_identity(netlist)}`",
              f"- deck `decks/dll_1GHz.spice`: `{_identity(os.path.join(out, 'decks', 'dll_1GHz.spice'))}`", ""]
    verdicts = []
    for corner in env["corners"]:
        m = evidence.mvals(corner)
        result = grade(m)
        verdicts.append(result["verdict"])
        supply = " ".join(f"{k} {v:g} V" for k, v in sorted((corner.get("supply_v") or {}).items()))
        lines += [f"## {corner.get('corner_id')} ({corner.get('process')}, {supply}, {corner.get('temperature_c'):g} C)", "",
                  "| gate | check | result |", "|---|---|---|"]
        lines += [f"| {g['id']} | {g['text']} | {'pass' if g['passed'] else 'FAIL'} |" for g in result["gates"]]
        lines += ["", "Normalized nodes (`*n`) are fractions of this corner's VDD. "
                  "`d8_c<N>` is tap N's N-th rising edge after REF's, at VDD/2.", "",
                  "| measurement | value |", "|---|---|"]
        lines += [f"| {k} | {m[k] * 1e9:.4g} ns |" if k.startswith("d8_") else
                  (f"| {k} (mean supply current drawn) | {abs(m[k]) * 1e3:.4g} mA |" if k == "i_vdd_late"
                   else f"| {k} | {m[k]:.4g} |")
                  for k in MEASUREMENTS if m.get(k) is not None]
        failure = result["first_failure"]
        lines += ["", f"Verdict: **{result['verdict']}**"]
        if failure:
            lines += ["", f"First failing stage: `{failure['stage']}`. {failure['detail']}"]
        lines += [""]
    code = 1 if "NOT-GRADED" in verdicts else 6 if "FAIL" in verdicts else 0
    return lines + ["RESULT: " + ("PASS" if code == 0 else ", ".join(sorted(set(verdicts))))], code


def main(argv):
    lines, code = build_record(argv[1], int(argv[2]))
    with open(os.path.join(argv[1], "record.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(ln for ln in lines if ln.startswith(("RESULT", "Verdict", "First failing", "Harness", "    "))))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
