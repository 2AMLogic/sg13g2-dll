#!/usr/bin/env python3
"""Account for each requested receiver ladder, including lost and invalid draws."""

import argparse
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "harness")]
import evidence
import probe

LAG_TOL_V = 50e-6
NODES = ("still", "bad", "good")
OUTCOMES = ("quiet_failure", "unsettled", "failed_recovery", "partial", "missed_ge5", "spurious_lt5",
            "stuck_high_over_ladder", "stuck_low_over_ladder")


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def bracket(steps):
    held = [s["mV"] for s in steps if s["decision"] == "held"]
    dropped = [s["mV"] for s in steps if s["decision"] == "dropped"]
    unknown = [s["mV"] for s in steps if s["decision"] not in ("held", "dropped")]
    lo, hi = max(held, default=None), min(dropped, default=None)
    if lo is not None and hi is not None and lo >= hi:
        status = "non-monotonic"
    elif unknown:
        status = "incomplete"
    elif lo is None:
        status = "upper bound only"
    elif hi is None:
        status = "lower bound only"
    else:
        status = "bracketed"
    return {"largest_held_mV": lo, "smallest_dropped_mV": hi, "unclassified_mV": unknown, "status": status}


def partial(value, vdd):
    return 0.1 * vdd < value < 0.9 * vdd


def quiet(readings, index, vdd):
    bounds = {node: [readings[f"q{index}_{node}_{op}"]["value"] for op in ("min", "max")]
              for node in (*NODES, "lag")}
    if any(low > high for low, high in bounds.values()):
        raise ValueError("inverted quiet-window extrema")
    residual = max(abs(v - readings["dc_lag"]["value"]) for v in bounds["lag"])
    stable = residual <= LAG_TOL_V and all(bounds[n][1] - bounds[n][0] <= 0.01 * vdd for n in NODES)
    half = vdd / 2
    if bounds["good"][0] > half and bounds["bad"][1] < half:
        state = "held"
    elif bounds["good"][1] < half and bounds["bad"][0] > half:
        state = "tripped"
    else:
        state = "indeterminate"
    return {"state": state, "settled": stable, "bounds_V": bounds, "filter_residual_V": residual,
            "partial": [n for n in NODES if any(partial(v, vdd) for v in bounds[n])]}


def edges(measurement, vdd):
    x = measurement["crossings"]
    times, directions = x["times"], x["edges"]
    if (x["truncated"] is not False or measurement["value"] != len(times)
            or len(directions) != len(times) or x["level"] != vdd / 2):
        raise ValueError("incomplete or wrong-level crossing list")
    out = []
    for t, edge in zip(times, directions):
        if not finite(t) or not 0 <= t <= probe.END * 1e-9 or edge not in ("fall", "rise"):
            raise ValueError("invalid crossing")
        if out and (t <= out[-1][0] or edge == out[-1][1]):
            raise ValueError("unordered crossings")
        out.append((t, edge))
    return out


def pulse_widths(crossings, hold_ns):
    """Pair GOOD falls with recoveries inside the outward hold, retaining open pulses."""
    pulses = []
    for t, edge in crossings:
        if edge == "fall":
            pulses.append({"fall_ns": t, "width_ns": None, "observed_low_ns": hold_ns - t})
        elif pulses and pulses[-1]["width_ns"] is None:
            pulses[-1].update(width_ns=t - pulses[-1]["fall_ns"], observed_low_ns=t - pulses[-1]["fall_ns"])
    return pulses


def assess(unit, names):
    if unit.get("status") != "pass" or unit.get("engine_exit_code") != 0 or unit.get("engine_killed_by_signal"):
        raise ValueError(f"solver status={unit.get('status')} exit={unit.get('engine_exit_code')}")
    faults, _ = evidence.corner_diagnostics({"corners": [unit]})
    if faults:
        raise ValueError("; ".join(faults))
    results = unit["measurements"]
    readings = {m["name"]: m for m in results}
    if (len(results) != len(readings) or readings.keys() != names or
            any(m.get("status") != "pass" or not finite(m.get("value")) for m in results)):
        raise ValueError("missing, duplicate or invalid measurement")
    vdd = unit["supply_v"]["Vdd"]
    crossings = {n: edges(readings[f"{n}_x"], vdd) for n in NODES}
    windows = [quiet(readings, i, vdd) for i in range(len(probe.LADDER) * 2 + 1)]
    steps = []
    for i, (direction, amplitude, start) in enumerate(probe.events()):
        prefix = f"{direction}{amplitude}"
        swing = {n: readings[f"{prefix}_{n}"]["value"] for n in NODES}
        outward = {n: [(1e9 * t - start, edge) for t, edge in xs
                       if start * 1e-9 <= t < (start + probe.HOLD) * 1e-9]
                   for n, xs in crossings.items()}
        pulses = pulse_widths(outward["good"], probe.HOLD)
        if not windows[i]["settled"]:
            decision = "unsettled"
        elif windows[i]["state"] != "held":
            decision = "quiet failure"
        elif pulses:
            decision = "dropped"
        elif swing["good"] > 0.5 * vdd:
            decision = "held"
        else:
            decision = "ambiguous crossing"
        steps.append({"direction": direction, "mV": amplitude, "decision": decision,
                      "extrema_V": swing, "partial": [n for n in NODES if partial(swing[n], vdd)],
                      "outward_edges_ns": outward, "good_pulses": pulses,
                      "recovered_at_centre": windows[i+1]["settled"] and windows[i+1]["state"] == "held"})

    def excursions(above):
        relevant = [s for s in steps if (s["mV"] >= 5) == above]
        if any(s["decision"] == ("held" if above else "dropped") for s in relevant):
            return True
        if all(s["decision"] in ("held", "dropped") for s in relevant):
            return False
        return None

    # Compare reported numeric readings and crossing series, excluding paths and wall time.
    observations = {n: [m["value"], m.get("crossings")] for n, m in readings.items()}
    fingerprint = hashlib.sha256(json.dumps(observations, sort_keys=True).encode()).hexdigest()
    current = readings["quiet_i"]["value"]
    return {"quiet_I_A": current, "sensor_P_W": current * vdd, "quiet_windows": windows,
            "steps": steps, "brackets": {d: bracket([s for s in steps if s["direction"] == d])
                                         for d in probe.DIRECTIONS},
            "flags": {"quiet_failure": any(q["state"] != "held" for q in windows[:-1]),
                      "unsettled": any(not q["settled"] for q in windows),
                      "failed_recovery": any(not s["recovered_at_centre"] for s in steps),
                      "partial": any(q["partial"] for q in windows) or any(s["partial"] for s in steps),
                      "missed_ge5": excursions(True), "spurious_lt5": excursions(False),
                      "stuck_high_over_ladder": not crossings["good"] and windows[0]["bounds_V"]["good"][0] > vdd/2,
                      "stuck_low_over_ladder": not crossings["good"] and windows[0]["bounds_V"]["good"][1] < vdd/2},
            "readings_sha256": fingerprint}


def key(unit, index):
    process = unit["process"]
    return (process["name"] if isinstance(process, dict) else process, unit["supply_v"]["Vdd"],
            unit["temperature_c"], unit["supply_v"]["Vbias"], index)


def collect(directory, tag, request, conditions):
    mc = request.get("monte_carlo")
    indices = range(mc["n"]) if mc else (None,)
    expected = {key(u, i) for u in probe.gridspec.iter_request_corners(request) for i in indices}
    names = {card["name"] for card in request["measurements"]}
    seen = defaultdict(list)
    problems = []
    path = directory / f"{tag}.envelope.json"
    try:
        report = json.loads(path.read_bytes())
        if "error" in report:
            raise ValueError(f"klt error: {report['error']}")
        if report.get("status") != "pass":
            problems.append(f"{tag}: envelope status={report.get('status')}")
        env = report["environment"]
        if env["netlist_sha256"] != conditions["deck_sha256"]:
            raise ValueError("envelope deck hash differs")
        if conditions["mode"] != "smoke" and env["backend"]["resolved"] != "batch":
            raise ValueError("expected batch backend")
        if report.get("provenance", {}).get("pdk", {}).get("version") != "fetched:0.3.0":
            raise ValueError("envelope does not identify the pinned PDK")
        if mc and evidence.mc_facts(report) != mc:
            raise ValueError("Monte Carlo metadata differs from request")
        if mc:
            problems.extend(evidence.check_mc_samples(tag, report)[0])
        if report.get("corner_count") != len(expected):
            problems.append(f"{tag}: expected {len(expected)} units, report states {report.get('corner_count')}")
        for u in report["corners"]:
            sample = u.get("monte_carlo")
            identity = key(u, sample["sample_index"] if sample else None)
            if identity not in expected:
                problems.append(f"{tag}: unexpected unit {identity}")
                continue
            seen[identity].append(u)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        problems.append(f"{tag}: {exc}")
    rows = []
    for identity in sorted(expected):
        process, vdd, temp, bias, sample = identity
        row = {"request": tag, "process": process, "Vdd": vdd, "temp_C": temp, "bias_V": bias, "sample_index": sample}
        try:
            matches = seen[identity]
            if len(matches) != 1:
                raise ValueError(f"expected one matching unit, found {len(matches)}")
            u = matches[0]
            row.update(corner_id=u["corner_id"], sample=u.get("monte_carlo"))
            if mc:
                seed = u["monte_carlo"]
                if seed.get("seed_scope") != mc["seed_scope"] or any(
                        type(seed.get(k)) is not int for k in ("seed", "process_seed", "mismatch_seed")):
                    raise ValueError("missing draw seeds or incorrect seed scope")
            row.update(assess(u, names))
        except (ValueError, KeyError, TypeError) as exc:
            row["error"] = str(exc)
        rows.append(row)
    return rows, problems


def fraction(rows, name):
    flags = [r["flags"][name] for r in rows if "flags" in r]
    return {"affected": flags.count(True), "classified": len(flags) - flags.count(None), "requested": len(rows)}


def span(values):
    values = [v for v in values if v is not None]
    return [min(values), max(values)] if values else None


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[(r["process"], r["Vdd"], r["temp_C"], r["bias_V"])].append(r)
    summary = []
    for (process, vdd, temp, bias), group in groups.items():
        valid = [r for r in group if "error" not in r]
        summary.append({"process": process, "Vdd": vdd, "temp_C": temp, "bias_V": bias,
                        "requested": len(group), "invalid_or_missing": len(group) - len(valid),
                        "incomplete_ladders": sum(any(b["unclassified_mV"] for b in r["brackets"].values())
                                                  for r in valid),
                        "fraction": {name: fraction(group, name) for name in OUTCOMES},
                        "current_range_A": span(r["quiet_I_A"] for r in valid),
                        "sensor_power_range_W": span(r["sensor_P_W"] for r in valid),
                        "bracket_range_mV": {d: {k: span(r["brackets"][d][k] for r in valid)
                                                   for k in ("largest_held_mV", "smallest_dropped_mV")}
                                             for d in probe.DIRECTIONS}})
    return summary


def control_verified(rows):
    return len(rows) >= 2 and all("error" not in r for r in rows) and len({r["readings_sha256"] for r in rows}) == 1


def simulation_identity(env):
    build = env["engine_build"]
    engine = build.get("launcher_target_sha256") or build["binary_sha256"]
    models = sorted((p["name"], p["sha256"]) for p in env["staged_model_inputs"])
    if not engine or not models:
        raise ValueError("missing engine or model identity")
    return (engine, models, env["netlist_sha256"])


def check_repeat(directory, original, tag, rows):
    first_tag = tag.replace("repeat", "mismatch", 1)
    metadata = json.loads((original / "conditions.json").read_bytes())
    path = original / f"requests/{first_tag}.json"
    if metadata["mode"] != "mismatch" or probe.sha256(path) != metadata["requests"][first_tag]["sha256"]:
        raise ValueError("expected the original mismatch request")
    first, problems = collect(original, first_tag, json.loads(path.read_bytes()), metadata)
    reports = [json.loads((d / f"{t}.envelope.json").read_bytes()) for d, t in
               ((directory, tag), (original, first_tag))]
    if simulation_identity(reports[0]["environment"]) != simulation_identity(reports[1]["environment"]):
        problems.append(f"{tag}: worker engine, models or deck changed")
    original_by_index = {r["sample_index"]: r for r in first}
    for row in rows:
        prior = original_by_index[row["sample_index"]]
        if ("error" in prior or "error" in row or
                any(row[k] != prior[k] for k in ("corner_id", "sample", "readings_sha256"))):
            problems.append(f"{tag}: draw {row['sample_index']} incomplete or different on replay")
    return problems


def evaluate(directory, original=None):
    conditions = json.loads((directory / "conditions.json").read_bytes())
    deck = directory / "decks/step.spice"
    if probe.sha256(deck) != conditions["deck_sha256"]:
        raise ValueError("deck SHA-256 differs from conditions")
    dut, separator, _ = deck.read_bytes().partition(b"\n* #323 qualified receiver,")
    if not separator or hashlib.sha256(dut).hexdigest() != conditions["dut_sha256"]:
        raise ValueError("embedded detector differs from the recorded DUT")
    grid = directory / "corners.json"
    if probe.sha256(grid) != conditions["corner_grid_sha256"]:
        raise ValueError("corner grid SHA-256 differs from conditions")
    rows, problems = [], []
    extra = {tuple(row) for row in conditions.get("limiting", [])}
    plan = {tag: (units, mc) for tag, units, mc in probe.stages(conditions["mode"], extra, grid)}
    if conditions["requests"].keys() != plan.keys():
        raise ValueError("inventory differs from the expected set of requests")
    for tag, entry in conditions["requests"].items():
        path = directory / f"requests/{tag}.json"
        if probe.sha256(path) != entry["sha256"]:
            raise ValueError(f"{tag}: request SHA-256 differs from conditions")
        req = json.loads(path.read_bytes())
        if (req["corners"]["units"], req.get("monte_carlo")) != plan[tag]:
            raise ValueError(f"{tag}: incorrect PVT, passives or draw plan")
        group, errors = collect(directory, tag, req, conditions)
        problems.extend(errors)
        if len(group) != entry["units"]:
            problems.append(f"{tag}: request disagrees with inventory of {entry['units']} units")
        if conditions["mode"] == "control" and not control_verified(group):
            problems.append(f"{tag}: deterministic draws incomplete or readings differ")
        if conditions["mode"] == "repeat":
            if original is None:
                problems.append(f"{tag}: need --repeat-of to verify seeded repeatability")
            else:
                try:
                    problems.extend(check_repeat(directory, original, tag, group))
                except (OSError, KeyError, TypeError, ValueError) as exc:
                    problems.append(f"{tag}: repeat comparison failed: {exc}")
        rows.extend(group)
    return {"mode": conditions["mode"], "requested": len(rows), "invalid_or_missing": sum("error" in r for r in rows),
            "problems": problems, "conditions": summarize(rows), "draws": rows}


def limiting_points(rows):
    """Include ties at both ends of each polarity bracket, power and recovery time."""
    limiting = set()
    for bias in probe.BIASES:
        points = [r for r in rows if round(r["bias_V"] * 1000) == bias]

        extrema = defaultdict(list)
        for r in points:
            if "error" in r:
                continue
            k = (r["process"].split(".")[0], r["Vdd"], r["temp_C"], bias)
            if (r["flags"]["quiet_failure"] or r["flags"]["failed_recovery"] or
                    any(b["status"] != "bracketed" for b in r["brackets"].values())):
                limiting.add(k)
            for direction, b in r["brackets"].items():
                for bound in ("smallest_dropped_mV", "largest_held_mV"):
                    if b[bound] is not None:
                        extrema[direction, bound].append((b[bound], k))
            extrema["power"].append((r["sensor_P_W"], k))
            widths = [p["observed_low_ns"] for s in r["steps"] for p in s["good_pulses"]]
            if widths:
                extrema["longest pulse"].append((max(widths), k))
        for values in extrema.values():
            limits = span(v for v, _ in values)
            limiting.update(k for v, k in values if v in limits)
    return sorted(limiting)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("directory", type=Path)
    ap.add_argument("--repeat-of", type=Path, help="original mismatch result directory")
    ap.add_argument("--limiting-output", type=Path, help="write passive sensitivity points from nominal results")
    args = ap.parse_args()
    result = evaluate(args.directory, args.repeat_of)
    if args.limiting_output:
        if result["mode"] != "nominal":
            ap.error("--limiting-output requires nominal results")
        with args.limiting_output.open("x") as out:
            print(json.dumps(limiting_points(result["draws"]), indent=2), file=out)
    print(json.dumps(result, indent=2, allow_nan=False))
    return 1 if result["problems"] or result["invalid_or_missing"] else 0


if __name__ == "__main__":
    sys.exit(main())
