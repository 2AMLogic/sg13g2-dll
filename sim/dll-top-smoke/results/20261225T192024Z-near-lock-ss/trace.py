"""Follow each REF rise through T0-T8 and time the supervisor events.

Usage: python3 -I trace.py MANIFEST_JSON ARTIFACTS_DIR [ARTIFACTS_DIR ...] > trace.json

Each ARTIFACTS_DIR is a `klt sim -o` directory of one manifest request tag
(named after it, for example `f100`) holding the ASCII waveform.raw files
(searched recursively). REF, taps, EN and LOCK are recorded by the bench as
fractions of the supply; VCTRL, RST, OVER and the timeout pulse are in volts.
Waveforms are saved every 20 ps and crossings are linearly interpolated.

"Delay" is the time from a REF rise to the T8 rise it produces, followed tap by
tap. A stage that takes a period or more means the edge was not propagated; that
REF edge is untraced and excluded from the delay figures. A signal that is
already high at t = 0 has its first assertion at t = 0.
"""

import json
import sys
from bisect import bisect_right
from pathlib import Path

T = 1e-9
VDD = {"mos_tt": 1.2, "mos_ff": 1.32, "mos_ss": 1.08}
SOURCES = ("vic", "vton", "vtdis", "vtre", "vtclk")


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


def number(token):
    """`1p000` -> 1.0, `n1p000` -> -1.0, `200p000`, `100000p000V` -> 200.0, 100000.0"""
    return float(token.rstrip("V").replace("p", ".").replace("n", "-"))


def sources_of(dirname):
    """The start-state source values encoded in a klt unit directory name."""
    out = {}
    for tok in dirname.split("_"):
        for key in SOURCES:
            if tok.startswith(key) and tok[len(key) : len(key) + 1] in "0123456789n":
                out[key] = number(tok[len(key) :])
    return out


def state_names(manifest):
    """(tag, ic) -> state name, aliases included."""
    own, out = {}, {}
    for req in manifest["requests"]:
        for st in req["states"]:
            own[st["name"]] = st
            out[(req["tag"], tuple(sorted(st["ic"].items())))] = st["name"]
    for req in manifest["requests"]:
        # A tag's aliases may name a start that only another tag carries.
        for alias, target in (req.get("state_aliases") or {}).items():
            st = own[target]
            out.setdefault((req["tag"], tuple(sorted(st["ic"].items()))), alias)
    return out


def analyse(path, vdd):
    w = load(path)
    t = w["time"]
    ref = crossings(t, w["v(inn)"], 0.5)
    edges, lost = follow(ref, [crossings(t, w[f"v(tn{i})"], 0.5) for i in range(9)])
    ref_t = [r for r, _ in edges]
    delays = [d for _, d in edges]
    vc, en = w["v(vc)"], w["v(enn)"]

    def ns(x):
        return None if x is None else round(x * 1e9, 4)

    def sample(seq, times, x):
        k = bisect_right(times, x) - 1
        return seq[k] if k >= 0 else seq[0]

    def delay_at(x):
        return ns(sample(delays, ref_t, x)) if delays else None

    def vctrl_at(x):
        return round(sample(vc, t, x), 4)

    def en_at(x):
        return round(sample(en, t, x), 3)

    def events(name):
        v = w[name]
        up = crossings(t, v, vdd / 2)
        down = crossings(t, v, vdd / 2, rising=False)
        card = {
            "high_at_t0": v[0] > vdd / 2,
            "rise_count": len(up),
            "fall_count": len(down),
            "rise_ns": [ns(x) for x in up[:6]],
            "fall_ns": [ns(x) for x in down[:6]],
            "last_rise_ns": ns(up[-1]) if up else None,
            "high_at_end": v[-1] > vdd / 2,
        }
        return card, up, down

    def first_assertion(card, up):
        return 0.0 if card["high_at_t0"] else (up[0] if up else None)

    rst, rst_up, rst_down = events("v(xdut.xdut.rst)")
    over, over_up, _ = events("v(xdut.xdut.xsup.over)")
    pt = events("v(xdut.xdut.xsup.pt)")[0]
    en_card = events("v(enn)")[0]
    first_over = first_assertion(over, over_up)
    first_rst = first_assertion(rst, rst_up)
    release = rst_down[0] if rst_down else None
    after = [d for r, d in edges if release is not None and r >= release]
    near = min(edges, key=lambda e: abs(e[1] - T)) if edges else None
    over_delays = [delay_at(x) for x in over_up]
    over_delays = [d for d in over_delays if d is not None]
    rst_v, over_v = w["v(xdut.xdut.rst)"], w["v(xdut.xdut.xsup.over)"]
    trajectory = []
    for want in range(0, int(round(t[-1] * 1e9)) + 1, 50):
        k = bisect_right(t, want * 1e-9) - 1
        if k < 0:
            continue
        trajectory.append({
            "t_ns": ns(t[k]),
            "delay_ns": delay_at(t[k]),
            "vctrl_v": round(vc[k], 4),
            "rst": rst_v[k] > vdd / 2,
            "over": over_v[k] > vdd / 2,
        })
    return {
        "ref_edges": len(ref),
        "traced_edges": len(edges),
        "untraced_edges": lost,
        "delay_first_ns": ns(delays[0]) if delays else None,
        "delay_min_ns": ns(min(delays)) if delays else None,
        "delay_max_ns": ns(max(delays)) if delays else None,
        "delay_last_ns": ns(delays[-1]) if delays else None,
        "closest_to_T_ns": ns(near[1]) if near else None,
        "closest_to_T_at_ref_ns": ns(near[0]) if near else None,
        "edges_below_T": sum(d < T for d in delays),
        "edges_0p8T_to_T": sum(0.8 * T <= d <= T for d in delays),
        "edges_at_or_above_T": sum(d >= T for d in delays),
        "delay_max_after_rst_release_ns": ns(max(after)) if after else None,
        "first_over_ns": ns(first_over),
        "delay_at_first_over_ns": delay_at(first_over) if first_over is not None else None,
        "vctrl_at_first_over_v": vctrl_at(first_over) if first_over is not None else None,
        "en_at_first_over": en_at(first_over) if first_over is not None else None,
        "first_rst_ns": ns(first_rst),
        "delay_at_first_rst_ns": delay_at(first_rst) if first_rst is not None else None,
        "vctrl_at_first_rst_v": vctrl_at(first_rst) if first_rst is not None else None,
        "en_at_first_rst": en_at(first_rst) if first_rst is not None else None,
        "rst_first_fall_ns": ns(release),
        "delay_at_rst_rise_ns": [delay_at(x * 1e-9) for x in rst["rise_ns"]],
        "over_rise_ns": [ns(x) for x in over_up],
        "delay_at_over_rise_ns": over_delays,
        "vctrl_at_over_rise_v": [vctrl_at(x) for x in over_up],
        "delay_at_over_rise_range_ns": [min(over_delays), max(over_delays)] if over_delays else None,
        "rst": rst,
        "over": over,
        "timeout_pulse": pt,
        "rst_max_v": round(max(rst_v), 4),
        "over_max_v": round(max(over_v), 4),
        "timeout_pulse_max_v": round(max(w["v(xdut.xdut.xsup.pt)"]), 4),
        "en": en_card,
        "lock_max_fraction": round(max(w["v(lockn)"]), 6),
        "lock_end_fraction": round(w["v(lockn)"][-1], 6),
        "vctrl_t0_v": round(vc[0], 4),
        "vctrl_min_v": round(min(vc), 4),
        "vctrl_max_v": round(max(vc), 4),
        "vctrl_end_v": round(vc[-1], 4),
        "trajectory": trajectory,
    }


def main(argv):
    manifest = json.loads(Path(argv[1]).read_text())
    names = state_names(manifest)
    result = {}
    for d in argv[2:]:
        d = Path(d)
        for raw in sorted(d.rglob("waveform.raw")):
            unit = raw.parent.name
            corner = "_".join(unit.split("_")[:2])
            name = names.get((d.name, tuple(sorted(sources_of(unit).items()))))
            result[f"{d.name}/{name or unit}"] = analyse(raw, VDD[corner])
    json.dump(result, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main(sys.argv)
