"""Reduce one #516 release control or matched row-8 s3 run to event and sample traces."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import sys
import tempfile
from bisect import bisect_right
from itertools import pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rest_summary as rs
import rest_trace as rt
from near_lock_starts import dllbench


def save_csv(path, rows):
    with gzip.open(path, "wt", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def reduce(raw, request, envelope, out):
    if out.exists():
        raise FileExistsError(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "traces"
        stage.mkdir()
        write_traces(raw, request, envelope, stage)
        stage.rename(out)


def write_traces(raw, request, envelope, out):
    req = json.loads(request.read_text())
    report = json.loads(envelope.read_text())
    (unit,) = report["corners"]
    if unit["status"] not in ("pass", "fail") or unit["engine_exit_code"] != 0:
        raise ValueError("control did not complete")
    if sorted(m["name"] for m in req["measurements"]) != sorted(
        m["name"] for m in unit["measurements"]
    ):
        raise ValueError("report does not contain the staged measurement set")
    deck = request.parent / req["netlist"]
    deck_hash = hashlib.sha256(deck.read_bytes()).hexdigest()
    if report["environment"]["netlist_sha256"] != deck_hash:
        raise ValueError("report does not identify the staged deck")
    listed = Path(unit["artifacts"]["raw"])
    data = raw.read_bytes()
    raw_hash = hashlib.sha256(data).hexdigest()
    if listed.is_file():
        if not raw.samefile(listed) and hashlib.sha256(listed.read_bytes()).hexdigest() != raw_hash:
            raise ValueError("waveform differs from this unit's artifact")
    elif raw.parts[-2:] != listed.parts[-2:]:
        raise ValueError("waveform does not match this unit's artifact path")
    staged_dut = deck.parent / "dut/dll_top.spice"
    dut_hash = hashlib.sha256(staged_dut.read_bytes()).hexdigest() if staged_dut.is_file() else None
    if dut_hash:
        rs.check_closure(envelope, report, {"DUT": dut_hash})
    wave = rt.read_waveform(io.BytesIO(data))
    del data
    t = wave["time"]
    loaded = "v(inn)" in wave
    vdd = unit["supply_v"]["Vdd"]
    half = vdd / 2
    fields = (
        {
            "ref": "inn",
            "fb": "tn8",
            **{f"tap{i}": f"tn{i}" for i in range(8)},
            "rst": rt.TOP + "rst",
            "rstb": rt.SUP + "rstb",
            "refm": rt.TOP + "refm",
            "over": rt.SUP + "over",
            "timeout": rt.SUP + "pt",
            "fault_n": rt.TOP + "fault_n",
            "vc": "vc",
            "en": "enn",
            "lock": "lockn",
        }
        if loaded
        else {
            "ref": "ref",
            "fb": "tapn",
            "rst": "rst",
            "refm": "refm",
            "over": "xdut.over",
            "timeout": "xdut.pt",
            "fault_n": "fault_n",
            "vc": "vctrl",
            "en": "en",
        }
    )
    signals = {k: wave[f"v({v})"] for k, v in fields.items() if f"v({v})" in wave}
    required = {"ref", "fb", "rst", "refm", "over", "timeout", "vc"}
    if not required <= signals.keys():
        raise ValueError(f"missing control signals: {required - signals.keys()}")
    if (
        not t
        or any(b <= a for a, b in pairwise(t))
        or not all(
            len(values) == len(t) and all(map(math.isfinite, values)) for values in signals.values()
        )
    ):
        raise ValueError("incomplete or nonfinite waveform")
    stop_token = req["analysis"]["args"].split()[1].lower()
    scales = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "s": 1.0}
    stop = (
        float(stop_token[:-1]) * scales[stop_token[-1]]
        if stop_token[-1] in scales
        else float(stop_token)
    )
    if not math.isclose(t[-1], stop, abs_tol=1e-15):
        raise ValueError("waveform does not reach the staged stop time")
    timeline = {}
    for k, signal in signals.items():
        if k == "vc":
            continue
        normalized = k in ("ref", "fb", "en", "lock") or k.startswith("tap")
        level = 0.5 if loaded and normalized else half
        timeline[k] = {
            "initial": signal[0],
            "rises": rt.crossings(t, signal, level),
            "falls": rt.crossings(t, signal, level, False),
        }
    ref, rst = timeline["ref"], timeline["rst"]
    releases = rt.release_edges(
        ref["rises"], timeline["refm"]["rises"], timeline["fb"]["rises"], rst["rises"], rst["falls"]
    )
    for r, at in zip(releases, rst["falls"], strict=True):
        stop = rt.first_between(rst["rises"], at, math.inf) or t[-1]
        idx = bisect_right(ref["rises"], at)
        next_two = ref["rises"][idx : idx + 2]
        r["second_ref_ns"] = (
            next_two[1] * 1e9 if len(next_two) == 2 and next_two[1] < stop else None
        )
        r["ref_level_at_release"] = rt.sample(t, signals["ref"], at)
        r["vc_at_release_v"] = rt.sample(t, signals["vc"], at)
        count = r["raw_rises_skipped"]
        if count is None:
            r["mask_grade"] = "ungraded"
        else:
            second = count == 1 and r["first_refm_launch_ns"] == r["second_ref_ns"]
            r["mask_grade"] = "pass" if second else "fail"
    pulses = rs.pulses(t, signals["rst"], half)
    summary = {
        "process": unit["process"],
        "supply_v": vdd,
        "temperature_c": unit["temperature_c"],
        "deck_sha256": deck_hash,
        "staged_dut_sha256": dut_hash,
        "raw_sha256": raw_hash,
        "initial_rst_v": signals["rst"][0],
        "rst_pulses": pulses,
        "releases": releases,
        "diagnostics": unit["diagnostics"],
    }
    if loaded:
        if (unit["process"], vdd, unit["temperature_c"]) != ("mos_ss", 1.08, 125):
            raise ValueError("loaded control uses the ss thresholds of rest_trace")
        rows, events = rt.analyse(wave, round(t[-1] * 1e9))
        paths = [row for row in rows if row["delay_ns"] is not None]
        delays = [row["delay_ns"] for row in paths]
        summary["physical_launches"] = {
            "ref_rises": events["ref_rises"],
            "traced": events["ref_rises"] - len(events["untraced_ref_ns"]),
            "untraced_ref_ns": events["untraced_ref_ns"],
            "min_ns": min(delays, default=None),
            "max_ns": max(delays, default=None),
            "last_complete_ns": delays[-1] if delays else None,
        }
        summary["reset_causes"] = rs.reset_causes(wave, rows, events)
        summary["releases"] = rs.immediate_pairs(releases, rows)
        rst_rises_ns = [at * 1e9 for at in rst["rises"]]
        for r in summary["releases"]:
            at = r["release_ns"]
            stop = next((edge for edge in rst_rises_ns if edge > at), math.inf)
            path = next(
                (
                    row
                    for row in paths
                    if at < row["ref_ns"] and row["ref_ns"] + row["delay_ns"] < stop
                ),
                None,
            )
            r["first_complete_launch_ns"] = path["ref_ns"] if path else None
            r["first_complete_delay_ns"] = path["delay_ns"] if path else None
        summary["observed_lock_max_fraction"] = max(signals["lock"])
        vals = dllbench.evidence.mvals(unit)
        if "d8_64" in vals:
            if not math.isclose(t[-1], 2e-6):
                raise ValueError("full row-8 control requires 2 us")
            if (
                signals["rst"][0] >= half
                or signals["en"][0] < 0.5
                or abs(vals["ic_seen"] - 0.5) > 0.02
            ):
                raise ValueError(
                    "matched s3 trace did not start with RST low, EN high and the midrange preset"
                )
            state = {"ic": {key: unit["supply_v"][key] for key in dllbench.AXES}, "ref_ns": 0}
            summary["acquisition"] = dllbench.grade_corner("end", 1e-9, state, vals, 0.02)
        save_csv(out / "cycles.csv.gz", rows)
    # Preserve every crossing without committing multi-megabyte rawfiles.
    with gzip.open(out / "crossings.json.gz", "wt") as stream:
        json.dump(timeline, stream)
    # Keep original solver samples at launch, through each release, and at the end.
    last = t[-1] * 1e9
    windows = [(0, 5), (max(0, last - 5), last)]
    for pulse in pulses:
        start = pulse["at_ns"]
        windows.append((start - 3, start + 2))
    for r in releases:
        at = r["release_ns"]
        windows.append((at - 1, max(at + 3, (r["first_refm_ns"] or at) + 1)))
    merged = []
    for a, b in sorted((max(0, a), min(last, b)) for a, b in windows):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    excerpt = {"time": t, **{f"v({fields[k]})": v for k, v in signals.items()}}
    rt.write_excerpt(out / "samples.csv.gz", excerpt, merged)
    (out / "grade.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("raw", "request", "envelope", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    reduce(args.raw, args.request, args.envelope, args.out)
