#!/usr/bin/env python3
"""Grade the vbp_gen DC-transfer bench (issue #356) and write record.md.

    summarize.py OUT_DIR KLT_EXIT_CODE

Reads OUT_DIR/vbp.envelope.json (one `klt sim` request, three reduced_set corners). Criteria are
those of spec/decisions/0021-delay-line-pmos-head-bias.md, fixed before any result existed:
  B1 tracking  max |VBP - (VDD - VCTRL)| over VCTRL = 0.50 .. 0.90 V (10 mV grid) <= E_LIM[corner],
               E_LIM = 5 ps / (K_dl / 8): a quarter of the 20 ps systematic spacing budget
               (spec row 4, 2 % of T at 1 GHz) divided by the per-tap delay-per-volt of
               decision 0020's cell, K_dl from its bounded-step table (the whole of K_dl
               taken to act through VBP, an upper bound on the head's share).
  B2 loading   max |i(VCTRL)| over the interval <= 10 nA: VCTRL is the loop-filter node and the
               charge pump moves it with 6.4 uA (ss) .. 18.6 uA (ff); a cell that leaks 10 nA
               costs at most 0.2 % of that.
  B3 present   every measurement has a value at every corner.
Samples outside the interval (0.94 and 0.98 V) and the supply current are reported, not graded.
Simulated, never measured. Exit 0 all pass, 6 otherwise (NOT-RUN included).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "harness"))

import evidence  # noqa: E402

# K_dl (ns/V) of decision 0020's 4x cell at 1 GHz, "Bounded-step re-grade" table; ff is the fine row.
K_DL = {"ss": 1.005, "tt": 3.158, "ff": 5.782}
BUDGET_S = 5e-12
TAPS = 8
I_LOAD_MAX = 10e-9
GRID = [0.5 + 0.04 * k for k in range(11)]
NEEDED = (["e_max", "e_min", "ic_max", "ic_min", "ivdd_mid", "vbp_o094", "vbp_o098"]
          + [f"vbp_{k}" for k in range(11)])


def e_lim(key):
    return BUDGET_S / (K_DL[key] * 1e-9 / TAPS)


def main(argv):
    out, klt_rc = argv[1], int(argv[2])
    try:
        env = evidence.load(os.path.join(out, "vbp.envelope.json"))
    except (OSError, ValueError):
        env = None
    lines = ["# vbp-bias record", "",
             "`vbp_gen` (`design/vbp_gen.sch`) with an ideal VCTRL swept 0.50 .. 0.98 V in 10 mV steps, "
             f"{evidence.corners_of(env)}, one `klt sim` request (DC sweep, ngspice). Simulated, never measured.",
             "Criteria B1-B3 are in `sim/vbp-bias/summarize.py` and `spec/decisions/0021-delay-line-pmos-head-bias.md`.", ""]
    errs = []
    if env is None:
        errs.append(f"no envelope written (klt exit {klt_rc}); see vbp.stderr")
    else:
        if env.get("error"):
            errs.append(str(env["error"].get("message", env["error"])))
        for c in env.get("corners", []):
            errs += [d.get("message", "") for d in c.get("diagnostics", []) if d.get("severity") == "error"]
    vals = [(c, evidence.mvals(c)) for c in (env.get("corners", []) if env else [])]
    if errs or not vals or any(any(v.get(n) is None for n in NEEDED) for _, v in vals):
        lines += ["RESULT: NOT-RUN or incomplete (B3)", "", "Errors (verbatim):", ""]
        lines += ["    " + e for e in (errs or ["(a measurement has no value)"])]
        open(os.path.join(out, "record.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
        print("\n".join(lines))
        return 6
    head = ("| corner | VDD | max e mV | min e mV | worst |e| mV | limit mV | i(VCTRL) max nA | I(VDD) at 0.70 V uA |")
    lines += [head, "|" + "---|" * 8]
    fails, rows = [], []
    for c, v in vals:
        pr = str(c.get("process") or "")
        key = {"mos_tt": "tt", "mos_ss": "ss", "mos_ff": "ff"}.get(pr.split("/")[0])
        vdd = c.get("supply_v", {}).get("Vdd")
        name = f"{pr}/{vdd}V/{c.get('temperature_c')}C"
        lim = e_lim(key)
        samples = [v[f"vbp_{k}"] - (vdd - x) for k, x in enumerate(GRID)]
        worst = max(abs(v["e_max"]), abs(v["e_min"]), *(abs(e) for e in samples))
        iload = max(abs(v["ic_max"]), abs(v["ic_min"]))
        if worst > lim:
            fails.append(f"{name}: B1 max |e| {worst*1e3:.1f} mV > {lim*1e3:.1f} mV")
        if iload > I_LOAD_MAX:
            fails.append(f"{name}: B2 |i(VCTRL)| {iload*1e9:.2f} nA > {I_LOAD_MAX*1e9:.0f} nA")
        lines.append(f"| {name} | {vdd} | {v['e_max']*1e3:.2f} | {v['e_min']*1e3:.2f} | {worst*1e3:.2f} | {lim*1e3:.1f} | "
                     f"{iload*1e9:.3f} | {-v['ivdd_mid']*1e6:.1f} |")
        rows.append((name, vdd, v))
    lines += ["", "VBP and tracking error e = VBP - (VDD - VCTRL) at the sample points "
              "(e in mV; the max/min above are over the whole 10 mV grid, \"worst\" also takes these samples):", "",
              "| corner | " + " | ".join(f"{x:.2f}" for x in GRID) + " | 0.94 (info) | 0.98 (info) |",
              "|" + "---|" * (len(GRID) + 3)]
    for name, vdd, v in rows:
        cells = []
        for k, x in enumerate(GRID):
            cells.append(f"{v[f'vbp_{k}']:.3f} ({(v[f'vbp_{k}'] - (vdd - x))*1e3:+.1f})")
        for tag, x in (("094", 0.94), ("098", 0.98)):
            cells.append(f"{v['vbp_o' + tag]:.3f} ({(v['vbp_o' + tag] - (vdd - x))*1e3:+.1f})")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    lines += ["", "Cells are `VBP V (e mV)`. The two right-hand columns lie above the graded interval; the "
              "cell leaves the relation there (the buffer and the amplifier run out of headroom).", ""]
    lines += ["RESULT: " + ("PASS" if not fails else "FAIL")] + [f"- {f}" for f in fails]
    open(os.path.join(out, "record.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if not fails else 6


if __name__ == "__main__":
    sys.exit(main(sys.argv))
