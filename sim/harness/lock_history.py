"""Row 8 launch delays and row 12 on the loaded LOCK pin, from the first sample."""

import gzip
import math
from bisect import bisect_left, bisect_right
from collections import deque
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import evidence
from waveform import (REF_TOL_S, check_grid, check_ref_train, check_supply, check_waveform_start,
                      crossings, read_waveform, sample, segment, trace_arrivals)

# T0 is a separate buffered copy of REF. The eight delay stages drive T1..T8.
TAPS = [f"v(tn{i})" for i in range(1, 9)]
VECTORS = ["v(inn)", *TAPS, "v(vc)", "v(lockn)", "v(enn)", "v(icseen)", "v(vrh)"]
WINDOW = 64
# Ordinal .meas delay cards end early to leave room for the T8 rise.
TAIL_CYCLES = 2
LOCK_LATENCY_CYCLES = 128
VC_PP_MAX = 5e-3


@dataclass(frozen=True)
class Trace:
    """Compact replay result. Only the traced launch window supplies row 8 delays."""
    perr: float | None
    last_delay: float | None
    vcmin: float
    vcmax: float
    vcpp: float
    lock_end: float
    intervals: list[tuple[float, float, float]]
    highs: list[tuple[float, float]]
    stop: float
    ambiguous: bool


def roundoff(*values):
    """Allowance for rounding in a sum or difference of ``values``. No physical
    quantity here is this small: 4e-16 V at 1 V, 2e-9 ps at 2 us."""
    return 4 * max(map(math.ulp, values))


def snap(x, limit, eps):
    """Read a difference that equals ``limit`` to within ``eps`` as the limit.

    0.690 - 0.685 is below 0.005 in floating point and 1999.03 - 1998.05 ns is
    below 980 ps. Snapping first lets every later < and <= treat the limit as
    the specification does: 5 mV excluded, 2 % of a period included."""
    # ulp(inf) is inf. An unbounded allowance would even make inf <= inf pass.
    return limit if math.isfinite(eps) and abs(x - limit) <= eps else x


def delay_error(launch, arrival, period, tol):
    """Distance (s) of a traced delay from one period."""
    return snap(abs(arrival - launch - period), tol * period, roundoff(arrival))


def ripple(low, high):
    """VCTRL peak to peak (V)."""
    return snap(high - low, VC_PP_MAX, roundoff(low, high))


def possible_arrival(unassigned, launch, period, tol):
    """An unattributed T8 rise could be the missing launch's on-time arrival."""
    eps = roundoff(launch + 2 * period)
    i = bisect_left(unassigned, launch + (1 - tol) * period - eps)
    return i < len(unassigned) and unassigned[i] <= launch + (1 + tol) * period + eps


def final_predicate(ref, arrivals, t8, t, vc, period, tol):
    """The 64 latest launches whose one-period tolerance window has closed.

    ``arrivals`` maps each traced REF launch to its T8 rise, and ``t8`` is
    every physical T8 rise. VCTRL is graded over the same 64 input cycles as
    the delays, and again over the last 64 periods before the capture stop, so
    that a late excursion shows loss of lock.
    """
    delays = {r: end - r for r, end in arrivals.items()}
    due = bisect_right(ref, t[-1] - (1 + tol) * period)
    if due < WINDOW:
        raise ValueError("fewer than 64 complete launch windows at end of capture")
    first = due - WINDOW
    tail = [delays.get(r) for r in ref[first:due]]
    # Check later known arrivals too. A final launch whose arrival is still
    # in flight at the observation boundary cannot prove loss of lock.
    later = [delays[r] for r in ref[due:] if r in delays]
    vc_start, vc_end = ref[first], ref[due - 1] + period
    _, voltages = segment(t, vc, vc_start, vc_end)
    vpp = ripple(min(voltages), max(voltages))
    last_start = t[-1] - WINDOW * period
    _, last_voltages = segment(t, vc, last_start, t[-1])
    last_vpp = ripple(min(last_voltages), max(last_voltages))
    known = [d for d in tail + later if d is not None]
    # Snap the ratio itself: callers compare it with tol.
    max_error = max((snap(abs(d - period) / period, tol, roundoff(t[-1]) / period) for d in known), default=None)
    # An untraced launch is only indeterminate if some T8 rise could be its
    # on-time arrival. A rise traced to another launch cannot be. With no other
    # in its window, it missed regardless of origin.
    attributed = set(arrivals.values())
    unassigned = [x for x in t8 if x not in attributed]
    absent = sum(r not in delays and not possible_arrival(unassigned, r, period, tol)
                 for r in ref[first:due])
    holds = None if None in tail else True
    if (max_error is not None and max_error > tol) or absent or max(vpp, last_vpp) >= VC_PP_MAX:
        holds = False
    return {
        "holds": holds,
        "perr": None if None in tail else max_error,
        "last_delay_s": known[-1] if known else None,
        "vctrl_min_v": min(min(voltages), min(last_voltages)),
        "vctrl_max_v": max(max(voltages), max(last_voltages)),
        "first_ref_ns": ref[first] * 1e9,
        "last_due_ref_ns": ref[due - 1] * 1e9,
        "missing_due": tail.count(None),
        "absent_t8_due": absent,
        "later_launches": len(ref) - due,
        "vctrl_window_start_ns": vc_start * 1e9,
        "vctrl_window_end_ns": vc_end * 1e9,
        "vctrl_pp_v": vpp,
        "vctrl_last_window_start_ns": last_start * 1e9,
        "vctrl_last_window_pp_v": last_vpp,
    }


def high_intervals(t, v):
    """Half-supply crossing times bound each high interval, including either endpoint."""
    starts = crossings(t, v, 0.5)
    stops = crossings(t, v, 0.5, rising=False)
    if v[0] >= 0.5:
        starts.insert(0, t[0])
    if v[-1] >= 0.5:
        stops.append(t[-1])
    return list(zip(starts, stops, strict=True))


@dataclass(frozen=True)
class Window:
    qualified_at: float | None
    worst_error: float
    span: float


def predicate_windows(refs, arrivals, cycle_stats, period, tol):
    """Yield (last launch index, window) for each complete 64-cycle window.

    Both waveform and envelope replays supply (enabled throughout, VCTRL min,
    VCTRL max) for each input cycle. Launch indices start at one. A missing
    arrival breaks qualification even when the other 63 delays are in range.
    """
    recent = deque(maxlen=WINDOW)
    for j, (a, b) in enumerate(pairwise(refs), 1):
        enabled, low, high = cycle_stats(j, a, b)
        error = delay_error(a, arrivals[a], period, tol) if a in arrivals else math.inf
        recent.append((enabled, error, low, high))
        if len(recent) < WINDOW:
            continue
        gates, errors, lows, highs = zip(*recent)
        worst = max(errors)
        span = ripple(min(lows), max(highs))
        good = all(gates) and worst <= tol * period and span < VC_PP_MAX
        # An early arrival cannot finish the last input cycle early.
        yield j, Window(max(b, arrivals[a]) if good else None, worst, span)


def qualifying_runs(windows, refs, stop):
    """Return (first true, last true, first false or ``stop``) per run of
    qualifying windows from (last launch index, window) pairs."""
    intervals = []
    start = None
    for j, window in windows:
        if window.qualified_at is not None:
            last = window.qualified_at
            if start is None:
                start = last
        elif start is not None:
            intervals.append((start, last, refs[j]))
            start = None
    if start is not None:
        intervals.append((start, last, stop))
    return intervals


def predicate_intervals(wave, refs, arrivals, period, tol):
    """Qualifying runs of a waveform. A missing launch breaks the 64 consecutive cycles."""
    t, vc, en = wave["time"], wave["v(vc)"], wave["v(enn)"]

    def cycle_stats(j, a, b):
        lo, hi = bisect_right(t, a), bisect_left(t, b)
        values = [sample(t, vc, a), *vc[lo:hi], sample(t, vc, b)]
        enabled = min(sample(t, en, a), min(en[lo:hi], default=1), sample(t, en, b)) >= 0.5
        return enabled, min(values), max(values)

    return qualifying_runs(predicate_windows(refs, arrivals, cycle_stats, period, tol), refs, t[-1])


def analyse(wave, corner, period, tol, stop, max_step):
    """Validate the staged stimulus and trace REF to T8 once for both rows."""
    check_grid(wave, stop, max_step)
    check_supply(wave, corner["supply_v"]["Vdd"])
    check_waveform_start(wave, corner, max_step)
    refs = check_ref_train(wave, corner, period, stop)
    t = wave["time"]
    taps = [crossings(t, wave[node], 0.5) for node in TAPS]
    arrivals, losses = trace_arrivals(refs, taps, period)
    final = final_predicate(refs, arrivals, taps[-1], t, wave["v(vc)"], period, tol)
    if final["holds"] is None:
        raise ValueError("ambiguous launch in the row-8 window")

    # Only completed launches can support a verdict. The last REF is still
    # in flight. A missing intermediate crossing with a possible on-time T8
    # is also indeterminate, even when the tracer saw no competing edge.
    assigned = set(arrivals.values())
    stray = [x for x in taps[-1] if x not in assigned]
    ambiguous = any(reason == "ambiguous" or possible_arrival(stray, r, period, tol)
                    for r, _, reason in losses if r + (1 + tol) * period <= t[-1])
    # Only a verified endpoint can extend the last qualifying interval to
    # the stop. On failure row 12 uses the whole-run peak instead.
    good = predicate_intervals(wave, refs, arrivals, period, tol) if final["holds"] else []
    return Trace(
        perr=final["perr"], last_delay=final["last_delay_s"],
        vcmin=final["vctrl_min_v"], vcmax=final["vctrl_max_v"],
        vcpp=max(final["vctrl_pp_v"], final["vctrl_last_window_pp_v"]),
        lock_end=wave["v(lockn)"][-1], intervals=good,
        highs=high_intervals(t, wave["v(lockn)"]), stop=t[-1], ambiguous=ambiguous,
    )


# Row 12 on an observed history. ``highs`` are the (rise, fall) intervals of LOCK
# and ``good`` the qualifying runs, both in time order and both ending at ``stop``
# when they last that long. Crossing interpolation and adding 128 periods can round
# the same boundary in opposite directions, so each check allows roundoff only.

def unqualified_highs(highs, good, lag, stop):
    """(rise, fall, start, end) of each part of a high interval that no qualifying
    window within the preceding ``lag`` permits."""
    eps = roundoff(stop)
    out = []
    for rise, fall in highs:
        at = rise
        for start, last, _ in good:
            if start >= fall:
                break
            if start > at + eps:
                out.append((rise, fall, at, start))
            at = max(at, last + lag)
        if fall > at + eps:
            out.append((rise, fall, at, fall))
    return out


def missed_releases(highs, good, lag, stop):
    """(loss, deadline, fall) of each run whose loss LOCK did not answer in time.

    ``fall`` is ``stop`` when LOCK was still high there: with ``stop`` before the
    deadline that is insufficient evidence, not a miss. A later qualification can
    extend lookback permission without proving a fall."""
    eps = roundoff(stop)
    out = []
    for _, _, loss in good:
        if loss == stop:
            continue
        fall = next((b for a, b in highs if a <= loss + eps and loss < b), None)
        # None: already low at the loss
        if fall is not None and (fall == stop or fall > loss + lag + eps):
            out.append((loss, loss + lag, fall))
    return out


def missed_assertions(highs, good, lag, stop):
    """(start, deadline, end) of each run that LOCK did not answer by the deadline
    and then hold to the end of the run.

    LOCK may fall as soon as the predicate does, within the same REF cycle. Only
    the last true window proves that it still held. A run that was lost inside
    the latency allowance owes no assertion. If the capture ends inside it, an
    observed assertion through the end still proves timely acquisition."""
    eps = roundoff(stop)
    out = []
    for start, last, loss in good:
        end = loss if loss == stop else last
        deadline = start + lag
        if end + eps < deadline and end != stop:
            continue
        if not any(rise <= min(deadline, end) + eps and fall + eps >= end for rise, fall in highs):
            out.append((start, deadline, end))
    return out


def check_trace(trace, period):
    """Check lookback and both transition deadlines on a passing row-8 trace."""
    highs, good, stop = trace.highs, trace.intervals, trace.stop
    if highs and highs[0][0] == 0:
        return "LOCK high at first sample"
    lag = LOCK_LATENCY_CYCLES * period
    for rise, fall, _, _ in unqualified_highs(highs, good, lag, stop):
        return f"LOCK high without qualifying history ({rise * 1e9:.3f} to {fall * 1e9:.3f} ns)"
    if trace.ambiguous:
        return "insufficient history (ambiguous launch)"
    if not good or good[-1][2] != stop:
        return "no persistent qualifying window at end of passing row-8 run"
    for _, deadline, fall in missed_releases(highs, good, lag, stop):
        if fall == stop and stop < deadline - roundoff(stop):
            return f"no observed LOCK fall before capture ended (release due {deadline * 1e9:.3f} ns)"
        return f"LOCK did not fall by release deadline {deadline * 1e9:.3f} ns"
    for _, deadline, _ in missed_assertions(highs, good, lag, stop):
        return f"LOCK low by or after assertion deadline {deadline * 1e9:.3f} ns"
    return "pass"


def shard_layouts(corner, remote):
    """The job directories klt can have collected this corner under, each as
    the path components between the tag and the corner directory.

    klt adds a job directory only for a split run. Older envelopes
    sometimes record the corner-to-job association only in fleet[].

    A shard taken up from an earlier submission (``resumed`` in its fleet[]
    entry) has two layouts. klt re-attaches to a job under its directory, as
    it launches one, but harvests a job that had already finished straight
    into the corner directory (klayout-tools#12551). ``resumed`` therefore
    permits the second layout without implying it, and one envelope can
    hold both."""
    cid, job = corner["corner_id"], corner.get("job_id")
    if remote.get("job_id"):
        if ((job and job != remote["job_id"])
                or ("corner_ids" in remote and cid not in remote["corner_ids"])):
            raise ValueError("corner disagrees with recorded job")
        return [()]
    fleet = [worker for worker in remote.get("fleet") or [] if worker]
    if any("corner_ids" in worker for worker in fleet):
        owners = [worker["job_id"] for worker in fleet if cid in worker.get("corner_ids", [])]
        if len(owners) != 1 or (job and job != owners[0]):
            raise ValueError("corner disagrees with recorded shard")
        job = owners[0]
    if fleet and not any(worker["job_id"] == job for worker in fleet):
        raise ValueError("missing or unknown corner shard")
    if remote.get("job_ids") and job not in remote["job_ids"]:
        raise ValueError("corner shard missing from recorded jobs")
    if not job:
        return [()]
    resumed = [worker.get("resumed") is True for worker in fleet if worker["job_id"] == job]
    return [(job,), ()] if resumed and all(resumed) else [(job,)]


def waveform_path(out, tag, corner, remote):
    """Validate the recorded artifact suffix before rebasing the checkout.

    The paths the envelope recorded choose between the layouts of a resumed
    shard. The files present under ``out`` never do."""
    artifacts = corner.get("artifacts") or {}
    if not artifacts.get("raw"):
        raise FileNotFoundError("missing LOCK history waveform")

    cid = evidence.pvt_id(corner)
    if corner["corner_id"] != cid:
        raise ValueError("corner ID disagrees with process, supply or temperature")
    directory = cid.translate(str.maketrans({"/": "_", "=": None, "-": "n", ".": "p"}))
    layouts = [("artifacts", tag, *shard, directory) for shard in shard_layouts(corner, remote)]
    recorded = {name: Path(artifacts[name]).parent.parts
                for name in ("raw", "deck", "log", "waveform") if artifacts.get(name)}
    # klt collects every file of a unit into one directory, so the waveform's
    # layout binds the deck and log as well.
    parent = next((p for p in layouts if recorded["raw"][-len(p):] == p), layouts[0])
    for name, parts in recorded.items():
        if parts[-len(parent):] != parent or ".." in parent:
            raise ValueError(f"{name} artifact path disagrees with request, corner or shard")
    if Path(artifacts["raw"]).name != "waveform.raw":
        raise ValueError("invalid LOCK history waveform name")
    return Path(out).joinpath(*parent, "waveform.raw")


def replay(out, req, corner, vals, manifest, remote=None):
    """Read only the exact collected corner, including a rebased gzip archive."""
    path = waveform_path(out, req["tag"], corner, remote or {})
    with (path.open("rb") if path.exists() else gzip.open(path.with_suffix(".raw.gz"), "rb")) as stream:
        wave = read_waveform(stream, ["time", *VECTORS])
    if vals.get("tclk_edge") is None:
        raise ValueError("missing tclk_edge")
    peak = max(wave["v(lockn)"])
    if ((peak >= 0.5) != (vals["lock_peak"] >= 0.5)
            or not math.isclose(peak, vals["lock_peak"], rel_tol=1e-5, abs_tol=1e-9)):
        raise ValueError("waveform maximum disagrees with lock_peak")
    return analyse(wave, corner, req["period_s"], manifest["tol"], manifest["run_s"], manifest["tmax_s"])


def excludes_lock(vals, period, tol):
    """A sufficient failure proof for envelopes archived without raw samples.

    Consecutive ordinal T8 rises can bracket an entire on-time arrival window.
    Relative to REF j, their times are d[j] and T + d[j+1]. If neither they
    nor any intervening rise could match REF j, it missed regardless of launch
    attribution. Leave room for the clock and printed measurement precision.
    """
    margin = tol * period + 2 * REF_TOL_S
    # The leading cards can predate the last 64 mature launches. Only
    # use pairs guaranteed to lie in the overlap with the final window.
    delays = [vals.get(f"d8_{j:02d}") for j in range(1 + TAIL_CYCLES, WINDOW + 1)]
    return any(type(a) in (int, float) and type(b) in (int, float)
               and 0 <= a < period - margin and margin < b <= period for a, b in pairwise(delays))
