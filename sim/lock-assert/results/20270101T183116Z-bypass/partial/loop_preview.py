#!/usr/bin/env python3
"""Per-unit preview of an incomplete paired bypass run (#557). NOT the graded result.

Usage, from the repository root:
    python3 -I <run>/partial/loop_preview.py <run> <new output json>

`assert_probe.py evaluate` and `bypass_probe.py replay` refuse a run with a lost shard, so
this applies their own per-unit functions to each collected corner instead:

- `assert_probe.loop_corner`: the exact 64-cycle predicate, 128-cycle deadline and row 12
  interval rules, from the unit's envelope measurements alone;
- `bypass_probe.assertion_summary`: signed margin and the flag edges of each acquisition;
- `bypass_probe.loop_wave` and `observations`, for a corner whose candidate waveform is
  present: the waveform is checked against the envelope's tap samples and flag crossings,
  then sampled at every switch opening and at quiet. A corner with only one side gets
  that side alone. Only the waveform path lookup is replaced (see `read_wave` below).
- `tracking` (here): the candidate's copy at fixed times while its switch conducts.

Not run: evaluate's envelope-level checks (three units, deck and DUT identity, model
sections, capture duration) and the isolated sensor replays. Each side's envelope is
`loop/f100.envelope.json`, or `loop/f100.partial.envelope.json.gz` as archived.
"""
import gzip
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[5] if "results" in Path(__file__).resolve().parts else Path.cwd()
sys.path.insert(0, str(REPO / "sim/lock-assert"))
sys.path.insert(0, str(REPO / "sim/harness"))
import assert_probe as probe  # noqa: E402
import bypass_probe as bp  # noqa: E402

LABEL = {"mos_tt": "tt / 1.20 V / 27 °C", "mos_ss": "ss / 1.08 V / 125 °C", "mos_ff": "ff / 1.32 V / −40 °C"}
PHASES = (("acquisition", "power-up"), ("reenable", "re-enable"))


def envelope(loop):
    path = loop / "f100.envelope.json"
    if path.exists():
        return json.loads(path.read_text())
    path = loop / "f100.partial.envelope.json.gz"
    if not path.exists():
        return None
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def read_wave(directory, tag, corner, env, signals):
    """bypass_probe.read_wave for either artifact layout of this run.

    The first submission keeps a unit under artifacts/<tag>/<job>/<corner>/. `klt sim --resume`
    harvests it into artifacts/<tag>/<corner>/ and the resumed envelope records that path, which
    lock_history.waveform_path refuses for a run of several jobs. Accept exactly those two
    shapes, for this corner's own directory name and job.
    """
    cid = probe.evidence.pvt_id(corner)
    if corner["corner_id"] != cid:
        raise ValueError("corner ID disagrees with process, supply or temperature")
    name = cid.translate(str.maketrans({"/": "_", "=": None, "-": "n", ".": "p"}))
    raw = Path(corner["artifacts"]["raw"])
    parts, job = raw.parent.parts, corner.get("job_id")
    if parts[-3:] == ("artifacts", tag, name):
        rel = parts[-3:]
    elif job and parts[-4:] == ("artifacts", tag, job, name):
        rel = parts[-4:]
    else:
        raise ValueError("raw artifact path disagrees with request, corner or shard")
    if raw.name != "waveform.raw":
        raise ValueError("invalid waveform name")
    path = Path(directory).joinpath(*rel, "waveform.raw")
    with (path.open("rb") if path.exists() else gzip.open(path.with_suffix(".raw.gz"), "rb")) as stream:
        wave = bp.waveform.read_waveform(stream, ["time", *signals])
    bp.waveform.check_grid(wave, bp.RUN, 10e-12)
    return wave


bp.read_wave = read_wave


TRACK_AT_NS = (5, 10, 20, 30, 40, 50, 60, 905, 910, 920, 930, 940, 950, 960)


def tracking(wave):
    """The candidate's copy while its switch conducts: slew of vsb and vsa over +-0.5 ns,
    the summed channel conductance and the summed absolute channel current."""
    t = wave["time"]
    g = [a + b for a, b in zip(*(wave[bp.channel(d, "gds")] for d in "np"))]
    ids = [abs(a) + abs(b) for a, b in zip(*(wave[f"i({bp.channel(d, 'ids')})"] for d in "np"))]

    def at(signal, when):
        return bp.waveform.sample(t, wave[signal], when)

    rows = []
    for ns in TRACK_AT_NS:
        a, d = ns * 1e-9, 0.5e-9
        gds = bp.waveform.sample(t, g, a)
        if min(bp.waveform.segment(t, g, a - d, a + d)[1]) < bp.G_ON:
            continue  # the switch opened inside the slope window
        vsa, vsb = f"v({bp.MOV}.vsa)", f"v({bp.MOV}.vsb)"
        rows.append({"ns": ns, "vc_v": at("v(vc)", a), "lag_mv": 1e3 * (at(vsa, a) - at(vsb, a)),
                     "vsb0_minus_vsb_mv": 1e3 * (at(f"v({bp.MOV}.vsb0)", a) - at(vsb, a)),
                     "vsb_slew_mv_per_ns": 1e-6 * (at(vsb, a + d) - at(vsb, a - d)) / (2 * d),
                     "vsa_slew_mv_per_ns": 1e-6 * (at(vsa, a + d) - at(vsa, a - d)) / (2 * d),
                     "gds_us": 1e6 * gds, "abs_ids_ua": 1e6 * bp.waveform.sample(t, ids, a)})
    return rows


def f(x, n=3):
    return "-" if x is None else f"{x:.{n}f}"


def table(head, rows):
    print("| " + " | ".join(head) + " |")
    print("|" + "---|" * len(head))
    for row in rows:
        print("| " + " | ".join(str(c) for c in row) + " |")
    print()


def main(run, output):
    report = {"issue": 557, "corners": {},
              "note": "SIMULATED, never measured. Mixed model, reduced corners. Per-unit PREVIEW of an incomplete "
                      "run: evaluate's envelope checks and the isolated replays were not run. Not a graded result."}
    envs = {}
    for variant in bp.VARIANTS:
        loop = run / variant / "loop"
        manifest = probe.evidence.load(str(loop / "manifest.json"))
        request = probe.evidence.load(str(loop / "requests/f100.request.json"))
        env = envs[variant] = envelope(loop)
        if env is None:
            report.setdefault("sides_without_envelope", []).append(variant)
            continue
        req = dict(manifest["requests"][0], lock_end_s=probe.sample_time(request, "lock_end"), historical=False)
        for corner in env["corners"]:
            tag = corner["process"]
            entry = report["corners"].setdefault(tag, {"sides": {}, "not_collected": []})
            if corner.get("status") not in ("pass", "fail"):
                entry["not_collected"].append(variant)
                continue
            graded = probe.loop_corner(corner, req, manifest)
            entry["sides"][variant] = {"job_id": corner.get("job_id"), "runtime_s": corner.get("runtime_s"),
                                       "status": corner["status"], "corner": corner["corner_id"],
                                       "diagnostics": sorted({d["code"] for d in corner.get("diagnostics", [])}),
                                       "graded": graded, "assertions": bp.assertion_summary(graded, corner)}
            entry.setdefault("_corner", {})[variant] = corner
    for tag, entry in report["corners"].items():
        corners = entry.pop("_corner", {})
        if "bypass" not in corners:
            continue
        waves = {v: bp.loop_wave(run, v, c, envs[v]) for v, c in corners.items()}
        trace = bp.observations(waves, corners["bypass"]["supply_v"]["Vdd"])
        trace["allowance_0031_mv"] = {"mos_tt": 41, "mos_ss": 26}.get(tag)
        if trace["allowance_0031_mv"] is not None:
            for row in trace["samples"]:
                if row["event"].endswith("_quiet"):
                    for v in waves:
                        row[v]["headroom_0031_mv"] = trace["allowance_0031_mv"] - abs(row[v]["lag_mv"])
        trace["tracking"] = tracking(waves["bypass"])
        entry["trace"] = trace
    with open(output, "x") as stream:
        json.dump(report, stream, indent=1, allow_nan=False)
        stream.write("\n")

    print("### Collected loop units: row 8 on the final 64-cycle window\n")
    rows = []
    for tag in LABEL:
        for v, s in report["corners"].get(tag, {"sides": {}})["sides"].items():
            w, g = s["graded"]["final_window"], s["graded"]
            rows.append([LABEL[tag], v, f"{f(w['delay_mean_ps'], 2)} / {f(w['delay_min_ps'], 2)} / {f(w['delay_max_ps'], 2)}",
                         f(w["ripple_mv"]), f(g["vctrl"]["final_v"], 4), f"{f(w['clear_low_v'])} / {f(w['clear_high_v'])}",
                         "pass" if w["row8_pass"] else "**FAIL**", f(s["runtime_s"], 1), ", ".join(s["diagnostics"]) or "none"])
    table(["corner", "side", "T8 delay mean / min / max (ps)", "ripple (mV)", "VCTRL final (V)", "clear of VSS / VDD (V)",
           "row 8", "unit run time (s)", "simulator notices"], rows)

    print("### Collected loop units: assertion, exact predicate (times in ns)\n")
    rows = []
    for tag in LABEL:
        for phase, name in PHASES:
            for v, s in report["corners"].get(tag, {"sides": {}})["sides"].items():
                a = s["assertions"][phase]
                m = a.get("signed_margin_ns")
                rows.append([LABEL[tag], name, v, f(a.get("window_end_ns")), f(a.get("deadline_ns")), f(a.get("lock_rise_ns")),
                             "-" if m is None else f"{m:+.3f}", a.get("verdict", "-"),
                             json.dumps(a["row12_faults"]) if a.get("row12_faults") else "none"])
    table(["corner", "acquisition", "side", "first sustained window end", "deadline", "`LOCK` rise",
           "margin (deadline − rise)", "verdict", "`row12_faults`"], rows)

    print("### Collected loop units: flag edges in each acquisition (VDD/2 crossings; count / last edge in ns / level at its end)\n")
    rows = []
    for tag in LABEL:
        for phase, name in PHASES:
            for v, s in report["corners"].get(tag, {"sides": {}})["sides"].items():
                a = s["assertions"][phase]
                rows.append([LABEL[tag], name, v, *(f"{a[k]['edges']} / {f(a[k]['last_edge_ns'])} / "
                                                   f"{'high' if a[k]['end_high'] else 'low'}" for k in ("s1", "s2n", "still"))])
    table(["corner", "acquisition", "side", "`s1`", "`s2_n`", "`STILL`"], rows)

    print("### Collected loop units: what gated the count after the re-enable (times in ns)\n")
    rows = []
    for tag in LABEL:
        for v, s in report["corners"].get(tag, {"sides": {}})["sides"].items():
            g = s["graded"]
            gate, a = g["reenable"].get("gating") or {}, g["reenable"].get("assertion") or {}
            rows.append([LABEL[tag], v, f(g["vctrl"].get("within_5mV_of_final_ns"), 2), f(gate.get("phase_flags_true_ns")),
                         f(gate.get("vctrl_left_to_go_mv"), 1), f(a.get("window_end_ns")), f(gate.get("still_last_rise_ns")),
                         f(gate.get("still_after_5mV_settle_ns")), f(gate.get("still_after_window_end_ns")),
                         f(gate.get("good_last_rise_ns")), f(gate.get("good_to_lock_ns"))])
    table(["corner", "side", "VCTRL within 5 mV", "both flags high from", "VCTRL left then (mV)", "window end",
           "`STILL` last rise", "after 5 mV settle", "after window end", "`good` last rise", "`good` to `LOCK`"], rows)

    for tag in LABEL:
        trace = report["corners"].get(tag, {}).get("trace")
        if not trace:
            continue
        sides = [v for v in bp.VARIANTS if v in report["corners"][tag]["sides"]]
        print(f"### {LABEL[tag]}: switch conduction on the candidate (50 µS threshold)\n")
        rows = []
        for name, lo, hi in (("power-up", 0, 800), ("disabled", 800, 900), ("re-enable", 900, 2000)):
            pulses = [p for p in trace["s2_n_low"] if lo <= p["low_ns"] < hi]
            spans = [s for s in trace["conducting_ns"] if lo <= s[0] < hi]
            opens = [s[1] for s in spans if s[1] is not None]
            rows.append([name, len(spans), f(spans[0][0]) if spans else "-",
                         "closed at the stop" if any(s[1] is None for s in spans) else f(max(opens, default=None)),
                         len(pulses), sum(1 for p in pulses if p["close_ns"]), sum(1 for p in pulses if p["already_on"]),
                         sum(1 for p in pulses if not p["close_ns"] and not p["already_on"]),
                         sum(1 for p in pulses if p["s1_also_low"]),
                         f(max((p["peak_gds_us"] for p in pulses), default=None), 0),
                         f(max((p["peak_abs_ids_ua"] for p in pulses), default=None), 1)])
        table(["interval", "conducting intervals", "first closes (ns)", "last opens (ns)", "`s2_n` low pulses",
               "closed the switch", "switch already on", "no conduction", "`s1` also low", "peak gds (µS)",
               "peak abs ids (µA)"], rows)
        print(f"### {LABEL[tag]}: the candidate's copy while its switch conducts\n")
        table(["t (ns)", "VCTRL (V)", "`vsa − vsb` (mV)", "`vsb0 − vsb` (mV)", "`vsb` slew (mV/ns)", "`vsa` slew (mV/ns)",
               "switch gds (µS)", "switch abs ids (µA)"],
              [[r["ns"], f(r["vc_v"], 4), f(r["lag_mv"], 2), f(r["vsb0_minus_vsb_mv"], 2), f(r["vsb_slew_mv_per_ns"], 2),
                f(r["vsa_slew_mv_per_ns"], 2), f(r["gds_us"], 0), f(r["abs_ids_ua"], 2)] for r in trace["tracking"]])
        print(f"### {LABEL[tag]}: taps at switch openings and at quiet (mV, common timestamps; sides: {', '.join(sides)})\n")
        samples = trace["samples"]
        opens = [s for s in samples if s["event"] == "open"]
        keep = samples
        if len(opens) > 12:
            ids = set()
            for lo, hi in ((0, 800), (800, 900), (900, 2000)):
                seg = [s for s in opens if lo <= s["ns"] < hi]
                ids |= {id(s) for s in seg[:2] + seg[-2:]}
                ids |= {id(s) for s in sorted(seg, key=lambda s: -abs(s["bypass"]["lag_mv"]))[:1]}
                ids |= {id(s) for s in sorted(seg, key=lambda s: -abs(s["bypass"]["vsb_step_mv"]))[:1]}
            keep = [s for s in samples if s["event"] != "open" or id(s) in ids]
        rows = []
        for s in keep:
            b, c = s["bypass"], s.get("control")
            rows.append([f(s["ns"]), s["event"], f(s["track_v"]), f(c["lag_mv"], 2) if c else "-", f(b["lag_mv"], 2),
                         f(b["vsb_step_mv"], 2), f"{f(b['upper_mv'], 2)} / {f(b['lower_mv'], 2)}",
                         f"{f(c['upper_mv'], 2)} / {f(c['lower_mv'], 2)}" if c else "-",
                         " / ".join(f(x["headroom_0031_mv"], 1) if x and "headroom_0031_mv" in x else "-" for x in (c, b))])
        table(["t (ns)", "event", "`TRACK` (V)", "control `vsa − vsb`", "candidate `vsa − vsb`", "candidate `vsb` step",
               "candidate tap drops up / down", "control tap drops up / down", "0031 estimate minus abs lag, control / candidate"], rows)
        if len(keep) != len(samples):
            lags = [abs(s["bypass"]["lag_mv"]) for s in opens]
            steps = [abs(s["bypass"]["vsb_step_mv"]) for s in opens]
            print(f"The table keeps the first two and last two openings of each interval and its largest lag and step; "
                  f"all {len(opens)} are in the JSON. Over all openings the candidate's absolute lag spans "
                  f"{min(lags):.2f} to {max(lags):.2f} mV and its absolute `vsb` step {min(steps):.3f} to {max(steps):.3f} mV.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), sys.argv[2]))
