"""Attribute PFD pulses to launched REF edges on a nominal ss rest probe."""

import argparse
import csv
import gzip
import json
import math
from bisect import bisect_left, bisect_right
from itertools import pairwise
from pathlib import Path

T = 1e-9
HALF = 0.54
TOP = "xdut.xdut."
SUP = TOP + "xsup."
CURRENT = "i(@r.xdut.xdut.xlf.xc1.r1[i])"


def crossings(t, v, level, rising=True):
    out = []
    for i in range(1, len(v)):
        a, b = v[i - 1], v[i]
        if (a < level <= b) if rising else (a >= level > b):
            out.append(t[i - 1] + (level - a) / (b - a) * (t[i] - t[i - 1]))
    return out


def trace_arrivals(ref, taps, period):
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
                     if downstream[k] - at < period]
            if not later:
                untraced.append((launch, tap, "missing"))
                continue
            k = later[0]
            end = downstream[k]
            predecessors = bisect_left(upstream, end) - bisect_right(upstream, end - period)
            if len(later) > 1 or predecessors > 1:
                untraced.append((launch, tap, "ambiguous"))
            else:
                next_origins[k] = launch
        upstream, origins = downstream, next_origins

    arrivals = {r: end for r, end in zip(origins, upstream) if r is not None}
    return arrivals, sorted(untraced)


def follow(ref, taps, period=T):
    """Launch/delay pairs, in the form used by the archived 1 GHz tracer."""
    arrivals, losses = trace_arrivals(ref, taps, period)
    return [(r, end - r) for r, end in arrivals.items()], losses


def read_waveform(stream):
    """Read the vectors of an ASCII ngspice raw file from a binary stream."""
    names = []
    for line in stream:
        if line.startswith(b"Values:"):
            break
        fields = line.split()
        if len(fields) == 3 and fields[0].isdigit():
            names.append(fields[1].decode())
    else:
        raise ValueError("missing waveform values")

    tokens = stream.read().split()
    width = 1 + len(names)  # Each time point begins with its ordinal.
    if not names or len(tokens) % width:
        raise ValueError("incomplete waveform vectors")
    return {name: list(map(float, tokens[i + 1 :: width])) for i, name in enumerate(names)}


def load(path):
    with open(path, "rb") as stream:
        return read_waveform(stream)


def sample(t, wave, when):
    if when < t[0] or when > t[-1]:
        raise ValueError("sample outside the saved waveform")
    i = bisect_left(t, when)
    if t[i] == when:
        return wave[i]
    return wave[i - 1] + (wave[i] - wave[i - 1]) * (when - t[i - 1]) / (t[i] - t[i - 1])


def segment(t, wave, a, b):
    lo, hi = bisect_right(t, a), bisect_left(t, b)
    return [a, *t[lo:hi], b], [sample(t, wave, a), *wave[lo:hi], sample(t, wave, b)]


def charge(t, current, a, b):
    times, values = segment(t, current, a, b)
    return sum(
        (y1 + y2) * (t2 - t1) / 2 for t1, t2, y1, y2 in zip(times, times[1:], values, values[1:])
    )


def write_excerpt(path, wave, intervals):
    """Keep original solver samples and vector names in the selected windows."""
    t = wave["time"]
    if any(not t[0] * 1e9 <= start < end <= t[-1] * 1e9 for start, end in intervals):
        raise ValueError("invalid excerpt window")
    if any(first[1] >= second[0] for first, second in pairwise(intervals)):
        raise ValueError("excerpt windows must be disjoint and ordered")
    with gzip.open(path, "wt", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(wave)
        for start, end in intervals:
            lo, hi = bisect_left(t, start * 1e-9), bisect_right(t, end * 1e-9)
            writer.writerows(zip(*(values[lo:hi] for values in wave.values())))


def matched(origins, stages):
    """Index unique physical endpoints by launch, with original timestamps."""
    pairs, _ = trace_arrivals(origins, stages, T)
    return pairs


def pulse_at(edge, rises, falls):
    """High pulse containing this reset assertion, with two observed edges."""
    i = bisect_right(rises, edge) - 1
    if i < 0:
        return None
    j = bisect_right(falls, rises[i])
    if j >= len(falls) or falls[j] <= edge:
        return None
    return rises[i], falls[j]


def first_between(edges, start, stop):
    i = bisect_right(edges, start)
    return edges[i] if i < len(edges) and edges[i] < stop else None


def analyse(w, stop_ns):
    t = w["time"]
    if not t or any(b <= a for a, b in pairwise(t)):
        raise ValueError("expected strictly increasing transient times")
    if not math.isclose(t[-1], stop_ns * 1e-9, rel_tol=1e-8, abs_tol=1e-15):
        raise ValueError(f"waveform ends at {t[-1] * 1e9:g} ns, expected {stop_ns:g} ns")
    if any(len(v) != len(t) or not all(map(math.isfinite, v)) for v in w.values()):
        raise ValueError("incomplete or nonfinite waveform")

    def edges(node, level=HALF, rising=True):
        return crossings(t, w[f"v({node})"], level, rising)

    refs = edges("inn", 0.5)
    ordinal = {edge: i for i, edge in enumerate(refs)}
    taps = [edges(f"tn{i}", 0.5) for i in range(9)]
    arrivals = matched(refs, taps)
    launches = {end: start for start, end in arrivals.items()}
    refm = edges(TOP + "refm")
    up, dn = edges(TOP + "up"), edges(TOP + "dn")
    fall_up, fall_dn = (edges(TOP + pin, rising=False) for pin in ("up", "dn"))
    rstp = edges(TOP + "xpfd.reset")
    masked, raised = matched(refs, [refm]), matched(refm, [up])
    feedback = {end: start for start, end in matched(taps[-1], [dn]).items()}
    pump_current = w.get("i(v.xdut.xdut.vcp)")
    rows = []
    for r, end in pairwise(refs):
        row = {
            "ref_ns": r * 1e9,
            "delay_ns": (arrivals[r] - r) * 1e9 if r in arrivals else None,
            "vc_v": sample(t, w["v(vc)"], r),
            "filter_fC": None,
            "refm_ns": None,
            "fb_ns": None,
            "fb_launch_ns": None,
            "periods_back": None,
            "fb_minus_refm_ps": None,
            "up_rise_ns": None,
            "dn_rise_ns": None,
            "pfd_reset_ns": None,
            "up_ps": None,
            "dn_ps": None,
            "pair": "",
        }
        if pump_current is not None:
            row["pump_fC"] = None
        for term in ("a_up", "a_dn_n", "b_up"):
            row[term + "_v"] = sample(t, w[f"v({SUP}xwin.{term})"], r)
        rows.append(row)
        if abs(end - r - T) > 0.05 * T:
            row["pair"] = "clock gap"
            continue
        row["filter_fC"] = charge(t, w[CURRENT], r, end) * 1e15
        if pump_current is not None:
            row["pump_fC"] = charge(t, pump_current, r, end) * 1e15
        if r not in masked:
            row["pair"] = "no unique masked REF"
            continue
        m = masked[r]
        row["refm_ns"] = m * 1e9
        if m not in raised:
            row["pair"] = "no unique UP rise"
            continue
        u = raised[m]
        # A common reset must actually find both lane outputs asserted.
        i = bisect_right(rstp, u)
        if i == len(rstp) or rstp[i] - u >= T:
            row["pair"] = "missing reset"
            continue
        pu, pd = pulse_at(rstp[i], up, fall_up), pulse_at(rstp[i], dn, fall_dn)
        if pu is None or pu[0] != u or pd is None or pd[0] not in feedback:
            row["pair"] = "unresolved lane at reset"
            continue
        if any(bisect_left(rstp, b) - bisect_left(rstp, a) != 1 for a, b in (pu, pd)):
            row["pair"] = "pulse spans multiple resets"
            continue
        fb = feedback[pd[0]]
        row.update(
            fb_ns=fb * 1e9,
            fb_minus_refm_ps=(fb - m) * 1e12,
            up_rise_ns=u * 1e9,
            dn_rise_ns=pd[0] * 1e9,
            pfd_reset_ns=rstp[i] * 1e9,
            up_ps=(pu[1] - u) * 1e12,
            dn_ps=(pd[1] - pd[0]) * 1e12,
        )
        if fb not in launches:
            row["pair"] = "untraced FB launch"
            continue
        launch = launches[fb]
        row.update(
            fb_launch_ns=launch * 1e9, periods_back=ordinal[r] - ordinal[launch], pair="unique"
        )
    events = {}
    for node, level in [
        (TOP + "rst", HALF),
        (SUP + "over", HALF),
        (SUP + "near", HALF),
        (SUP + "pt", HALF),
        ("lockn", 0.5),
        (TOP + "fault_n", HALF),
    ]:
        if node == TOP + "fault_n" and f"v({node})" not in w:
            continue
        v = w[f"v({node})"]
        events[node] = {
            "initial_v": v[0],
            "min_v": min(v),
            "max_v": max(v),
            "rises_ns": [s * 1e9 for s in edges(node, level)],
            "falls_ns": [s * 1e9 for s in edges(node, level, False)],
        }
    counts = {}
    for row in rows:
        counts[row["pair"]] = counts.get(row["pair"], 0) + 1
    # A release-to-REFM time limit alone does not count skipped raw edges.
    # Stop each observation at the next reset, even if the clock is quiet.
    refm_origin = {end: start for start, end in masked.items()}
    resets = [*edges(TOP + "rst"), math.inf]
    releases = []
    for at in edges(TOP + "rst", rising=False):
        stop = resets[bisect_right(resets, at)]
        r, m, fb = (first_between(seq, at, stop) for seq in (refs, refm, taps[-1]))
        source = refm_origin.get(m)
        skipped = ordinal[source] - ordinal[r] if r is not None and source is not None else None
        releases.append(
            {
                "release_ns": at * 1e9,
                "first_ref_ns": r * 1e9 if r is not None else None,
                "first_refm_ns": m * 1e9 if m is not None else None,
                "first_refm_launch_ns": source * 1e9 if source is not None else None,
                "raw_rises_skipped": skipped if skipped is not None and skipped >= 0 else None,
                "first_fb_ns": fb * 1e9 if fb is not None else None,
            }
        )
    return rows, {
        "stop_ns": t[-1] * 1e9,
        "ref_rises": len(refs),
        "untraced_ref_ns": [r * 1e9 for r in refs if r not in arrivals],
        "pair_counts": counts,
        "events": events,
        "reset_releases": releases,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("waveform", type=Path)
    parser.add_argument("cycles", type=Path)
    parser.add_argument("summary", type=Path)
    parser.add_argument("--stop-ns", type=float, required=True)
    parser.add_argument("--excerpt", type=Path, help="compressed CSV of selected raw samples")
    parser.add_argument(
        "--window-ns", type=float, nargs=2, action="append", metavar=("START", "END")
    )
    args = parser.parse_args()
    if bool(args.excerpt) != bool(args.window_ns):
        parser.error("--excerpt and --window-ns must be used together")
    wave = load(args.waveform)
    rows, summary = analyse(wave, args.stop_ns)
    if not rows:
        parser.error("no complete REF cycle")
    with args.cycles.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    args.summary.write_text(json.dumps(summary, indent=2) + "\n")
    if args.excerpt:
        write_excerpt(args.excerpt, wave, args.window_ns)
