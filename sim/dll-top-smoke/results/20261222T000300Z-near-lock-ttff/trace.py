"""Follow each REF rise through T0-T8 and time the supervisor events.

Usage: python3 -I trace.py ARTIFACTS_DIR > trace.json

ARTIFACTS_DIR is the `klt sim -o` directory holding the ASCII waveform.raw
files (searched recursively). REF, taps, EN and LOCK are recorded by the
bench as fractions of the supply; VCTRL, RST, OVER and the timeout pulse
are in volts.
"""

import json
import sys
from bisect import bisect_right
from pathlib import Path

T = 1e-9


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
            out.append(t[i - 1] + (level - a) / (b - a) * (t[i] - t[i - 1]))
    return out


def follow(ref, taps):
    """(REF time, REF-to-T8 delay) per traced edge. A stage that takes a
    period or more means the edge was not propagated; it is dropped."""
    out, lost = [], 0
    for r in ref:
        at = r
        for edges in taps:
            k = bisect_right(edges, at)
            if k == len(edges) or edges[k] - at >= T:
                lost += 1
                break
            at = edges[k]
        else:
            out.append((r, at - r))
    return out, lost


def analyse(path, vdd):
    w = load(path)
    t = w["time"]
    ref = crossings(t, w["v(inn)"], 0.5)
    edges, lost = follow(ref, [crossings(t, w[f"v(tn{i})"], 0.5) for i in range(9)])
    delays = [d for _, d in edges]
    near = min(edges, key=lambda e: abs(e[1] - T))
    ns = lambda x: round(x * 1e9, 4)

    def events(name):
        v = w[name]
        up = crossings(t, v, vdd / 2)
        down = crossings(t, v, vdd / 2, rising=False)
        return {
            "high_at_t0": v[0] > vdd / 2,
            "rise_count": len(up),
            "fall_count": len(down),
            "rise_ns": [ns(x) for x in up[:6]],
            "fall_ns": [ns(x) for x in down[:6]],
            "last_rise_ns": ns(up[-1]) if up else None,
            "high_at_end": v[-1] > vdd / 2,
        }

    def delay_at(x):
        k = bisect_right([r for r, _ in edges], x) - 1
        return ns(edges[k][1]) if k >= 0 else None

    rst = events("v(xdut.xdut.rst)")
    over_at = [delay_at(x) for x in crossings(t, w["v(xdut.xdut.xsup.over)"], vdd / 2)]
    over_at = [d for d in over_at if d is not None]
    return {
        "ref_edges": len(ref),
        "traced_edges": len(edges),
        "untraced_edges": lost,
        "delay_first_ns": ns(delays[0]),
        "delay_min_ns": ns(min(delays)),
        "delay_max_ns": ns(max(delays)),
        "delay_last_ns": ns(delays[-1]),
        "closest_to_T_ns": ns(near[1]),
        "closest_to_T_at_ref_ns": ns(near[0]),
        "edges_below_T": sum(d < T for d in delays),
        "edges_0p8T_to_T": sum(0.8 * T <= d <= T for d in delays),
        "delay_at_rst_rise_ns": [delay_at(x * 1e-9) for x in rst["rise_ns"]],
        "delay_at_over_rise_range_ns": (
            [min(over_at), max(over_at)] if over_at else None
        ),
        "rst": rst,
        "over": events("v(xdut.xdut.xsup.over)"),
        "timeout_pulse": events("v(xdut.xdut.xsup.pt)"),
        "lock_max_fraction": round(max(w["v(lockn)"]), 6),
        "vctrl_min_v": round(min(w["v(vc)"]), 4),
        "vctrl_max_v": round(max(w["v(vc)"]), 4),
        "vctrl_end_v": round(w["v(vc)"][-1], 4),
    }


if __name__ == "__main__":
    result = {}
    for raw in sorted(Path(sys.argv[1]).rglob("waveform.raw")):
        vdd = 1.2 if raw.parent.name.startswith("mos_tt") else 1.32
        result[raw.parent.name] = analyse(raw, vdd)
    json.dump(result, sys.stdout, indent=1)
    print()
