"""Row 12 on the loaded LOCK pin, from the first transient sample."""

import gzip
import math
from bisect import bisect_left, bisect_right
from collections import deque
from itertools import pairwise
from pathlib import Path

from waveform import crossings, read_waveform, sample

VECTORS = ["v(inn)", "v(tn8)", "v(vc)", "v(lockn)", "v(enn)"]
WINDOW = 64
LOCK_LATENCY_CYCLES = 128
VC_PP_MAX = 5e-3


def high_intervals(t, v):
    """Half-supply crossing times bound each high interval, including either endpoint."""
    starts = crossings(t, v, 0.5)
    stops = crossings(t, v, 0.5, rising=False)
    if v[0] >= 0.5:
        starts.insert(0, t[0])
    if v[-1] >= 0.5:
        stops.append(t[-1])
    return list(zip(starts, stops, strict=True))


def predicate_intervals(wave, refs, taps, period, tol):
    """Match the row bench's same-index REF/T8 edges. Keep every VC extremum
    in each complete enabled window, including the interpolated boundary values."""
    t, vc, en = wave["time"], wave["v(vc)"], wave["v(enn)"]
    recent = deque(maxlen=WINDOW)
    intervals = []
    start = None
    for j, (a, b) in enumerate(pairwise(refs)):
        lo, hi = bisect_right(t, a), bisect_left(t, b)
        values = [sample(t, vc, a), *vc[lo:hi], sample(t, vc, b)]
        enabled = min(sample(t, en, a), min(en[lo:hi], default=1), sample(t, en, b)) >= 0.5
        aligned = j < len(taps) and abs(taps[j] - a - period) <= tol * period
        recent.append((enabled and aligned, min(values), max(values)))
        good = (len(recent) == WINDOW and all(ok for ok, _, _ in recent)
                and max(mx for _, _, mx in recent) - min(mn for _, mn, _ in recent) < VC_PP_MAX)
        if good and start is None:
            # Both the full input window and its last paired arrival must exist.
            start = max(b, taps[j])
        elif not good and start is not None:
            intervals.append((start, b))
            start = None
    if start is not None:
        intervals.append((start, t[-1]))
    return intervals


def check_trace(wave, period, tol, first_ref, stop):
    """Check lookback and assertion deadlines on a passing row-8 trace.
    Return the first violated condition, or 'pass'. Malformed evidence raises ValueError."""
    t = wave["time"]
    if (len(t) < 2 or t[0] != 0 or not math.isclose(t[-1], stop, rel_tol=1e-9)
            or any(b <= a for a, b in pairwise(t))
            or any(len(v) != len(t) or not all(map(math.isfinite, v)) for v in
                   (wave[k] for k in ["time", *VECTORS]))):
        raise ValueError("incomplete waveform")
    refs = crossings(t, wave["v(inn)"], 0.5)
    if (not refs or first_ref is None
            or len(refs) != math.ceil((stop - first_ref) / period)
            or any(abs(edge - (first_ref + j * period)) > 0.02 * period for j, edge in enumerate(refs))):
        raise ValueError("incomplete REF train")
    highs = high_intervals(t, wave["v(lockn)"])
    if highs and highs[0][0] == t[0]:
        return "LOCK high at first sample"
    taps = crossings(t, wave["v(tn8)"], 0.5)
    good = predicate_intervals(wave, refs, taps, period, tol)
    lag = LOCK_LATENCY_CYCLES * period
    # Crossing interpolation and adding 128 periods can round the same
    # boundary in opposite directions. Allow floating-point roundoff only.
    eps = 4 * math.ulp(stop)
    allowed = []
    for start, end in good:
        if allowed and start <= allowed[-1][1] + eps:
            allowed[-1] = (allowed[-1][0], end + lag)
        else:
            allowed.append((start, end + lag))
    for rise, fall in highs:
        if not any(a <= rise + eps and fall <= b + eps for a, b in allowed):
            return f"LOCK high without qualifying history ({rise * 1e9:.3f} to {fall * 1e9:.3f} ns)"
    if not good or good[-1][1] != t[-1]:
        return "no persistent qualifying window at end of passing row-8 run"
    for start, end in good:
        deadline = start + lag
        if end < deadline and end != t[-1]:
            continue
        # If the run ends inside the latency allowance, an observed assertion
        # through the end still proves timely acquisition.
        if not any(rise <= min(deadline, end) + eps and fall + eps >= end for rise, fall in highs):
            return f"LOCK low by or after assertion deadline {deadline * 1e9:.3f} ns"
    return "pass"


def verdict(out, tag, corner, vals, row8_pass, period, tol, stop):
    """Fail closed on legacy envelopes and on missing or partial transient evidence."""
    peak = vals.get("lock_peak")
    if type(peak) not in (int, float) or not math.isfinite(peak):
        return "missing whole-run LOCK maximum"
    if not row8_pass:
        return f"LOCK high in failing row-8 run (peak {peak:g} VDD)" if peak >= 0.5 else "pass"
    if peak < 0.5:
        return "LOCK stayed low in passing row-8 run"
    # The envelope names the exact collected corner (and shard, if split).
    # Rebase its suffix so an archived run can be graded in another checkout.
    raw = Path((corner.get("artifacts") or {}).get("raw") or "")
    parts = raw.parts
    for i in reversed(range(len(parts) - 2)):
        if parts[i:i + 2] == ("artifacts", tag) and raw.name == "waveform.raw" and ".." not in parts[i:]:
            break
    else:
        return "missing LOCK history waveform"
    try:
        path = Path(out).joinpath(*parts[i:])
        with (path.open("rb") if path.exists() else gzip.open(path.with_suffix(".raw.gz"), "rb")) as stream:
            wave = read_waveform(stream, ["time", *VECTORS])
        if not math.isclose(max(wave["v(lockn)"]), peak, rel_tol=1e-5, abs_tol=1e-9):
            raise ValueError("waveform maximum disagrees with lock_peak")
        return check_trace(wave, period, tol, vals.get("tclk_edge"), stop)
    except (OSError, EOFError, ValueError, KeyError) as error:
        return f"unavailable LOCK history ({error})"
