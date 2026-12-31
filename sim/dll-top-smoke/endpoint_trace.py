"""Reduce a collected row-8 endpoint request, matching each waveform to its staged start."""

import argparse
import hashlib
import io
import json
import math
import sys
from bisect import bisect_left, bisect_right
from itertools import pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "harness"))
import dllbench
import rest_summary
import rest_trace

BANDS = HERE.parent / "supervisor-smoke/results/20261227T161521Z-near-lock-f0/bands.json"


def band_visit(ratios, band, available, candidates):
    """Compare consecutive launch delays to the two discrete #478 brackets.

    ``ratios`` holds each delay observed by the interval's stop: None for a
    path that is unresolved or had not reached T8. ``candidates`` holds, for
    each None launch, the delays it would have had to each unattributed T8 rise
    before the stop. ``available`` is the time from each launch to the stop.
    All are in periods, and nothing after the stop enters any of them.

    A visit or crossing that depends on a candidate, or on an arrival that was
    still missing after the band had passed, is indeterminate.
    """
    outside_low, inside_low = band["entry"]
    inside_high, outside_high = band["release"]

    if any(x is not None and inside_low <= x <= inside_high for x in ratios):
        return "inside"
    if any(
        a is not None and b is not None and min(a, b) < inside_low and max(a, b) > inside_high
        for a, b in pairwise(ratios)
    ):
        return "straddled"
    possible = [c if x is None else [x] for x, c in zip(ratios, candidates, strict=True)]
    # (could be below the band, could be above it) for each launch.
    sides = [
        (
            any(v < inside_low for v in values),
            any(v > inside_high for v in values) or (x is None and room > inside_high),
        )
        for x, values, room in zip(ratios, possible, available, strict=True)
    ]
    if (
        not ratios
        or any(outside_low < v < outside_high for values in possible for v in values)
        or any((a[0] and b[1]) or (a[1] and b[0]) for a, b in pairwise(sides))
    ):
        return "indeterminate"
    return "outside"


def final_predicate(ref, arrivals, t8, t, vc, period, tol):
    """The 64 latest launches whose one-period tolerance window has closed.

    ``arrivals`` maps each traced REF launch to its T8 rise, and ``t8`` is
    every physical T8 rise. VCTRL is graded over the same 64 input cycles as
    the delays, and again over the last 64 periods before the capture stop, so
    that a late excursion shows loss of lock.
    """
    delays = {r: end - r for r, end in arrivals.items()}
    due = bisect_right(ref, t[-1] - (1 + tol) * period)
    if due < dllbench.WINDOW:
        raise ValueError("fewer than 64 complete launch windows at end of capture")
    first = due - dllbench.WINDOW
    tail = [delays.get(r) for r in ref[first:due]]
    # Check later known arrivals too. A final launch whose arrival is still
    # in flight at the observation boundary cannot prove loss of lock.
    later = [delays[r] for r in ref[due:] if r in delays]
    vc_start, vc_end = ref[first], ref[due - 1] + period
    _, voltages = rest_trace.segment(t, vc, vc_start, vc_end)
    vpp = max(voltages) - min(voltages)
    last_start = t[-1] - dllbench.WINDOW * period
    _, last_voltages = rest_trace.segment(t, vc, last_start, t[-1])
    last_vpp = max(last_voltages) - min(last_voltages)
    outside = any(d is not None and abs(d - period) > tol * period for d in tail + later)
    # An untraced launch is only indeterminate if some T8 rise could be its
    # on-time arrival. A rise traced to another launch cannot be. With no other
    # in its window, it missed regardless of origin.
    attributed = set(arrivals.values())
    unassigned = [x for x in t8 if x not in attributed]
    absent = 0
    for r in ref[first:due]:
        if r not in delays:
            i = bisect_left(unassigned, r + (1 - tol) * period)
            absent += i == len(unassigned) or unassigned[i] > r + (1 + tol) * period
    holds = None if None in tail else True
    if outside or absent or max(vpp, last_vpp) >= dllbench.VC_PP_MAX:
        holds = False
    return {
        "holds": holds,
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


def delay_range(ratios, tol):
    """Extrema and evidence for one period, from observed consecutive launches."""
    known = [x for x in ratios if x is not None]
    return {
        "completed_traces": len(known),
        "min_delay_T": min(known, default=None),
        "max_delay_T": max(known, default=None),
        "observed_within_tolerance": any(abs(x - 1) <= tol for x in known),
        "observed_straddling_T": any(
            a is not None and b is not None and min(a, b) <= 1 <= max(a, b) for a, b in pairwise(ratios)
        ),
    }


def trajectory(wave, period, supply, band, run_s, tol, max_step):
    t = wave["time"]
    if not t or t[0] != 0 or not math.isclose(t[-1], run_s, rel_tol=1e-8):
        raise ValueError("waveform must span startup through the staged stop time")
    if any(not 0 < b - a <= max_step * (1 + 1e-8) for a, b in pairwise(t)):
        raise ValueError("invalid time grid or capture gap larger than the staged maximum step")
    if any(len(v) != len(t) or not all(map(math.isfinite, v)) for v in wave.values()):
        raise ValueError("incomplete or nonfinite waveform")

    half = supply / 2
    ref = rest_trace.crossings(t, wave["v(inn)"], 0.5)
    taps = [rest_trace.crossings(t, wave[f"v(tn{i})"], 0.5) for i in range(9)]
    arrivals, untraced = rest_trace.trace_arrivals(ref, taps, period)
    delays = {r: end - r for r, end in arrivals.items()}
    origins = {end: r for r, end in arrivals.items()}
    losses = {r: f"{reason} at T{tap}" for r, tap, reason in untraced}
    vc = wave["v(vc)"]
    pins = {
        "EN": ("enn", 0.5),
        "LOCK": ("lockn", 0.5),
        "RST": (rest_trace.TOP + "rst", half),
        "OVER": (rest_trace.SUP + "over", half),
        "PT": (rest_trace.SUP + "pt", half),
    }
    transitions = {}
    pin_levels = {}
    for pin, (node, threshold) in pins.items():
        v = wave[f"v({node})"]
        up = rest_trace.crossings(t, v, threshold)
        down = rest_trace.crossings(t, v, threshold, rising=False)
        pin_levels[pin] = (v[0] >= threshold, up, down)
        transitions[pin] = {
            "initial_high": v[0] >= threshold,
            "rise_ns": [x * 1e9 for x in up],
            "fall_ns": [x * 1e9 for x in down],
            "final_high": v[-1] >= threshold,
        }

    lock = wave["v(lockn)"]
    transitions["LOCK"].update(min_fraction=min(lock), max_fraction=max(lock), final_fraction=lock[-1])

    def high(pin, at):
        initially, rises, falls = pin_levels[pin]
        return bool(initially + bisect_right(rises, at) - bisect_right(falls, at))

    def launch(at):
        i = bisect_right(ref, at) - 1
        if i < 0:
            return {"ref_ns": None, "delay_ns": None, "reason": "before first REF"}
        r = ref[i]
        if r in losses:
            return {"ref_ns": r * 1e9, "delay_ns": None, "reason": losses[r]}
        return {
            "ref_ns": r * 1e9,
            "delay_ns": delays[r] * 1e9,
            "arrived": arrivals[r] <= at,
        }

    def sampled_t8(at):
        # The detector sampled T8 at REF. Do not attribute the new launch's
        # later arrival to that sample, or skip over an untraced physical T8.
        i = bisect_right(ref, at) - 1
        j = bisect_right(taps[-1], ref[i]) - 1 if i >= 0 else -1
        if j < 0:
            return {"t8_ns": None, "delay_ns": None, "reason": "no T8 rise before sampled REF"}
        end = taps[-1][j]
        if end not in origins:
            return {"t8_ns": end * 1e9, "delay_ns": None, "reason": "untraced T8 rise"}
        r = origins[end]
        return {"t8_ns": end * 1e9, "ref_ns": r * 1e9, "delay_ns": delays[r] * 1e9}

    # Capture both reset inputs and enable at the assertion. A short PT pulse
    # can precede a latched RST, so also retain every PT edge in transitions.
    assertions = []
    for pin in ("OVER", "RST"):
        initially, rises, _ = pin_levels[pin]
        for at in ([t[0]] if initially else []) + rises:
            assertions.append(
                {
                    "pin": pin,
                    "at_ns": at * 1e9,
                    "initial": at == t[0],
                    "launch": launch(at),
                    "last_t8_at_ref": sampled_t8(at),
                    "vctrl_v": rest_trace.sample(t, vc, at),
                    "en": high("EN", at),
                    "pt": high("PT", at),
                    "over": high("OVER", at),
                }
            )
    assertions.sort(key=lambda event: event["at_ns"])

    # Evaluate each enabled, reset-free acquisition interval separately. A
    # delay straddling its stop is useful at the event but is not an observed
    # arrival before reset. Never join nonconsecutive launches across a gap.
    cuts = sorted(
        {
            t[0],
            t[-1],
            *pin_levels["RST"][1],
            *pin_levels["RST"][2],
            *pin_levels["EN"][1],
            *pin_levels["EN"][2],
        }
    )
    reset_rises = set(pin_levels["RST"][1])
    unassigned = [x for x in taps[-1] if x not in origins]
    acquisition = []
    for start, stop in pairwise(cuts):
        if not high("EN", start) or high("RST", start):
            continue
        launches = ref[bisect_left(ref, start) : bisect_left(ref, stop)]
        ratios = [delays[r] / period if r in arrivals and arrivals[r] <= stop else None for r in launches]
        candidates = [
            []
            if r in arrivals
            else [
                (x - r) / period
                for x in unassigned[bisect_right(unassigned, r) : bisect_right(unassigned, stop)]
            ]
            for r in launches
        ]
        available = [(stop - r) / period for r in launches]
        at_reset = stop in reset_rises
        below = None
        if at_reset and launches and launches[-1] in delays:
            below = delays[launches[-1]] < period
        acquisition.append(
            {
                "start_ns": start * 1e9,
                "stop_ns": stop * 1e9,
                "ends_at_reset": at_reset,
                "launches": len(ratios),
                **delay_range(ratios, tol),
                "band_visit": band_visit(ratios, band, available, candidates),
                "reset_launch_below_T": below,
                "interrupted_below_T": below
                if below is not None and arrivals[launches[-1]] <= stop
                else None,
            }
        )
    cycles = []
    for r in ref:
        cycle = {
            "ref_ns": r * 1e9,
            "delay_ns": None,
            "vctrl_v": rest_trace.sample(t, vc, r),
            "enabled": high("EN", r),
            "rst": high("RST", r),
        }
        if r in losses:
            cycle["reason"] = losses[r]
        else:
            cycle["delay_ns"] = delays[r] * 1e9
        cycles.append(cycle)
    return {
        "band": {"entry": band["entry"], "release": band["release"]},
        "cycles": cycles,
        "untraced": len(losses),
        "whole_run": delay_range([delays[r] / period if r in delays else None for r in ref], tol),
        "delay_min_ns": min(delays.values()) * 1e9 if delays else None,
        "delay_max_ns": max(delays.values()) * 1e9 if delays else None,
        "assertions": assertions,
        "transitions": transitions,
        "acquisition": acquisition,
        "locked_at_end": final_predicate(ref, arrivals, taps[-1], t, vc, period, tol),
    }


def reduce_request(staged, tag, envelope):
    manifest = json.loads((staged / "manifest.json").read_text())
    req = next(r for r in manifest["requests"] if r["tag"] == tag)
    path = staged / "requests" / f"{tag}.request.json"
    request = json.loads(path.read_text())
    deck = path.parent / request["netlist"]
    # The DUT identity is the one pinned at staging, not that of the local copy:
    # the report publishes the manifest's source netlists for it.
    dut_hash = manifest["staged_dut_sha256"]
    if hashlib.sha256((deck.parent / "dut/dll_top.spice").read_bytes()).hexdigest() != dut_hash:
        raise ValueError("staged DUT differs from the manifest's staged_dut_sha256")
    hashes = {"deck": hashlib.sha256(deck.read_bytes()).hexdigest(), "DUT": dut_hash}
    report = json.loads(envelope.read_text())
    rest_summary.check_closure(envelope, report, hashes)
    bands = json.loads(BANDS.read_text())
    expected_measurements = sorted(m["name"] for m in request["measurements"])
    result = []
    for staged_unit in request["corners"]["units"]:
        process = staged_unit["process"]["name"]
        supply = staged_unit["supply_v"]
        temp = staged_unit["temperature_c"]
        state = dllbench.state_of(req, staged_unit)
        name = state["name"]
        record = {
            "process": process,
            "temperature_c": temp,
            "supply_v": supply,
            "start": name,
            "aliases": [a for a, s in req["state_aliases"].items() if s == name],
            "graded": False,
        }
        result.append(record)
        matches = [
            u
            for u in report["corners"]
            if (u["process"], u["temperature_c"], u["supply_v"]) == (process, temp, supply)
        ]
        if not matches:
            record["reason"] = "not collected in this envelope"
            continue
        (unit,) = matches
        fleet = report["environment"].get("remote") or {}
        jobs = [
            j["job_id"]
            # A lost or unfinished shard leaves a null entry in the fleet.
            for j in filter(None, fleet.get("fleet", [fleet]))
            if unit["corner_id"] in j.get("corner_ids", [])
        ]
        record.update(
            status=unit["status"], job_id=unit.get("job_id") or (jobs[0] if len(jobs) == 1 else None)
        )
        if unit["status"] not in rest_summary.COMPLETED:
            record["reason"] = "unit did not complete"
            record["diagnostics"] = unit.get("diagnostics", [])
            continue
        try:
            rest_summary.check_worker(
                envelope, report, {**unit, "job_id": record["job_id"]}, hashes["DUT"]
            )
            if sorted(m["name"] for m in unit["measurements"]) != expected_measurements:
                raise ValueError("unit measurements differ from staged request")
            problems = dllbench.axis_problems(
                str(envelope), {"corners": [unit]}, {**req, "states": [state]}
            )
            if problems:
                raise ValueError(", ".join(problems))
            raw = Path(unit["artifacts"]["raw"])
            data = raw.read_bytes()
            wave = rest_trace.read_waveform(io.BytesIO(data))
            rest_summary.check_ref_train(wave, unit, req["period_s"])
            rest_summary.check_waveform_start(wave, unit, manifest["tmax_s"])
            # The rail_hi measurement saves VRH = VDD - VCTRL. It distinguishes
            # waveforms of the same preset at the three different supplies, so
            # a capture without it cannot be matched to a corner.
            if "v(vrh)" not in wave:
                raise ValueError("waveform lacks the v(vrh) supply readback")
            if not math.isclose(
                wave["v(vrh)"][0] + wave["v(vc)"][0], supply["Vdd"], rel_tol=0, abs_tol=1e-5
            ):
                raise ValueError("waveform supply disagrees with the staged corner")
            band = bands[f"{round(req['freq_hz'] / 1e6):04d}-{process.removeprefix('mos_')}"]
            trace = trajectory(
                wave,
                req["period_s"],
                supply["Vdd"],
                band,
                manifest["run_s"],
                manifest["tol"],
                manifest["tmax_s"],
            )
        except (ValueError, IndexError, KeyError, TypeError, OSError) as error:
            record["reason"] = str(error)
            continue
        record.update(graded=True, waveform_sha256=hashlib.sha256(data).hexdigest(), **trace)
    return {
        "source": "schematic simulation",
        "frequency_hz": req["freq_hz"],
        "period_s": req["period_s"],
        "run_s": manifest["run_s"],
        "dut_netlists": manifest["dut_netlists"],
        "staged_dut_sha256": dut_hash,
        "units": result,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("staged", type=Path)
    parser.add_argument("tag", choices=["f080", "f080c200", "f120", "f120c200"])
    parser.add_argument(
        "envelope",
        type=Path,
        help="collected report with accessible raw artifact paths",
    )
    args = parser.parse_args()
    json.dump(
        reduce_request(args.staged, args.tag, args.envelope),
        sys.stdout,
        allow_nan=False,
        indent=1,
    )
    print()
