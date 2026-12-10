#!/usr/bin/env python3
"""Write record.md for a delay-closure run: per corner and candidate, REF -> tap delay vs VCTRL.

  summarize.py OUT_DIR KLT_EXIT_CODE
Reads OUT_DIR/closure.envelope.json and OUT_DIR/candidates.json. Simulated, never measured.
Exit 0 written, 1 harness fault (no envelope or an errored corner). Stdlib only.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_deck import VC_FRAC, CYCLE  # noqa: E402

T = 1e-9          # period
LIMIT = 0.833e-9  # spec row 2 lower end of the delay span (0004)
ICP_UA = {"mos_ss": 6.44, "mos_tt": 11.07, "mos_ff": 18.55}   # spec/decisions/0020 K4 table
MARGIN_V = 0.1    # locked VCTRL margin from each rail


def cross(xs, ys, level):
    """x where the piecewise-linear y(x) equals `level`, or None (xs strictly monotonic)."""
    for (x0, y0), (x1, y1) in zip(zip(xs, ys), zip(xs[1:], ys[1:])):
        if (y0 - level) * (y1 - level) <= 0 and y0 != y1:
            return x0 + (level - y0) * (x1 - x0) / (y1 - y0)
    return None


def area_um2(top_text, edits):
    """Sum of W*L*m over the devices of the 9 delay cells and 9 tap buffers of the delay line (um^2, schematic estimate)."""
    import re
    from make_deck import subckt_block, apply_widths
    total = 0.0
    for sub, n in (("delay_cell", 9), ("tap_buffer", 9)):
        b = subckt_block(top_text, sub)
        if sub in edits:
            b = apply_widths(b, edits[sub])
        a = 0.0
        for w, l in re.findall(r"^X\S+ .* w=([\d.]+)u l=([\d.]+)u", b, re.M):
            a += float(w) * float(l)
        total += a * n
    return total


def main(out, rc):
    env_path = os.path.join(out, "closure.envelope.json")
    L = ["# delay-closure record (#357)", "",
         "Simulated, never measured. Open loop: VBN = VCTRL from an ideal source, VBP from the committed `vbp_gen`, "
         f"REF 1 GHz 50 % duty 100 ps edges, 20 fF on every tap, delay read at REF's rising edge #{CYCLE} at VDD/2. "
         "Reduced corner set only (spec/decisions/0001): a diagnostic, not a recorded spec result.", ""]
    if not os.path.exists(env_path):
        open(os.path.join(out, "record.md"), "w").write("\n".join(L + [f"RESULT: NOT-RUN (klt exit {rc})"]) + "\n")
        return 1
    env = json.load(open(env_path))
    cands = json.load(open(os.path.join(out, "candidates.json")))
    top = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "design", "netlist", "dll_top.spice")).read()
    L += ["Device area of the delay line (9 cells + 9 tap buffers, sum W x L, schematic estimate, not layout):", "",
          "| candidate | cell edits | area (um^2) |", "|---|---|---|"]
    for cand in cands:
        L.append(f"| {cand['name']} | `{json.dumps(cand.get('edits', {}))}` | {area_um2(top, cand.get('edits', {})):.2f} |")
    L.append("")
    bad = [c.get("corner_id") for c in env.get("corners", []) if c.get("status") == "errored"]
    for c in env.get("corners", []):
        m = {x["name"]: x["value"] for x in c["measurements"]}
        vdd = float(c["supply_v"]["Vdd"]) if isinstance(c["supply_v"], dict) else float(c["supply_v"])
        vcs = [f * vdd for f in VC_FRAC]
        L += [f"## {c['corner_id']}", ""]
        L += ["| candidate | " + " | ".join(f"d8 @ Vc={v:.2f}" for v in vcs) + " | min d8 (ns) | < 0.833 | Vc at 1.000 ns | in margin |",
              "|---|" + "---|" * (len(vcs) + 4)]
        for k, cand in enumerate(cands):
            d8 = [m.get(f"d8_c{k}_v{i}") for i in range(len(vcs))]
            d0 = [m.get(f"d0_c{k}_v{i}") for i in range(len(vcs))]
            ok = all(x is not None for x in d8)
            row = " | ".join("n/a" if x is None else f"{x*1e9:.3f}" for x in d8)
            if ok:
                xs, ys = vcs[::-1], d8[::-1]          # ascending Vc
                vc1 = cross(xs, ys, T)
                lo, hi = MARGIN_V, vdd - MARGIN_V
                inm = vc1 is not None and lo <= vc1 <= hi
                L.append(f"| {cand['name']} | {row} | {min(d8)*1e9:.3f} | {'yes' if min(d8) < LIMIT else 'no'} | "
                         f"{'none' if vc1 is None else f'{vc1:.3f} V'} | {'yes' if inm else 'no'} |")
            else:
                L.append(f"| {cand['name']} | {row} | n/a | n/a | n/a | n/a |")
        # bounded-step (0008 K4) secant on this open-loop REF->T8 grid: the adjacent Vc pair whose mean delay
        # is closest to 1 ns, K_dl = |dd8/dVc|, times the larger charge-pump current of spec 0020 (the
        # present pump), over C_loop = 1 pF. Limit 0.1. A coarse open-loop proxy for 0020's T0->T8 grader.
        L += ["", "Bounded step K4 proxy (limit 0.1; larger CP current " + f"{ICP_UA.get(c['process'], '?')} uA at this corner, 1 pF):", "",
              "| candidate | Vc pair (V) | K_dl (ns/V) | K4 |", "|---|---|---|---|"]
        for k, cand in enumerate(cands):
            d8 = [m.get(f"d8_c{k}_v{i}") for i in range(len(vcs))]
            best = None
            for i in range(len(vcs) - 1):
                if d8[i] is None or d8[i + 1] is None:
                    continue
                mean = (d8[i] + d8[i + 1]) / 2
                if best is None or abs(mean - T) < best[0]:
                    best = (abs(mean - T), i)
            if best is None:
                L.append(f"| {cand['name']} | n/a | n/a | n/a |")
                continue
            i = best[1]
            kdl = abs(d8[i + 1] - d8[i]) / (vcs[i] - vcs[i + 1]) * 1e9
            k4 = kdl * ICP_UA.get(c["process"], float("nan")) / 1000.0
            L.append(f"| {cand['name']} | {vcs[i+1]:.2f}-{vcs[i]:.2f} | {kdl:.3f} | {k4:.4f} {'PASS' if k4 <= 0.1 else 'FAIL'} |")
        L += ["", "Mean tap step, (T8 - T0)/8, ps, at each Vc:", "",
              "| candidate | " + " | ".join(f"Vc={v:.2f}" for v in vcs) + " |", "|---|" + "---|" * len(vcs)]
        for k, cand in enumerate(cands):
            st = []
            for i in range(len(vcs)):
                a, b = m.get(f"d8_c{k}_v{i}"), m.get(f"d0_c{k}_v{i}")
                st.append("n/a" if a is None or b is None else f"{(a-b)/8*1e12:.1f}")
            L.append(f"| {cand['name']} | " + " | ".join(st) + " |")
        L.append("")
    if bad:
        L += ["Errored corners: " + ", ".join(map(str, bad)), ""]
    open(os.path.join(out, "record.md"), "w").write("\n".join(L) + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2])))
