#!/usr/bin/env python3
"""Refine the option-d open-loop fleet sweep inside the control margins."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

T = 1e-9
TOL = 0.02 * T          # the Locked predicate's target-column tolerance
MARGIN_MV = 100         # VCTRL stays this far from VSS and from the rail


def in_margin(points, rail):
    """Sorted VCTRL mV of `points` inside the control margin, both exact endpoints included.

    Staging, both refinement stages and the grader share this one check. It keeps
    a bias whose delay is absent: each caller decides what a lost pulse means.
    """
    return sorted(v for v in points if MARGIN_MV <= v <= rail - MARGIN_MV)


def refinement_points(points):
    """VCTRL in mV. Refine adjacent brackets or the boundary of pulse loss."""
    chosen = set()
    for (lo, a), (hi, b) in zip(points, points[1:]):
        if a is None or b is None:
            # An absent edge adjacent to a short delay can hide a crossing.
            present = b if a is None else a
            if present is None or present > T:
                continue
        elif min(a, b) <= T <= max(a, b):
            if a != b:
                chosen.add(round(lo + (T - a) * (hi - lo) / (b - a)))
        else:
            continue
        chosen.update(range(lo, hi, 5))
        chosen.add(hi)
    return chosen


def unit_key(process, unit):
    """(process, temperature, supplies in mV) of a requested unit or a returned corner."""
    supply = tuple(sorted((k, round(1000 * v)) for k, v in unit["supply_v"].items()))
    return process, unit["temperature_c"], supply


def checked_report(out, envelope, request, deck="open.spice"):
    """(request, report), once both name the stage's candidate `deck` and the report holds exactly the requested units.

    A returned unit may still carry absent measurements; that is for the caller to read.
    """
    req = json.loads((out / f"{request}.request.json").read_text())
    report = json.loads((out / f"{envelope}.envelope.json").read_text())
    if req["netlist"] != deck:
        raise ValueError(f"{request}.request.json names {req['netlist']}, not the candidate deck {deck}")
    digest = hashlib.sha256((out / deck).read_bytes()).hexdigest()
    if report.get("environment", {}).get("netlist_sha256") != digest:
        raise ValueError(f"{envelope} report does not identify this candidate deck")
    asked = Counter(unit_key(u["process"]["name"], u) for u in req["corners"]["units"])
    got = Counter(unit_key(c["process"], c) for c in report.get("corners", []))
    if got != asked:
        raise ValueError(f"{envelope} report does not match the requested units: "
                         f"{sum((asked - got).values())} missing, {sum((got - asked).values())} unexpected")
    return req, report


def fine_units(req, reports):
    """The units the fine request must ask for, given the coarse request and [coarse report].

    Empty when no corner has an in-margin bracket or pulse-loss boundary.
    """
    report, = reports
    groups = {}
    for c in report["corners"]:
        if c["status"] != "pass":
            raise ValueError(f"unusable simulation: {c['corner_id']} ({c['status']})")
        key = (c["process"], c["temperature_c"], c["supply_v"]["Vdd"])
        vc = round(1000 * c["supply_v"]["Vc"])
        m = {item["name"]: item["value"] for item in c["measurements"]}
        d8, d0 = m["rise_t8"], m["rise_t0"]
        if d0 is None or d0 <= 0 or (d8 is not None and d8 <= d0):
            raise ValueError(f"check edge pairing at {c['corner_id']}")
        # Column 2 is the PFD feedback branch timed from input REF. The PFD
        # itself compares this branch with refm.
        groups.setdefault(key, {})[vc] = (d8, None if d8 is None else d8 - d0, m.get("rise_t8_pfd"))

    expected = {}
    for u in req["corners"]["units"]:
        key = (u["process"]["name"], u["temperature_c"], u["supply_v"]["Vdd"])
        expected.setdefault(key, {})[round(1000 * u["supply_v"]["Vc"])] = u
    fine = []
    for key, units in expected.items():
        inside = in_margin(units, round(key[2] * 1000))
        # Column 0 is the public REF-to-T8 crossing. For ff, also refine
        # column 1, the T0-to-T8 crossing for the 0020 K4 secant. Column 2
        # brackets one period from input REF to the PFD feedback branch.
        biases = set()
        for column in ([0, 1, 2] if key[0] == "mos_ff" else [0, 2]):
            biases.update(refinement_points([(v, groups[key][v][column]) for v in inside]))
        template = units[inside[0]]
        for v in sorted(biases):
            fine.append({**template, "supply_v": {**template["supply_v"], "Vc": v / 1000}})
    return fine


def refine(out):
    req, report = checked_report(out, "open", "open")
    fine = fine_units(req, [report])
    if not fine:
        print("no in-margin bracket or adjacent pulse-loss boundary to refine: "
              "no fine.request.json written; grade the coarse grid")
        return
    req["corners"]["units"] = fine
    with (out / "fine.request.json").open("x") as stream:
        json.dump(req, stream, indent=2)
        stream.write("\n")


def missing_units(req, units):
    """How many of `units` the request does not ask for."""
    asked = Counter(unit_key(u["process"]["name"], u) for u in req["corners"]["units"])
    return sum((Counter(unit_key(u["process"]["name"], u) for u in units) - asked).values())


def verify_units(coarse, reports):
    """1 mV units across any public-T8 1 ns bracket that no sample in `reports` resolved."""
    groups = {}
    for report in reports:
        for c in report["corners"]:
            m = {item["name"]: item["value"] for item in c["measurements"]}
            groups.setdefault(c["process"], {})[round(1000 * c["supply_v"]["Vc"])] = m["rise_t8"]
    units = []
    for process, points in groups.items():
        # The coarse grid holds every corner; the fine one omits a corner with nothing to refine.
        template = next(u for u in coarse["corners"]["units"] if u["process"]["name"] == process)
        rail = round(1000 * template["supply_v"]["Vdd"])
        # A lost pulse is no side of a bracket here; the samples either side of it are paired.
        inside = [(v, points[v]) for v in in_margin(points, rail) if points[v] is not None]
        if any(abs(d - T) <= TOL for _, d in inside):
            continue
        for (lo, a), (hi, b) in zip(inside, inside[1:]):
            if min(a, b) < T < max(a, b):
                units += [{**template, "supply_v": {**template["supply_v"], "Vc": v / 1000}}
                          for v in range(lo + 1, hi)]
    return units


def verify(out):
    """Write verify.request.json for the brackets the coarse and fine runs left unresolved."""
    coarse, open_report = checked_report(out, "open", "open")
    req, fine_report = checked_report(out, "fine", "fine")
    units = verify_units(coarse, [open_report, fine_report])
    if not units:
        raise ValueError("no unresolved bracket to verify")
    req["corners"]["units"] = units
    with (out / "verify.request.json").open("x") as stream:
        json.dump(req, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    (verify if sys.argv[2:] == ["--verify"] else refine)(Path(sys.argv[1]))
