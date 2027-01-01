#!/usr/bin/env python3
"""Stage and replay the paired decision 0033 experiment on the 0035 sensor (#557)."""

import argparse
import gzip
import json
import math
import os
import sys
from bisect import bisect_left
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assert_probe as probe  # noqa: E402
import lock_history  # noqa: E402
import waveform  # noqa: E402

VARIANTS = ("control", "bypass")
CONTROL = "c1ad68d5953903b20fda0420dc20ef8ce7f1cee137d36af8633785e18936416c"
DET = probe.DET
MOV = f"{DET}.xmov"
TRACK = f"v({DET}.track)"
FLAGS = {"t_s1": f"v({DET}.s1)", "t_s2n": f"v({DET}.s2_n)", "t_still": f"v({DET}.still)"}
G_ON = 50e-6  # S, a 20 kohm parallel path. A diagnostic threshold, independent of row 12.
RUN = 2e-6


def bypass(control):
    """Only the phase NAND, TRACK pin, inverter and transmission gate differ."""
    if probe._sha(control) != CONTROL:
        raise ValueError("expected the #545 / 0035 control export c1ad68d5")
    return (control
            .replace(b"XMOV VCTRL still VDD VSS vmov_cmp",
                     b"XTRACK s1 s2_n track VDD VSS nand2_lv\n"
                     b"XMOV VCTRL still track VDD VSS vmov_cmp")
            .replace(b".subckt vmov_cmp VCTRL STILL VDD VSS", probe.TRACK_SIGNATURE)
            .replace(b"XRL1 vsb0", b"XINVTR TRACK track_b VDD VSS inv_lv\n"
                     b"XSWN vsb0 TRACK vsb VSS sg13_lv_nmos w=2u l=0.13u ng=1 m=1\n"
                     b"XSWP vsb0 track_b vsb VDD sg13_lv_pmos w=4u l=0.13u ng=1 m=1\n"
                     b"XRL1 vsb0"))


def detectors(root):
    control, candidate = [(root / v / "lock_detector.spice").read_bytes() for v in VARIANTS]
    if candidate != bypass(control):
        raise ValueError("archived candidate differs from the bypass of the archived control")
    return control, candidate


def channel(device, quantity):
    return f"@n.{MOV}.xsw{device}.nsg13_lv_{device}mos[{quantity}]"


def vectors(variant):
    signals = ["v(vc)", "v(vrh)", *FLAGS.values(),
               *(f"v({MOV}.{s})" for s in probe.SENSOR_NODES)]
    if variant == "bypass":
        signals += [TRACK, f"v({MOV}.track_b)", f"v({MOV}.vsb0)"]
        signals += [channel(d, q) for d in "np" for q in ("gds", "ids")]
    return signals


def make(root, osdi):
    control = Path(probe.DETECTOR).read_bytes()
    pair = control, bypass(control)
    root.mkdir(parents=True)
    for variant, detector in zip(VARIANTS, pair):
        probe.make(root / variant, osdi, detector=detector, save_vectors=vectors(variant))


def quiet(t, vc, start, stop):
    """First solver sample after the last departure from the final ±5 mV band."""
    first = bisect_left(t, start)
    end = len(t) if stop == RUN else bisect_left(t, stop)
    if end <= first:
        raise ValueError("empty acquisition")
    final = vc[end - 1]
    last_outside = next((i for i in range(end - 1, first - 1, -1)
                         if abs(vc[i] - final) > 0.005), first - 1)
    return t[last_outside + 1]


def conduction(t, s2, g, ids, vdd):
    """Find conduction during each s2_n pulse and up to one cycle after.

    A short pulse can end before its switch response starts. Keep existing
    conduction separate from new closures, including while s1 also fails.
    """
    closes = waveform.crossings(t, g, G_ON)
    opens = waveform.crossings(t, g, G_ON, rising=False)
    starts = ([t[0]] if g[0] >= G_ON else []) + closes
    spans = list(zip(starts, opens + [None]))
    lows = ([t[0]] if s2[0] < vdd / 2 else []) + waveform.crossings(t, s2, vdd / 2, rising=False)
    rises = waveform.crossings(t, s2, vdd / 2)
    pulses = []
    for a, b, up in zip(lows, lows[1:] + [t[-1]], rises + [None]):
        if up is not None:
            b = min(b, up + probe.PERIOD)
        i, j = bisect_left(t, a), bisect_left(t, b)
        j = max(i + 1, j)
        pulses.append({
            "low_ns": a * 1e9, "rise_ns": None if up is None else up * 1e9, "until_ns": b * 1e9,
            "already_on": waveform.sample(t, g, a) >= G_ON,
            "close_ns": [u * 1e9 for u in closes[bisect_left(closes, a):bisect_left(closes, b)]],
            "peak_gds_us": max(g[i:j]) * 1e6, "peak_abs_ids_ua": max(ids[i:j]) * 1e6,
        })
    return spans, pulses


def knots(t, y, error):
    """Thin a PWL in one pass. Slopes from the retained start must satisfy
    every intervening sample's voltage bound. End at the previous sample
    as soon as the next endpoint would violate one of those bounds.
    """
    start = 0
    yield t[0], y[0]
    lo, hi = -math.inf, math.inf
    for i in range(1, len(t)):
        dt, dy = t[i] - t[start], y[i] - y[start]
        if not lo <= dy / dt <= hi:
            start = i - 1
            yield t[start], y[start]
            dt, dy = t[i] - t[start], y[i] - y[start]
            lo, hi = -math.inf, math.inf
        lo = max(lo, (dy - error) / dt)
        hi = min(hi, (dy + error) / dt)
    yield t[-1], y[-1]


def read_wave(directory, tag, corner, env, signals):
    """Read the raw solver points belonging to this exact corner and shard."""
    remote = env["environment"].get("remote") or {}
    path = lock_history.waveform_path(directory, tag, corner, remote)
    with (path.open("rb") if path.exists() else gzip.open(path.with_suffix(".raw.gz"), "rb")) as stream:
        wave = waveform.read_waveform(stream, ["time", *signals])
    waveform.check_grid(wave, RUN, 10e-12)
    return wave


def loop_wave(root, variant, corner, env):
    # ngspice wraps the current vector in i(...) in its raw file.
    signals = [f"i({s})" if s.endswith("[ids]") else s for s in vectors(variant)]
    wave = read_wave(root / variant / "loop", probe.LOOP_TAG, corner, env, signals)
    waveform.check_supply(wave, corner["supply_v"]["Vdd"])
    t = wave["time"]
    vals = probe.evidence.mvals(corner)
    for k in range(probe.LAG_STEP, round(RUN / probe.PERIOD), probe.LAG_STEP):
        for node in probe.SENSOR_NODES:
            tap = waveform.sample(t, wave[f"v({MOV}.{node})"], probe.edge(k))
            if abs(tap - vals[f"{node}_{k:04d}"]) > 1e-6:
                raise ValueError(f"{variant}: waveform disagrees with {node} at edge {k}")
    check_edges(wave, corner, FLAGS)
    return wave


def check_edges(wave, corner, signals):
    cross = probe.crossing_series(corner, RUN)
    for name, signal in signals.items():
        for rising in (True, False):
            got = waveform.crossings(wave["time"], wave[signal], corner["supply_v"]["Vdd"] / 2, rising)
            want = [at for at, kind in zip(cross[name]["times"], cross[name]["edges"]) if (kind == "rise") == rising]
            if len(got) != len(want) or any(abs(a - b) > 1e-15 for a, b in zip(got, want)):
                raise ValueError(f"{corner['corner_id']}: waveform disagrees with {signal} crossings")
    return cross


def tap_reading(wave, prefix, at, before, after):
    def mv(node, when=at):
        return 1e3 * waveform.sample(wave["time"], wave[f"v({prefix}.{node})"], when)

    a = mv("vsa")
    return {"lag_mv": a - mv("vsb"), "upper_mv": mv("vsah") - a, "lower_mv": a - mv("vsal"),
            "vsb_step_mv": mv("vsb", after) - mv("vsb", before)}


def observations(waves, vdd):
    """Use common sample times for both detectors and the isolated sensors."""
    sw = waves["bypass"]
    t = sw["time"]
    g = [a + b for a, b in zip(*(sw[channel(d, "gds")] for d in "np"))]
    ids = [abs(a) + abs(b) for a, b in zip(*(sw[f"i({channel(d, 'ids')})"] for d in "np"))]
    spans, pulses = conduction(t, sw[f"v({DET}.s2_n)"], g, ids, vdd)
    s1 = sw[f"v({DET}.s1)"]
    for pulse in pulses:
        start = pulse["low_ns"] * 1e-9
        stop = min(t[-1], pulse["until_ns"] * 1e-9)
        pulse["s1_also_low"] = min(waveform.segment(t, s1, start, stop)[1]) < vdd / 2

    samples = []

    def observe(event, at, lo, hi):
        # Symmetric where possible, cut at neighbouring conduction edges
        # so a brief interruption cannot include a second opening.
        left = max(at - 50e-12, lo, *(w["time"][0] for w in waves.values()))
        right = min(at + 50e-12, hi, *(w["time"][-1] for w in waves.values()))
        row = {"event": event, "ns": at * 1e9, "before_ns": left * 1e9, "after_ns": right * 1e9,
               "track_v": waveform.sample(t, sw[TRACK], at)}
        for variant, wave in waves.items():
            row[variant] = tap_reading(wave, MOV, at, left, right)
            row[variant]["vc_v"] = waveform.sample(wave["time"], wave["v(vc)"], at)
        samples.append(row)

    for i, (on, off) in enumerate(spans):
        if off is not None:
            observe("open", off, on, spans[i + 1][0] if i + 1 < len(spans) else t[-1])
    for variant, wave in waves.items():
        for phase, start, stop in (("power_up", 0, 800e-9), ("reenable", 900e-9, RUN)):
            at = quiet(wave["time"], wave["v(vc)"], start, stop)
            observe(f"{variant}_{phase}_quiet", at, start, stop)
    return {"samples": sorted(samples, key=lambda r: r["ns"]), "s2_n_low": pulses,
            "conducting_ns": [[a * 1e9, None if b is None else b * 1e9] for a, b in spans]}


def pwl(node, wave, signal, error):
    points = knots(wave["time"], wave[signal], error)
    return f"V{node} {node} 0 PWL(\n" + "".join(f"+ {x:.16g} {y:.12g}\n" for x, y in points) + "+ )\n"


# Two own-loop replays and an extra control driven by the candidate's
# trajectory. Distinguishes a different VCTRL history from a sensor change.
SENSORS = ("control", "bypass", "matched")
INPUTS = (("vc_control", "control", "v(vc)", 10e-6),
          ("vc_bypass", "bypass", "v(vc)", 10e-6),
          ("track", "bypass", TRACK, 1e-3))


def sensor_deck(pair, waves):
    control, candidate = (data.decode() for data in pair)
    # The rest of the two exports is shared. Give the unchanged four-port
    # sensor a distinct name so both copies can use the same library.
    start = control.index(".subckt vmov_cmp ")
    end = control.index("\n.ends", start) + len("\n.ends")
    body = [candidate, "\n* #557 isolated sensor replay, actual mixed-loop trajectories\n",
            control[start:end].replace(".subckt vmov_cmp ", ".subckt vmov_control "), "\nVdd vdd 0 1.2\n"]
    for node, variant, signal, error in INPUTS:
        body.append(pwl(node, waves[variant], signal, error))
    for name in SENSORS:
        source = "control" if name == "control" else "bypass"
        pins = "track vdd 0 vmov_cmp" if name == "bypass" else "vdd 0 vmov_control"
        body += [f"X{name} vc_{source} still_{name} {pins}\n",
                 f"Xg_{name} vdd vdd still_{name} bad_{name} vdd 0 nand3_lv\n",
                 f"Xi_{name} bad_{name} good_{name} vdd 0 inv_lv\n"]
    return "".join(body).encode()


def sensor_request(unit, osdi):
    tag = unit["process"]["name"]
    cards = [probe.end_card()]
    for name in SENSORS:
        cards += [probe._crossing(f"t_still_{name}", f"v(still_{name})", "either", 20000),
                  probe._card(f"start_{name}", f"find v(still_{name}) at=100p")]
    req = probe.dllbench.base_request(f"../decks/{tag}.spice", cards,
                                      ["#557 sensor replay, simulated mixed-model inputs, diagnostic only."],
                                      RUN, osdi, timeout_s=3300)
    signals = [f"v(x{s}.{n})" for s in SENSORS for n in probe.SENSOR_NODES]
    signals.extend(f"v({node})" for node, *_ in INPUTS)
    req["options"].update(waveforms=True, save_vectors=signals)
    req.update(backend="batch", corners={"units": [unit]})
    return req


def require_batch(env):
    if env["environment"]["backend"]["resolved"] != "batch":
        raise ValueError("expected batch simulation evidence")


def loop_runs(root, pair):
    """Use the exact same envelope and timing checks as assert_probe evaluate."""
    runs = {}
    for variant, detector in zip(VARIANTS, pair):
        directory = root / variant
        manifest, req, env, nominal = probe._load_run(directory)
        require_batch(env)
        require_batch(nominal)
        if (manifest["dut_netlists"][0]["sha256"] != probe._sha(detector)
                or manifest["run_s"] != RUN or req["period_s"] != probe.PERIOD
                or [s["name"] for s in req["states"]] != ["s5c_reenable"]):
            raise ValueError(f"{variant}: wrong detector, interval or start state")
        loop = directory / "loop"
        request = probe.evidence.load(loop / "requests/f100.request.json")
        request["options"].pop("save_vectors")
        inputs = (manifest["dut_netlists"][1:], (loop / "decks/tb_f100.spice").read_bytes(), request)
        if variant == "control":
            reference = inputs
        elif inputs != reference:
            raise ValueError("loop wrappers, stimuli or measurements differ")
        runs[variant] = (env, {c["process"]: (c, probe.loop_corner(c, req, manifest)) for c in env["corners"]})
    return runs


def assertion_summary(graded, corner):
    out = {}
    cross = probe.crossing_series(corner, RUN)
    vals = probe.evidence.mvals(corner)
    for phase, start, stop in (("acquisition", 0, 800e-9), ("reenable", 900e-9, RUN)):
        record = graded[phase]
        result = dict(record.get("assertion") or graded.get("row12") or {"verdict": "no qualifying window"})
        if record.get("row12_faults"):
            result["row12_faults"] = record["row12_faults"]
        if result.get("lock_rise_ns") is not None and "deadline_ns" in result:
            result["signed_margin_ns"] = result["deadline_ns"] - result["lock_rise_ns"]
        # Retain the actual last edge and final state. An ff flag that
        # pulses every cycle might happen to end high.
        for name in FLAGS:
            high = vals[probe.LEVEL_OF[name]] > corner["supply_v"]["Vdd"] / 2
            times = cross[name]["times"]
            initial = probe.level_at(high, times, probe.START_AT)
            events = [t for t in times if start <= t <= stop]
            result[name[2:]] = {"end_high": probe.level_at(initial, times, stop), "edges": len(events),
                                "last_edge_ns": events[-1] * 1e9 if events else None}
        out[phase] = result
    return out


def check_replay_inputs(wave, loops):
    """Compare at every sensor solver time, including the re-enable peak."""
    errors = {}
    for node, variant, signal, limit in INPUTS:
        source = loops[variant]
        t = source["time"]
        peak = max(abs(v - waveform.sample(t, source[signal], min(at, t[-1])))
                   for at, v in zip(wave["time"], wave[f"v({node})"]))
        if peak > limit + 1e-9:  # PWL text precision and interpolation roundoff
            raise ValueError(f"{node}: replay departs from loop by {peak:g} V")
        errors[node] = peak
    return errors


def replay_results(directory, unit, deck, samples, waves):
    tag = unit["process"]["name"]
    if (directory / "decks" / f"{tag}.spice").read_bytes() != deck:
        raise ValueError(f"{tag}: replay deck differs from the mixed-loop trajectories")
    request = probe.evidence.load(directory / "requests" / f"{tag}.request.json")
    # Undo only the slash base_request adds, preserving any trailing slash in --osdi-dir.
    osdi = request["options"]["osdi_preload"][0].rpartition("/")[0]
    expected = sensor_request(unit, osdi)
    if request != expected:
        raise ValueError(f"{tag}: replay request disagrees with the corner, capture or measurements")
    env = probe.evidence.load(directory / f"{tag}.envelope.json")
    require_batch(env)
    probe.check_results(tag, env, request, expected_units=1)
    probe.check_simulated(tag, env, deck)
    probe.check_duration(tag, env, request, RUN, probe.fnum(RUN), [probe.end_card()])
    corner, = env["corners"]
    signals = {f"t_still_{name}": f"v(still_{name})" for name in SENSORS}
    wave = read_wave(directory, tag, corner, env, request["options"]["save_vectors"] + list(signals.values()))
    vals = probe.evidence.mvals(corner)
    cross = check_edges(wave, corner, signals)
    still = {}
    for name in SENSORS:
        high = vals[f"start_{name}"] > corner["supply_v"]["Vdd"] / 2
        initial, edges = probe.history(name, cross[f"t_still_{name}"], [(probe.START_AT, high)])
        still[name] = {"initial_high": initial, "edges_ns": [[t * 1e9, kind] for t, kind in edges]}
    for row in samples:
        times = [min(wave["time"][-1], row[key] * 1e-9) for key in ("ns", "before_ns", "after_ns")]
        row["isolated"] = {name: tap_reading(wave, f"x{name}", *times) for name in SENSORS}
    return still, check_replay_inputs(wave, waves)


def compare(root, *, stage=False, output="comparison.json", osdi=""):
    """Stage isolated replays, or regenerate their inputs and verify the results."""
    pair = detectors(root)
    runs = loop_runs(root, pair)
    directory = root / "replay"
    if (root / output).exists() or (stage and directory.exists()):
        raise ValueError("results are append-only, choose a fresh output")
    nominal = probe.evidence.load(root / "control/sensor/requests/slew.request.json")
    units = nominal["corners"]["units"]
    if {u["process"]["name"] for u in units} != {"mos_tt", "mos_ss", "mos_ff"}:
        raise ValueError("expected tt, ss and ff")
    if stage:
        osdi = osdi or os.path.dirname(nominal["options"]["osdi_preload"][0])
    decks = {}
    report = {"issue": 557, "note": "Simulated mixed model, reduced corners, diagnostic only.",
              "detectors": {v: probe._sha(d) for v, d in zip(VARIANTS, pair)}, "gds_on_s": G_ON, "corners": {}}
    for unit in units:
        tag = unit["process"]["name"]
        waves, grades = {}, {}
        for variant, (env, results) in runs.items():
            corner, grade = results[tag]
            if (corner["temperature_c"] != unit["temperature_c"] or corner["supply_v"]["Vdd"] != unit["supply_v"]["Vdd"]
                    or corner["supply_v"]["vtdis"] != 800 or corner["supply_v"]["vtre"] != 900):
                raise ValueError(f"{variant}: {tag} has the wrong supply, temperature or enable timing")
            waves[variant] = loop_wave(root, variant, corner, env)
            grades[variant] = assertion_summary(grade, corner)
        trace = observations(waves, unit["supply_v"]["Vdd"])
        trace.update(assertions=grades, allowance_0031_mv={"mos_tt": 41, "mos_ss": 26}.get(tag))
        if trace["allowance_0031_mv"] is not None:
            for row in trace["samples"]:
                if row["event"].endswith("_quiet"):
                    for variant in VARIANTS:
                        row[variant]["headroom_0031_mv"] = trace["allowance_0031_mv"] - abs(row[variant]["lag_mv"])
        deck = sensor_deck(pair, waves)
        if stage:
            decks[tag] = (deck, sensor_request(unit, osdi))
        else:
            still, errors = replay_results(directory, unit, deck, trace["samples"], waves)
            trace.update(isolated_still=still, replay_max_error_v=errors)
        report["corners"][tag] = trace
    if stage:
        (directory / "decks").mkdir(parents=True)
        for tag, (deck, request) in decks.items():
            (directory / "decks" / f"{tag}.spice").write_bytes(deck)
            probe.gridspec.write_request(request, directory / "requests" / f"{tag}.request.json")
    with (root / output).open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["make", "replay", "report"])
    parser.add_argument("root", type=Path)
    parser.add_argument("--osdi-dir", default=os.environ.get("SG13G2_OSDI_DIR", ""))
    parser.add_argument("--output", default="comparison.json", help="new report filename for regrading")
    args = parser.parse_args(argv)
    try:
        if args.step == "make":
            make(args.root, args.osdi_dir)
        elif args.step == "replay":
            compare(args.root, stage=True, output="loop-trace.json", osdi=args.osdi_dir)
        else:
            compare(args.root, output=args.output)
    except (ValueError, OSError, KeyError, IndexError, StopIteration) as exc:
        print(f"bypass_probe.py: FAIL -- {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
