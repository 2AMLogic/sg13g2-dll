"""Read ngspice solver samples, check the DLL stimulus and trace launch edges."""

import math
from bisect import bisect_left, bisect_right
from itertools import pairwise


def read_waveform(stream, vectors=None):
    """Read selected vectors of an ASCII ngspice raw file from a binary stream."""
    names = []
    points = None
    for line in stream:
        if line.startswith(b"Values:"):
            break
        if line.startswith(b"No. Points:"):
            points = int(line.split(b":", 1)[1])
        fields = line.split()
        if len(fields) == 3 and fields[0].isdigit():
            names.append(fields[1].decode())
    else:
        raise ValueError("missing waveform values")

    if not names or len(set(names)) != len(names) or (vectors and not set(vectors).issubset(names)):
        raise ValueError("missing or duplicate waveform vectors")
    values = {name: [] for name in names if vectors is None or name in vectors}
    columns = [values.get(name) for name in names]
    tokens = (word for line in stream for word in line.split())
    count = 0
    for ordinal in tokens:
        if int(ordinal) != count:
            raise ValueError("missing waveform sample")
        for column in columns:
            value = next(tokens, None)
            if value is None:
                raise ValueError("incomplete waveform vectors")
            if column is not None:
                column.append(float(value))
        count += 1
    if points is not None and count != points:
        raise ValueError("incomplete waveform")
    return values


def crossings(t, v, level, rising=True):
    out = []
    for i in range(1, len(v)):
        a, b = v[i - 1], v[i]
        if (a < level <= b) if rising else (a >= level > b):
            out.append(t[i - 1] + (level - a) / (b - a) * (t[i] - t[i - 1]))
    return out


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


def check_grid(wave, run_s, max_step):
    t = wave["time"]
    if len(t) < 2 or t[0] != 0 or not math.isclose(t[-1], run_s, rel_tol=1e-8):
        raise ValueError("waveform must span startup through the staged stop time")
    if not max_step or not math.isfinite(max_step) or max_step <= 0:
        raise ValueError("missing or invalid staged maximum step")
    if any(not 0 < b - a <= max_step * (1 + 1e-8) for a, b in pairwise(t)):
        raise ValueError("invalid time grid or capture gap larger than the staged maximum step")
    if any(len(v) != len(t) or not all(map(math.isfinite, v)) for v in wave.values()):
        raise ValueError("incomplete or nonfinite waveform")


def check_supply(wave, vdd):
    # The rail_hi measurement saves VRH = VDD - VCTRL. It distinguishes
    # waveforms of the same preset at the three different supplies, so
    # a capture without it cannot be matched to a corner.
    if "v(vrh)" not in wave:
        raise ValueError("waveform lacks the v(vrh) supply readback")
    if not math.isclose(
        wave["v(vrh)"][0] + wave["v(vc)"][0], vdd, rel_tol=0, abs_tol=1e-5
    ):
        raise ValueError("waveform supply disagrees with the staged corner")


# Half of the row-bench REF source's 100 ps rise time. The tolerance also
# covers the precision of the tclk_edge report (0.5 ps at 200 ns).
REF_RISE_OFFSET_S, REF_TOL_S = 50e-12, 1e-12
# Match the row-bench ic_seen card at 50 ps. Allow for measurement print
# precision and interpolation of the saved VCTRL samples.
PRESET_SAMPLE_S, PRESET_FRACTION_TOL = 50e-12, 1e-5
# The row bench allows 50 ps for each EN transition.
EN_RAMP_S = 50e-12


def clock_start_s(axes):
    """Time (s) at which a start state's input clock starts (vtclk, ns; negative = 0)."""
    return max(axes["vtclk"], 0.0) * 1e-9


def check_ref_train(wave, unit, period_s, stop_s):
    """Check the external clock independently of reset, pairing and tap edges."""
    ref = wave["v(inn)"]
    rises = crossings(wave["time"], ref, 0.5)
    if not rises:
        raise ValueError("missing staged REF train")
    measured = next((m for m in unit["measurements"] if m["name"] == "tclk_edge"), None)
    if measured is not None:
        value = measured.get("value")
        if value is None or not math.isclose(rises[0], value, rel_tol=0, abs_tol=REF_TOL_S):
            raise ValueError(
                f"waveform first REF rise at {rises[0] * 1e9:g} ns disagrees with tclk_edge = {value} s"
            )

    first = clock_start_s(unit["supply_v"]) + REF_RISE_OFFSET_S
    expected_count = math.ceil((stop_s - first) / period_s)
    if ref[0] >= 0.5:
        raise ValueError("waveform starts high before the staged REF train")
    if len(rises) != expected_count:
        raise ValueError(
            f"waveform has {len(rises)} REF rises, expected {expected_count} in the staged REF train"
        )
    for i, actual in enumerate(rises):
        expected = first + i * period_s
        if not math.isclose(actual, expected, rel_tol=0, abs_tol=REF_TOL_S):
            raise ValueError(
                f"waveform REF rise {i + 1} at {actual * 1e9:g} ns disagrees with the "
                f"staged REF train ({expected * 1e9:g} ns)"
            )
    return rises


def check_waveform_start(wave, unit, max_step_s):
    """Check the applied preset and enable stimulus in the capture itself."""
    t = wave["time"]
    supply = unit["supply_v"]
    measured = next((m.get("value") for m in unit["measurements"] if m["name"] == "ic_seen"), None)
    if measured is None:
        raise ValueError("missing ic_seen")
    if supply["vic"] >= 0:
        preset = sample(t, wave["v(vc)"], PRESET_SAMPLE_S) / supply["Vdd"]
        if not math.isclose(preset, measured, rel_tol=0, abs_tol=PRESET_FRACTION_TOL):
            raise ValueError(f"waveform VCTRL/VDD at 50 ps ({preset:g}) disagrees with ic_seen ({measured:g})")
    # klt saves the vector used by the ic_seen card. Its disabled preset
    # sentinel distinguishes an unclamped start even if VCTRL lands on a rail.
    readback = sample(t, wave["v(icseen)"], PRESET_SAMPLE_S)
    if not math.isclose(readback, measured, rel_tol=0, abs_tol=PRESET_FRACTION_TOL):
        raise ValueError(f"waveform v(icseen) at 50 ps ({readback:g}) disagrees with ic_seen ({measured:g})")

    en = wave["v(enn)"]
    if (en[0] >= 0.5) != (supply["vton"] < 0):
        raise ValueError("waveform EN at time zero disagrees with the staged enable schedule")
    for rising, axes in ((True, ("vton", "vtre")), (False, ("vtdis",))):
        starts = [supply[axis] * 1e-9 for axis in axes if 0 <= supply[axis] * 1e-9 < t[-1]]
        observed = crossings(t, en, 0.5, rising=rising)
        # The disable edge can be abrupt near the end of the ramp window.
        # Crossing interpolation can shift it by a saved time step.
        if len(observed) != len(starts) or any(
            not start - max_step_s <= edge <= start + EN_RAMP_S + max_step_s
            for edge, start in zip(observed, starts)
        ):
            direction = "rises" if rising else "falls"
            raise ValueError(f"waveform EN {direction} disagree with the staged enable schedule")
