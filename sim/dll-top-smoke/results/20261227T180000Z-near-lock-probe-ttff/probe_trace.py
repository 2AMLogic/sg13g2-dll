"""Read the #477 win_det sampler probe: what the three OVER terms saw at
each REF rise, and when OVER asserted.

Usage: python3 -I probe_trace.py COLLECTED_DIR [--windows OUT_DIR] > probe_trace.json

COLLECTED_DIR is a `klt sim -o` directory (searched recursively for the ASCII
waveform.raw files). For every REF rise the tracer records, relative to that
rise: the T4 and T8 edges around it (negative = before the rise), the delay
of the launch at that rise (the `delay_ps` field), the levels of `b_up`, `a_up` and `a_dn_n` just
before it and their transitions after it, and the OVER transitions. The
assertions list the REF rise that each OVER rise follows, with the `b_up`
master internals. For the preceding launch sampled by REF, use the T8
crossing before REF and the preceding row's launch, as in probe_table.py.
Taps, REF and the sampler outputs are recorded by the
bench as fractions of the supply; VCTRL, RST, OVER and the supervisor nodes
are in volts. Waveforms are saved at the solver's steps (20 ps at most;
`step_ps_max`), crossings are linearly interpolated.
"""

import argparse
import csv
import json
import sys
from bisect import bisect_left, bisect_right
from pathlib import Path

T = 1e-9
WIN = "xdut.xdut.xsup.xwin"
SUP = "xdut.xdut.xsup"
v = lambda node: f"v({node})"
TERMS = ("b_up", "a_up", "a_dn_n")
MASTER = ("xbup.dn", "xbup.ckb", "xbup.qmb", "xbup.qm", "xbup.ckd")
WINDOW_COLS = [
    "v(inn)",
    "v(tn4)",
    "v(tn8)",
    v(f"{WIN}.xbup.dn"),
    v(f"{WIN}.xbup.ckb"),
    v(f"{WIN}.xbup.qmb"),
    v(f"{WIN}.xbup.qm"),
    v(f"{WIN}.xbup.ckd"),
    v(f"{WIN}.b_up"),
    v(f"{WIN}.a_up"),
    v(f"{WIN}.a_dn_n"),
    v(f"{WIN}.over_n"),
    v(f"{SUP}.over"),
    v(f"{SUP}.set"),
    v("xdut.xdut.rst"),
    "v(vc)",
]


def load(path):
    with open(path) as f:
        names = []
        for line in f:
            if line.startswith("Values:"):
                break
            p = line.split()
            if len(p) == 3 and p[0].isdigit():
                names.append(p[1])
        tok = f.read().split()
    n = len(names) + 1
    return {m: [float(x) for x in tok[i + 1 :: n]] for i, m in enumerate(names)}


def crossings(t, v, level, rising=True):
    out = []
    for i in range(1, len(v)):
        a, b = v[i - 1], v[i]
        if (a < level <= b) if rising else (a >= level > b):
            out.append(t[i - 1] + (level - a) / (b - a) * (t[i - 1 + 1] - t[i - 1]))
    return out


def around(edges, lo, hi, origin=None):
    """Edges in [lo, hi), in ps relative to origin (default lo)."""
    origin = lo if origin is None else origin
    return [round((e - origin) * 1e12, 1) for e in edges[bisect_left(edges, lo) : bisect_left(edges, hi)]]


def first(edges, lo, hi, origin=None):
    a = around(edges, lo, hi, origin)
    return a[0] if a else None


def level_before(t, v, x, vdd):
    return v[max(bisect_right(t, x) - 1, 0)] > vdd / 2


def slew(t, v, a, b, rising, limit=3):
    ra = crossings(t, v, a, rising=rising)
    rb = crossings(t, v, b, rising=rising)
    return [round((y - x) * 1e12, 1) for x, y in zip(ra, rb)][:limit]


def supply_of(name):
    """VDD of a unit directory name; only the probe's two corners are known."""
    for prefix, suffix, vdd in (("mos_tt_Vdd1p200_", "_27C", 1.2), ("mos_ff_Vdd1p320_", "_n40C", 1.32)):
        if name.startswith(prefix) and name.endswith(suffix):
            return vdd
    raise ValueError(f"not a tt 1.20 V 27 C or ff 1.32 V -40 C probe unit: {name}")


def analyse(path, vdd, windows=None):
    w = load(path)
    t = w["time"]
    ref = crossings(t, w["v(inn)"], 0.5)
    edges = {k: (crossings(t, w[f"v(tn{k})"], 0.5), crossings(t, w[f"v(tn{k})"], 0.5, rising=False)) for k in range(9)}
    term = {n: (crossings(t, w[v(f"{WIN}.{n}")], vdd / 2), crossings(t, w[v(f"{WIN}.{n}")], vdd / 2, rising=False)) for n in TERMS}
    over = (crossings(t, w[v(f"{SUP}.over")], vdd / 2), crossings(t, w[v(f"{SUP}.over")], vdd / 2, rising=False))
    master = {n: (crossings(t, w[v(f"{WIN}.{n}")], vdd / 2), crossings(t, w[v(f"{WIN}.{n}")], vdd / 2, rising=False)) for n in MASTER}
    end = t[-1]
    ns = lambda x: round(x * 1e9, 4)
    rows, assertions = [], []
    for k, r in enumerate(ref):
        row = {"ref_edge": k + 1, "ref_ns": ns(r)}
        for name, (rise, fall) in (("t4", edges[4]), ("t8", edges[8])):
            row[f"{name}_rise_before_ps"] = first(rise, r - T / 2, r, r)
            row[f"{name}_fall_before_ps"] = first(fall, r - T / 2, r, r)
            row[f"{name}_rise_after_ps"] = first(rise, r, r + T / 2)
            row[f"{name}_fall_after_ps"] = first(fall, r, r + T / 2)
        d8 = first(edges[8][0], r, r + T)
        d4 = first(edges[4][0], r, r + T)
        row["delay_ps"] = d8
        row["t4_rise_ps"] = d4
        row["t4_minus_half_delay_ps"] = round(d4 - d8 / 2, 1) if d4 is not None and d8 is not None else None
        for n in TERMS:
            row[f"{n}_before"] = level_before(t, w[v(f"{WIN}.{n}")], r, vdd)
            row[f"{n}_rise_after_ps"] = around(term[n][0], r, r + T)
            row[f"{n}_fall_after_ps"] = around(term[n][1], r, r + T)
        row["over_before"] = level_before(t, w[v(f"{SUP}.over")], r, vdd)
        row["over_rise_after_ps"] = around(over[0], r, r + T)
        row["over_fall_after_ps"] = around(over[1], r, r + T)
        row["rst_v"] = round(w["v(xdut.xdut.rst)"][bisect_right(t, r) - 1], 4)
        row["vctrl_v"] = round(w["v(vc)"][bisect_right(t, r) - 1], 4)
        rows.append(row)
        for o in over[0]:
            if r <= o < r + T:
                a = {key: row[key] for key in row}
                a["over_rise_ns"] = ns(o)
                a["t4_fall_offset_ps"] = row["t4_fall_before_ps"] if row["t4_fall_before_ps"] is not None else row["t4_fall_after_ps"]
                fall_offset = a["t4_fall_offset_ps"]
                a["t4_fall_lead_ps"] = -fall_offset if fall_offset is not None else None
                a["t8_rise_lead_ps"] = -row["t8_rise_before_ps"] if row["t8_rise_before_ps"] is not None else None
                i0, i1 = bisect_right(t, r), bisect_right(t, r + 0.4e-9)
                qm = w[v(f"{WIN}.xbup.qm")][i0:i1]
                k_min = min(range(len(qm)), key=lambda j: qm[j])
                a["qm_min_v"] = round(qm[k_min], 3)
                a["qm_min_at_ps"] = round((t[i0 + k_min] - r) * 1e12, 1)
                a["qmb_max_v"] = round(max(w[v(f"{WIN}.xbup.qmb")][i0:i1]), 3)
                for n in MASTER:
                    a[f"{n}_rise_after_ps"] = around(master[n][0], r, r + T / 2)
                    a[f"{n}_fall_after_ps"] = around(master[n][1], r, r + T / 2)
                    a[f"{n}_rise_before_ps"] = first(master[n][0], r - T / 2, r, r)
                    a[f"{n}_fall_before_ps"] = first(master[n][1], r - T / 2, r, r)
                assertions.append(a)
                if windows is not None:
                    write_window(w, t, r, vdd, windows / f"{path.parent.name[:6]}_edge{k + 1}.csv")
    taps = {}
    for k in range(9):
        offs = [around(edges[k][0], r, r + T) for r in ref]
        offs = [o[0] for o in offs if o]
        taps[f"T{k}"] = {
            "rise_after_ref_ps_first": offs[0] if offs else None,
            "rise_after_ref_ps_min": min(offs) if offs else None,
            "rise_after_ref_ps_max": max(offs) if offs else None,
            "rise_after_ref_ps_last": offs[-1] if offs else None,
            "rise_10_90_ps": slew(t, w[f"v(tn{k})"], 0.1, 0.9, True, 1),
            "fall_90_10_ps": slew(t, w[f"v(tn{k})"], 0.9, 0.1, False, 1),
        }
    return {
        "vdd_v": vdd,
        "points": len(t),
        "step_ps_min": round(min(b - a for a, b in zip(t, t[1:])) * 1e12, 3),
        "step_ps_max": round(max(b - a for a, b in zip(t, t[1:])) * 1e12, 3),
        "end_ns": ns(end),
        "ref_rises": len(ref),
        "ref_rise_10_90_ps": slew(t, w["v(inn)"], 0.1, 0.9, True, 1),
        "taps": taps,
        "over_rises_ns": [ns(x) for x in over[0]],
        "over_falls_ns": [ns(x) for x in over[1]],
        "rst_rises_ns": [ns(x) for x in crossings(t, w["v(xdut.xdut.rst)"], vdd / 2)],
        "rst_falls_ns": [ns(x) for x in crossings(t, w["v(xdut.xdut.rst)"], vdd / 2, rising=False)],
        "rst_end_v": round(w["v(xdut.xdut.rst)"][-1], 4),
        "over_end_v": round(w[v(f"{SUP}.over")][-1], 4),
        "vctrl_end_v": round(w["v(vc)"][-1], 4),
        "assertions": assertions,
        "per_edge": rows,
    }


def write_window(w, t, r, vdd, path):
    i0, i1 = bisect_right(t, r - 0.3e-9), bisect_right(t, r + 0.4e-9)
    with open(path, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["t_minus_ref_ps"] + [c[2:-1].rsplit(".", 1)[-1] for c in WINDOW_COLS])
        for i in range(i0, i1):
            wr.writerow([round((t[i] - r) * 1e12, 1)] + [round(w[c][i], 4) for c in WINDOW_COLS])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("collected", type=Path)
    ap.add_argument("--windows", type=Path, help="also write one CSV of the sampler window per assertion here")
    args = ap.parse_args()
    waveforms = sorted(args.collected.rglob("waveform.raw"))
    if not waveforms:
        ap.error(f"no waveform.raw files in {args.collected}")
    if args.windows:
        args.windows.mkdir(parents=True, exist_ok=True)
    result = {}
    for raw in waveforms:
        result[raw.parent.name] = analyse(raw, supply_of(raw.parent.name), args.windows)
    json.dump(result, sys.stdout, indent=1)
    print()
