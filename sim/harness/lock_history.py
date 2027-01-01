"""Row 8 launch delays and row 12 on the loaded LOCK pin, from the first sample."""

import gzip
import math
from bisect import bisect_left, bisect_right
from collections import deque
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

from waveform import (REF_TOL_S, check_grid, check_ref_train, check_supply, check_waveform_start,
                      crossings, read_waveform, sample, trace_arrivals)

# T0 is a separate buffered copy of REF. The eight delay stages drive T1..T8.
TAPS = [f"v(tn{i})" for i in range(1, 9)]
VECTORS = ["v(inn)", *TAPS, "v(vc)", "v(lockn)", "v(enn)", "v(icseen)", "v(vrh)"]
WINDOW = 64
LOCK_LATENCY_CYCLES = 128
VC_PP_MAX = 5e-3


@dataclass(frozen=True)
class Trace:
    """Compact replay result. Only the traced launch window supplies row 8 delays."""
    perr: float | None
    last_delay: float | None
    intervals: list[tuple[float, float, float]]
    highs: list[tuple[float, float]]
    stop: float
    ambiguous: bool


def high_intervals(t, v):
    """Half-supply crossing times bound each high interval, including either endpoint."""
    starts = crossings(t, v, 0.5)
    stops = crossings(t, v, 0.5, rising=False)
    if v[0] >= 0.5:
        starts.insert(0, t[0])
    if v[-1] >= 0.5:
        stops.append(t[-1])
    return list(zip(starts, stops, strict=True))


def predicate_intervals(wave, refs, arrivals, period, tol):
    """Return (first true, last true, first false or capture end) per run of
    qualifying windows. A missing launch breaks the 64 consecutive cycles."""
    t, vc, en = wave["time"], wave["v(vc)"], wave["v(enn)"]
    recent = deque(maxlen=WINDOW)
    intervals = []
    start = None
    for a, b in pairwise(refs):
        lo, hi = bisect_right(t, a), bisect_left(t, b)
        values = [sample(t, vc, a), *vc[lo:hi], sample(t, vc, b)]
        enabled = min(sample(t, en, a), min(en[lo:hi], default=1), sample(t, en, b)) >= 0.5
        aligned = a in arrivals and abs(arrivals[a] - a - period) <= tol * period
        recent.append((enabled and aligned, min(values), max(values)))
        good = (len(recent) == WINDOW and all(ok for ok, _, _ in recent)
                and max(mx for _, _, mx in recent) - min(mn for _, mn, _ in recent) < VC_PP_MAX)
        if good:
            # Both the full input window and its last arrival must exist.
            last = max(b, arrivals[a])
            if start is None:
                start = last
        elif start is not None:
            intervals.append((start, last, b))
            start = None
    if start is not None:
        intervals.append((start, last, t[-1]))
    return intervals


def analyse(wave, corner, period, tol, stop, max_step, j_end):
    """Validate the staged stimulus and trace REF to T8 once for both rows."""
    check_grid(wave, stop, max_step)
    check_supply(wave, corner["supply_v"]["Vdd"])
    check_waveform_start(wave, corner, max_step)
    refs = check_ref_train(wave, corner, period, stop)
    t = wave["time"]
    taps = [crossings(t, wave[node], 0.5) for node in TAPS]
    arrivals, losses = trace_arrivals(refs, taps, period)
    # Only completed launches can support a verdict. The last REF is still
    # in flight. A missing intermediate crossing with a possible on-time T8
    # is also indeterminate, even when the tracer saw no competing edge.
    assigned = set(arrivals.values())
    stray = [x for x in taps[-1] if x not in assigned]
    ambiguous = set()
    for r, _, reason in losses:
        if r + (1 + tol) * period > t[-1]:
            continue
        i = bisect_left(stray, r + (1 - tol) * period)
        if reason == "ambiguous" or (i < len(stray) and stray[i] <= r + (1 + tol) * period):
            ambiguous.add(r)

    # j_end is a one-based REF index, independent of how many T8 pulses
    # occurred during startup. Use exactly the window of the row cards.
    launches = refs[j_end - WINDOW:j_end]
    if j_end < WINDOW or len(launches) != WINDOW:
        raise ValueError("incomplete row-8 launch window")
    if ambiguous.intersection(launches):
        raise ValueError("ambiguous launch in the row-8 window")
    delays = [arrivals[r] - r for r in launches if r in arrivals]
    perr = max(abs(d - period) for d in delays) / period if len(delays) == WINDOW else None
    last = launches[-1]
    last_delay = arrivals[last] - last if last in arrivals else None
    good = predicate_intervals(wave, refs, arrivals, period, tol)
    return Trace(perr, last_delay, good, high_intervals(t, wave["v(lockn)"]), t[-1], bool(ambiguous))


def check_trace(trace, period):
    """Check lookback and assertion deadlines on a passing row-8 trace."""
    highs, good = trace.highs, trace.intervals
    if highs and highs[0][0] == 0:
        return "LOCK high at first sample"
    lag = LOCK_LATENCY_CYCLES * period
    # Crossing interpolation and adding 128 periods can round the same
    # boundary in opposite directions. Allow floating-point roundoff only.
    eps = 4 * math.ulp(trace.stop)
    allowed = []
    for start, last, _ in good:
        if allowed and start <= allowed[-1][1] + eps:
            allowed[-1] = (allowed[-1][0], last + lag)
        else:
            allowed.append((start, last + lag))
    for rise, fall in highs:
        if not any(a <= rise + eps and fall <= b + eps for a, b in allowed):
            return f"LOCK high without qualifying history ({rise * 1e9:.3f} to {fall * 1e9:.3f} ns)"
    if trace.ambiguous:
        return "insufficient history (ambiguous launch)"
    if not good or good[-1][2] != trace.stop:
        return "no persistent qualifying window at end of passing row-8 run"
    for start, _, end in good:
        deadline = start + lag
        if end + eps < deadline and end != trace.stop:
            continue
        # If the run ends inside the latency allowance, an observed assertion
        # through the end still proves timely acquisition.
        if not any(rise <= min(deadline, end) + eps and fall + eps >= end for rise, fall in highs):
            return f"LOCK low by or after assertion deadline {deadline * 1e9:.3f} ns"
    return "pass"


def replay(out, req, corner, vals, manifest):
    """Read only the exact collected corner (and shard, if split). Rebase the
    suffix so an archived run can be graded in another checkout."""
    raw = Path((corner.get("artifacts") or {}).get("raw") or "")
    parts = raw.parts
    for i in reversed(range(len(parts) - 2)):
        if parts[i:i + 2] == ("artifacts", req["tag"]) and raw.name == "waveform.raw" and ".." not in parts[i:]:
            break
    else:
        raise FileNotFoundError("missing LOCK history waveform")
    path = Path(out).joinpath(*parts[i:])
    with (path.open("rb") if path.exists() else gzip.open(path.with_suffix(".raw.gz"), "rb")) as stream:
        wave = read_waveform(stream, ["time", *VECTORS])
    if vals.get("tclk_edge") is None:
        raise ValueError("missing tclk_edge")
    peak = max(wave["v(lockn)"])
    if ((peak >= 0.5) != (vals["lock_peak"] >= 0.5)
            or not math.isclose(peak, vals["lock_peak"], rel_tol=1e-5, abs_tol=1e-9)):
        raise ValueError("waveform maximum disagrees with lock_peak")
    return analyse(wave, corner, req["period_s"], manifest["tol"], manifest["run_s"],
                   manifest["tmax_s"], req["window"]["j_end"])


def excludes_lock(vals, period, tol):
    """A sufficient failure proof for envelopes archived without raw samples.

    Consecutive ordinal T8 rises can bracket an entire on-time arrival window.
    Relative to REF j, their times are d[j] and T + d[j+1]. If neither they
    nor any intervening rise could match REF j, it missed regardless of launch
    attribution. Leave room for the clock and printed measurement precision.
    """
    margin = tol * period + 2 * REF_TOL_S
    delays = [vals.get(f"d8_{j:02d}") for j in range(1, WINDOW + 1)]
    return any(type(a) in (int, float) and type(b) in (int, float)
               and 0 <= a < period - margin and margin < b <= period for a, b in pairwise(delays))
