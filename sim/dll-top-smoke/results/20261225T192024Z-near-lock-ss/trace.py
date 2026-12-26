"""Follow each REF rise through T0-T8 and time the supervisor events.

Usage: python3 -I trace.py MANIFEST_JSON WAVEFORM_SHA256 COLLECTION_DIR > trace.json

COLLECTION_DIR holds one `klt sim -o` directory per manifest request tag
(named after it, for example `f100`). Only the ASCII waveform.raw files listed
in WAVEFORM_SHA256 (`sha256sum` format, paths relative to COLLECTION_DIR) are
read, each after its hash is checked. REF, taps, EN and LOCK are recorded by the bench as
fractions of the supply; VCTRL, RST, OVER and the timeout pulse are in volts.
Waveforms are saved every 20 ps and crossings are linearly interpolated.

"Delay" is the time from a REF rise to the T8 rise it produces, followed tap by
tap. A rise is paired with the next tap only if exactly one rise there is
strictly later and less than a period away, and that rise has no other such
predecessor. A missing or disputed pairing ends that trace.
Event and trajectory delays use the most recent REF launch at or before the
sample, even if its T8 arrival follows the sample. The delay is null before
the first REF launch or if that launch is untraced. An initially high signal
has its first assertion at t = 0.
"""

import hashlib
import json
import sys
from bisect import bisect_left, bisect_right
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
    """Carry a REF launch through uniquely matched crossings at each tap."""
    upstream = origins = ref
    untraced = []
    for tap, downstream in enumerate(taps):
        # Include every physical upstream rise, even one with no REF origin:
        # it can still be the source of a downstream rise.
        next_origins = [None] * len(downstream)
        for launch, at in zip(origins, upstream):
            if launch is None:
                continue
            first = bisect_right(downstream, at)
            later = [k for k in range(first, min(first + 2, len(downstream)))
                     if downstream[k] - at < T]
            if not later:
                untraced.append((launch, tap, "missing"))
                continue
            k = later[0]
            end = downstream[k]
            predecessors = bisect_left(upstream, end) - bisect_right(upstream, end - T)
            if len(later) > 1 or predecessors > 1:
                untraced.append((launch, tap, "ambiguous"))
            else:
                next_origins[k] = launch
        upstream, origins = downstream, next_origins

    edges = [(r, end - r) for r, end in zip(origins, upstream) if r is not None]
    return edges, sorted(untraced)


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
    edges, untraced = follow(ref, [crossings(t, w[f"v(tn{i})"], 0.5) for i in range(9)])
    delay_by_launch = dict(edges)
    delays = [d for _, d in edges]
    vc, en = w["v(vc)"], w["v(enn)"]

    def ns(x):
        return None if x is None else round(x * 1e9, 4)

    def sample(seq, times, x):
        k = bisect_right(times, x) - 1
        return seq[k] if k >= 0 else seq[0]

    def delay_at(x):
        k = bisect_right(ref, x) - 1
        return ns(delay_by_launch.get(ref[k])) if k >= 0 else None

    def vctrl_at(x):
        return round(sample(vc, t, x), 4)

    def en_at(x):
        return round(sample(en, t, x), 3)

    def events(name, half=vdd / 2):
        v = w[name]
        up = crossings(t, v, half)
        down = crossings(t, v, half, rising=False)
        card = {
            "high_at_t0": v[0] > half,
            "rise_count": len(up),
            "fall_count": len(down),
            "rise_ns": [ns(x) for x in up[:6]],
            "fall_ns": [ns(x) for x in down[:6]],
            "last_rise_ns": ns(up[-1]) if up else None,
            "high_at_end": v[-1] > half,
        }
        return card, up, down

    def first_assertion(card, up):
        return 0.0 if card["high_at_t0"] else (up[0] if up else None)

    rst, rst_up, rst_down = events("v(xdut.xdut.rst)")
    over, over_up, _ = events("v(xdut.xdut.xsup.over)")
    pt = events("v(xdut.xdut.xsup.pt)")[0]
    en_card = events("v(enn)", 0.5)[0]  # fraction of VDD
    first_over = first_assertion(over, over_up)
    first_rst = first_assertion(rst, rst_up)
    release = rst_down[0] if rst_down else None
    after = [d for r, d in edges if release is not None and r >= release]
    near = min(edges, key=lambda e: abs(e[1] - T)) if edges else None
    over_delays = [delay_at(x) for x in over_up]
    known_over_delays = [d for d in over_delays if d is not None]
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
        "edge_pairing_status": "one-to-one",
        "first_ref_ns": ns(ref[0]) if ref else None,
        "ref_edges": len(ref),
        "traced_edges": len(edges),
        "untraced_edges": len(untraced),
        "untraced_launches": [
            {"ref_ns": ns(r), "tap": f"T{tap}", "reason": reason}
            for r, tap, reason in untraced
        ],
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
        "delay_at_rst_rise_ns": [delay_at(x) for x in rst_up[:6]],
        "over_rise_ns": [ns(x) for x in over_up],
        "delay_at_over_rise_ns": over_delays,
        "vctrl_at_over_rise_v": [vctrl_at(x) for x in over_up],
        "delay_at_over_rise_range_ns": [min(known_over_delays), max(known_over_delays)] if known_over_delays else None,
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


def verified_waveforms(listing, root):
    """(tag, path) for every listed waveform, after its hash is checked."""
    out = []
    for line in Path(listing).read_text().splitlines():
        if not line.strip():
            continue
        digest, name = line.split(maxsplit=1)
        rel = Path(name.lstrip("*"))
        path = Path(root) / rel
        if not path.is_file():
            raise SystemExit(f"listed waveform is missing: {path}")
        h = hashlib.sha256()
        with path.open("rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        if h.hexdigest() != digest:
            raise SystemExit(f"sha256 mismatch: {path}")
        out.append((rel.parts[0], path))
    if not out:
        raise SystemExit(f"no waveform.raw listed in {listing}")
    return out


def main(argv):
    if len(argv) != 4:
        raise SystemExit("usage: trace.py MANIFEST_JSON WAVEFORM_SHA256 COLLECTION_DIR")
    manifest = json.loads(Path(argv[1]).read_text())
    names = state_names(manifest)
    units = {}
    for tag, raw in verified_waveforms(argv[2], argv[3]):
        unit = raw.parent.name
        name = names.get((tag, tuple(sorted(sources_of(unit).items()))))
        key = f"{tag}/{name or unit}"
        if key in units:
            raise SystemExit(f"two listed waveforms are both {key}")
        units[key] = raw
    result = {
        key: analyse(raw, VDD["_".join(raw.parent.name.split("_")[:2])])
        for key, raw in units.items()
    }
    json.dump(result, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main(sys.argv)
