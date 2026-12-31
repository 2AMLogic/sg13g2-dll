"""Reduce the collected 2 us independent-start rest replays (issue #481).

Usage:
    python3 -I rest_summary.py STAGED_DIR OUT_DIR TAG=ENVELOPE.json ...

STAGED_DIR is one ``rest_probe.py replay`` directory (it holds manifest.json).
Each envelope is a collected ``klt sim`` report for that request tag. Every
report's netlist closure must contain both the staged deck of that tag and the
manifest's ``staged_dut_sha256``. Every unit with a waveform must also have
that DUT in its worker-verified closure and carry the staged measurement set.
So neither another experiment nor the other variant can stand in.

A tag may be repeated (a retry). A unit applies to a start only if its
process, temperature and whole supply map equal the unit in
STAGED_DIR/requests/TAG.request.json. The latest report whose waveform reduces
wins. A usable attempt completed (status ``pass`` or ``fail``, not ``error``),
read back the start it was staged with (``dllbench.axis_problems``: every
start-state source and the first input edge when measured). Its waveform covers
startup through 2 µs at the staged maximum time step. The detector signal must
be present for the candidate and absent for the baseline. The waveform must
agree with the unit's preset readback, EN schedule and first REF rise when
measured. Every raw REF rise must also match the staged clock through the stop
time. An errored, missing, unreadable, incomplete or disagreeing retry leaves
an earlier usable attempt in place. A report that cannot be read or decoded is
named on stderr and skipped. Each usable attempt produces a summary.json entry
and ``<start>.cycles.csv.gz`` and ``<start>.events.json`` through ``rest_trace.analyse``.
A start without a usable waveform is recorded as ungraded.

OUT_DIR must be empty or absent. The summary and traces are published together
once reduction completes.
"""

import csv
import errno
import gzip
import hashlib
import io
import json
import math
import shutil
import statistics
import sys
import tempfile
from bisect import bisect_left, bisect_right
from itertools import pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "harness"))
import dllbench
import rest_trace

TOP, SUP, HALF, T = rest_trace.TOP, rest_trace.SUP, rest_trace.HALF, rest_trace.T
STOP_NS = 2000
# Unit outcomes of a run that finished; a missed limit is still a result.
COMPLETED = ("pass", "fail")
# This signal exists only in the candidate circuit.
DETECTOR = f"v({TOP}fault_n)"
# Half of the row-bench REF source's 100 ps rise time. The tolerance also
# covers the precision of the tclk_edge report (0.5 ps at 200 ns).
REF_RISE_OFFSET_S, REF_TOL_S = 50e-12, 1e-12
# Match the row-bench ic_seen card at 50 ps. Allow for measurement print
# precision and interpolation of the saved VCTRL samples.
PRESET_SAMPLE_S, PRESET_FRACTION_TOL = 50e-12, 1e-5
# The row bench allows 50 ps for each EN transition.
EN_RAMP_S = 50e-12
# Clock ages (ns after the unit's first REF rise) at which four-cycle means are
# taken, so late-clock and ordinary-clock histories line up.
AGES = (10, 30, 50, 75, 100, 200, 500, 1000, 1600, 1790)
FIELDS = ("vc_v", "delay_ns", "periods_back", "fb_minus_refm_ps", "up_ps", "dn_ps", "filter_fC")


def mean(values):
    values = [v for v in values if v is not None]
    return statistics.fmean(values) if values else None


def window(rows, origin_ns, age):
    """Four complete REF cycles starting ``age`` ns after the clock starts."""
    picked = [r for r in rows if age - 0.5 <= r["ref_ns"] - origin_ns < age + 3.5]
    if len(picked) != 4:
        return None
    out = {"age_ns": age, "unique_pairs": sum(r["pair"] == "unique" for r in picked)}
    for name in FIELDS:
        out[name] = mean(r[name] for r in picked)
    # A charge integral is a total over the window, not a per-cycle mean.
    charges = [r["filter_fC"] for r in picked]
    out["filter_fC"] = None if None in charges else sum(charges)
    out["periods_back"] = sorted({r["periods_back"] for r in picked if r["periods_back"] is not None})
    return out


def pulses(t, wave, level=HALF):
    """Every excursion above ``level``: start, half-rail width and peak."""
    out, start, peak = [], None, 0.0
    for i, v in enumerate(wave):
        if v >= level:
            if start is None:
                start = i
                if i:
                    a = wave[i - 1]
                    at = t[i - 1] + (level - a) / (v - a) * (t[i] - t[i - 1])
                else:
                    at = t[0]
                began, peak = at, v
            peak = max(peak, v)
        elif start is not None:
            a = wave[i - 1]
            end = t[i - 1] + (a - level) / (a - v) * (t[i] - t[i - 1])
            out.append({"at_ns": began * 1e9, "width_ps": (end - began) * 1e12, "peak_v": peak})
            start = None
    if start is not None:
        out.append({"at_ns": began * 1e9, "width_ps": None, "peak_v": peak})
    return out


def reset_causes(w, rows, events):
    """State of each reset input in the 1 ns before every RST assertion."""
    t = w["time"]
    rst = events["events"][TOP + "rst"]
    rises = ([0.0] if rst["initial_v"] >= HALF else []) + rst["rises_ns"]
    refs = [r["ref_ns"] for r in rows]
    out = []
    for at in rises:
        a, b = bisect_left(t, (at - 1) * 1e-9), bisect_right(t, at * 1e-9)
        i = bisect_right(refs, at) - 1
        item = {
            "rst_ns": at,
            "vc_v": rest_trace.sample(t, w["v(vc)"], max(at * 1e-9, t[0])),
            "over_max_v": max(w[f"v({SUP}over)"][a : max(b, a + 1)]),
            "timeout_max_v": max(w[f"v({SUP}pt)"][a : max(b, a + 1)]),
            "fault_n_min_v": None,
            "launch_ref_ns": refs[i] if i >= 0 else None,
            "launch_delay_ns": rows[i]["delay_ns"] if i >= 0 else None,
        }
        fault = w.get(f"v({TOP}fault_n)")
        if fault is not None:
            item["fault_n_min_v"] = min(fault[a : max(b, a + 1)])
        # The most recent launch can still be in flight at the assertion.
        done = [r for r in rows if r["delay_ns"] is not None and r["ref_ns"] + r["delay_ns"] <= at]
        item["last_arrived_delay_ns"] = done[-1]["delay_ns"] if done else None
        out.append(item)
    return out


def timeout_rst_pulses(requests, rst):
    """The RST pulse each timeout request causes: the first starting within 1 ns."""
    picked = []
    for request in requests:
        start = request["at_ns"]
        picked += [p for p in rst if start <= p["at_ns"] < start + 1][:1]
    return picked


def immediate_pairs(releases, rows):
    """Add the PFD pairing of the first REFM after each release, or why it has none."""
    out = []
    for release in releases:
        at = release["first_refm_ns"]
        row = None
        if at is not None:
            row = next((r for r in rows if r["refm_ns"] == at), None)
        if row is None:
            pair = {"pair": "no REFM" if at is None else "REFM outside the cycle table"}
        else:
            pair = {k: row[k] for k in ("pair", "fb_ns", "fb_launch_ns", "periods_back")}
        out.append({**release, "immediate_pair": pair})
    return out


def check_closure(path, report, staged_sha256):
    """Reject a report that did not simulate the staged deck and DUT."""
    closure = report.get("environment", {}).get("netlist_closure") or []
    found = [item.get("sha256") for item in closure]
    for kind, sha256 in staged_sha256.items():
        if sha256 not in found:
            raise ValueError(f"{path}: netlist closure lacks the staged {kind} {sha256}")
    return report


def check_worker(path, report, unit, dut_sha256):
    """Reject a unit whose own job did not verify that it ran the staged DUT.

    Only the DUT is compared: the worker rewrites the deck it runs, so the
    deck is identified from the report's own netlist closure instead.
    """
    remote = report.get("environment", {}).get("remote") or {}
    job = unit.get("job_id")
    for entry in filter(None, remote.get("fleet", [remote])):
        if (
            job
            and entry.get("job_id") == job
            and entry.get("netlist_closure_verified_by") == "worker"
            and unit["corner_id"] in entry.get("corner_ids", [])
            and dut_sha256 in [x.get("sha256") for x in entry.get("runner_netlist_closure", [])]
        ):
            return
    raise ValueError(f"{path}: job {job} has no worker evidence for the staged DUT {dut_sha256}")


def corner_of(process, unit):
    return process, unit.get("temperature_c"), unit.get("supply_v")


def staged_corner(request, ic):
    """The one staged corner that carries this start's preset."""
    (unit,) = [
        u
        for u in request["corners"]["units"]
        if all(u["supply_v"].get(k) == v for k, v in ic.items())
    ]
    return corner_of(unit["process"]["name"], unit)


def staged_experiment(staged, manifest, tag):
    """The staged request of one tag, and the hashes a report of it must carry."""
    path = staged / "requests" / f"{tag}.request.json"
    request = json.loads(path.read_text())
    deck = path.parent / request["netlist"]
    return request, {
        "deck": hashlib.sha256(deck.read_bytes()).hexdigest(),
        "DUT": manifest["staged_dut_sha256"],
    }


def attempt(path, report, unit, request, start, staged_sha256, max_step_s):
    """Return the summary entry and any traces for this attempt at one start."""
    entry = {"graded": False, "status": unit["status"]}
    try:
        listed = (Path(a) for a in _strings(unit.get("artifacts")))
        raw = next((p for p in listed if p.name == "waveform.raw" and p.is_file()), None)
        if raw is None:
            return entry, None
        if unit["status"] not in COMPLETED:
            return {**entry, "reduction_error": "attempt did not complete"}, None
        check_worker(path, report, unit, staged_sha256["DUT"])
        expected = sorted(m["name"] for m in request["measurements"])
        if sorted(m["name"] for m in unit.get("measurements", [])) != expected:
            raise ValueError(f"{path}: {unit['corner_id']} lacks the staged measurement set")
        problems = dllbench.axis_problems(str(path), {"corners": [unit]}, start)
        if problems:
            return {**entry, "reduction_error": "; ".join(problems)}, None
        entry.update(corner_id=unit["corner_id"], runtime_s=unit.get("runtime_s"))
        data = raw.read_bytes()
    except OSError as error:
        return {**entry, "reduction_error": repr(error)}, None

    try:
        wave = rest_trace.read_waveform(io.BytesIO(data))
        staged_detector = DETECTOR in request.get("options", {}).get("save_vectors", [])
        if (DETECTOR in wave) != staged_detector:
            expected = "present" if staged_detector else "absent"
            raise ValueError(f"waveform detector signal {DETECTOR} must be {expected} for the staged variant")
        rows, events, summary = reduce_unit(wave, max_step_s)
        check_ref_train(wave, unit, start["period_s"])
        check_waveform_start(wave, unit, max_step_s)
    except (ValueError, KeyError, IndexError) as error:
        return {**entry, "reduction_error": repr(error)}, None
    entry["waveform_sha256"] = hashlib.sha256(data).hexdigest()
    entry["row8"] = grade(unit["measurements"])
    return {**entry, **summary, "graded": True}, (rows, events)


def check_ref_train(wave, unit, period_s):
    """Check the external clock independently of reset, pairing and tap edges."""
    ref = wave["v(inn)"]
    rises = rest_trace.crossings(wave["time"], ref, 0.5)
    measured = next((m for m in unit["measurements"] if m["name"] == "tclk_edge"), None)
    if measured is not None:
        value = measured.get("value")
        if value is None or not math.isclose(rises[0], value, rel_tol=0, abs_tol=REF_TOL_S):
            raise ValueError(
                f"waveform first REF rise at {rises[0] * 1e9:g} ns disagrees with tclk_edge = {value} s"
            )

    first = dllbench.clock_start_s(unit["supply_v"]) + REF_RISE_OFFSET_S
    expected_count = math.ceil((STOP_NS * 1e-9 - first) / period_s)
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


def check_waveform_start(wave, unit, max_step_s):
    """Check the applied preset and enable stimulus in the capture itself."""
    t = wave["time"]
    supply = unit["supply_v"]
    measured = next(m["value"] for m in unit["measurements"] if m["name"] == "ic_seen")
    if supply["vic"] >= 0:
        preset = rest_trace.sample(t, wave["v(vc)"], PRESET_SAMPLE_S) / supply["Vdd"]
        if not math.isclose(preset, measured, rel_tol=0, abs_tol=PRESET_FRACTION_TOL):
            raise ValueError(f"waveform VCTRL/VDD at 50 ps ({preset:g}) disagrees with ic_seen ({measured:g})")
    # klt saves the vector used by the ic_seen card. Its disabled preset
    # sentinel distinguishes an unclamped start even if VCTRL lands on a rail.
    readback = rest_trace.sample(t, wave["v(icseen)"], PRESET_SAMPLE_S)
    if not math.isclose(readback, measured, rel_tol=0, abs_tol=PRESET_FRACTION_TOL):
        raise ValueError(f"waveform v(icseen) at 50 ps ({readback:g}) disagrees with ic_seen ({measured:g})")

    en = wave["v(enn)"]
    if (en[0] >= 0.5) != (supply["vton"] < 0):
        raise ValueError("waveform EN at time zero disagrees with the staged enable schedule")
    for rising, axes in ((True, ("vton", "vtre")), (False, ("vtdis",))):
        starts = [supply[axis] * 1e-9 for axis in axes if 0 <= supply[axis] * 1e-9 < t[-1]]
        observed = rest_trace.crossings(t, en, 0.5, rising=rising)
        # The disable edge can be abrupt near the end of the ramp window.
        # Crossing interpolation can shift it by a saved time step.
        if len(observed) != len(starts) or any(
            not start - max_step_s <= edge <= start + EN_RAMP_S + max_step_s
            for edge, start in zip(observed, starts)
        ):
            direction = "rises" if rising else "falls"
            raise ValueError(f"waveform EN {direction} disagree with the staged enable schedule")


def load_reports(envelopes, experiments):
    """Decode every present report and check that it is of this experiment."""
    reports = {}
    for tag, paths in envelopes.items():
        for path in paths:
            if not path.exists():
                continue
            try:
                report = json.loads(path.read_text())
            except (OSError, ValueError) as error:
                print(f"{path}: skipping unreadable report: {error!r}", file=sys.stderr, flush=True)
                continue
            reports[path] = check_closure(path, report, experiments[tag][1])
    return reports


def select_units(manifest, experiments, envelopes, reports):
    """Yield the latest usable attempt, or the latest failure, per staged start."""
    for request in manifest["requests"]:
        tag = request["tag"]
        staged_request, staged_sha256 = experiments[tag]
        units = [
            (path, c)
            for path in envelopes.get(tag, [])
            if path in reports
            for c in reports[path].get("corners", [])
        ]
        for state in request["states"]:
            corner = staged_corner(staged_request, state["ic"])
            # A retry may rerun one start, so it answers for that start alone.
            start = {"period_s": request["period_s"], "states": [state]}
            chosen = None
            # Latest first; keep the latest unit unless an earlier one is usable.
            for path, unit in reversed(units):
                if corner_of(unit.get("process"), unit) != corner:
                    continue
                tried = attempt(
                    path,
                    reports[path],
                    unit,
                    staged_request,
                    start,
                    staged_sha256,
                    manifest["tmax_s"],
                )
                if tried[1] is not None:
                    chosen = tried
                    break
                if chosen is None:
                    chosen = tried
            entry, traces = chosen or ({"graded": False, "status": "not collected"}, None)
            yield state["name"], {"tag": tag, **entry}, traces


def power_up(rows, events):
    """Masking of the first REF when RST starts low, so that no release records it."""
    if events["events"][TOP + "rst"]["initial_v"] >= HALF:
        return None
    first = rows[0]
    return {
        "first_ref_ns": first["ref_ns"],
        "first_refm_ns": first["refm_ns"],
        # Without a unique REFM for the first REF the trace cannot tell
        # a masked edge from an unattributed one.
        "raw_rises_skipped": None if first["refm_ns"] is None else 0,
        "pair": first["pair"],
    }


def grade(measurements):
    """Row-8 quantities exactly as the envelope reports them."""
    m = {x["name"]: x for x in measurements}
    names = ("perr", "vcpp", "vcmax", "vcmin", "rail_hi", "rail_lo", "lock_end")
    out = {n: {k: m.get(n, {}).get(k) for k in ("value", "status")} for n in names}
    delays = [x["value"] for n, x in m.items() if n.startswith("d8_") and x.get("value") is not None]
    out["final_window_delays"] = len(delays)
    out["final_delay_mean_ns"] = None if not delays else statistics.fmean(delays) * 1e9
    perr, vcpp, hi, lo = (out[n]["value"] for n in ("perr", "vcpp", "rail_hi", "rail_lo"))
    # The row-8 Locked predicate and rail-park test, as dllbench applies them.
    out["locked"] = None not in (perr, vcpp) and perr <= 0.02 and vcpp <= dllbench.VC_PP_MAX
    out["on_rail"] = None in (hi, lo) or min(hi, lo) < dllbench.RAIL_MARGIN
    out["failed_measurements"] = sorted(n for n, x in m.items() if x.get("status") == "fail")
    out["absent_measurements"] = sorted(n for n, x in m.items() if x.get("value") is None)
    out["measurement_count"] = len(m)
    return out


def reduce_unit(w, max_step_s):
    t = w["time"]
    if not t or t[0] != 0:
        raise ValueError("waveform must start at time zero")
    # Allow for rounding when two separately printed timestamps are subtracted.
    if any(b - a > max_step_s * (1 + 1e-8) for a, b in pairwise(t)):
        raise ValueError(f"waveform has a gap above the staged maximum step of {max_step_s:g} s")
    rows, events = rest_trace.analyse(w, STOP_NS)
    if not rows:
        raise ValueError("no complete REF cycle")
    first_ref = rows[0]["ref_ns"]
    delays = [r["delay_ns"] for r in rows if r["delay_ns"] is not None]
    periods = {}
    for r in rows:
        if r["periods_back"] is not None:
            periods[r["periods_back"]] = periods.get(r["periods_back"], 0) + 1
    tail = [r for r in rows if r["ref_ns"] >= STOP_NS - 200]
    requests = pulses(t, w[f"v({SUP}pt)"])
    summary = {
        "first_ref_ns": first_ref,
        "launches_traced": len(delays),
        "launches_untraced": len(events["untraced_ref_ns"]),
        "delay_min_ns": min(delays, default=None),
        "delay_max_ns": max(delays, default=None),
        "vc_min_v": min(w["v(vc)"]),
        "vc_max_v": max(w["v(vc)"]),
        "pair_counts": events["pair_counts"],
        "periods_back_counts": periods,
        "last_200ns": {
            name: mean(r[name] for r in tail) for name in FIELDS if name != "periods_back"
        },
        "windows": [x for x in (window(rows, first_ref, a) for a in AGES) if x],
        "resets": reset_causes(w, rows, events),
        "reset_releases": immediate_pairs(events["reset_releases"], rows),
        "power_up": power_up(rows, events),
        "timeout_request_pulses": requests,
        "timeout_rst_pulses": timeout_rst_pulses(requests, pulses(t, w[f"v({TOP}rst)"])),
        "over_rises_ns": events["events"][SUP + "over"]["rises_ns"],
        "over_initial_v": events["events"][SUP + "over"]["initial_v"],
        "fault_n_falls_ns": events["events"].get(TOP + "fault_n", {}).get("falls_ns"),
        "lock_max_fraction": events["events"]["lockn"]["max_v"],
    }
    return rows, events, summary


def write_cycles(path, rows):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    # Fixed mtime so a rerun over the same waveform reproduces the bytes.
    path.write_bytes(gzip.compress(buffer.getvalue().encode(), mtime=0))


def main(argv):
    staged, out = Path(argv[0]), Path(argv[1]).resolve()
    manifest = json.loads((staged / "manifest.json").read_text())
    envelopes = {}
    for arg in argv[2:]:
        tag, path = arg.split("=", 1)
        envelopes.setdefault(tag, []).append(Path(path))
    if out.exists() and any(out.iterdir()):
        raise ValueError(f"{out}: output directory is not empty")
    experiments = {
        r["tag"]: staged_experiment(staged, manifest, r["tag"]) for r in manifest["requests"]
    }
    # Check every report before writing anything.
    reports = load_reports(envelopes, experiments)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        bundle = Path(tmp) / "results"
        bundle.mkdir()
        if out.is_dir():
            shutil.copystat(out, bundle)
        write_results(bundle, select_units(manifest, experiments, envelopes, reports))
        # A completed bundle always contains summary.json. On the same filesystem
        # rename can replace an empty directory, but never another complete bundle.
        try:
            bundle.rename(out)
        except OSError as error:
            if error.errno in (errno.EEXIST, errno.ENOTEMPTY):
                raise ValueError(f"{out}: output directory is not empty") from error
            raise


def write_results(out, selected):
    result = {}
    for name, entry, traces in selected:
        if traces is not None:
            rows, events = traces
            write_cycles(out / f"{name}.cycles.csv.gz", rows)
            (out / f"{name}.events.json").write_text(json.dumps(events, indent=2) + "\n")
        result[name] = entry
        if entry["graded"] or "reduction_error" in entry:
            print(name, "graded" if entry["graded"] else entry, flush=True)
    (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")


def _strings(value):
    """Every string inside an envelope's artifacts block."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(sys.argv[1:])
