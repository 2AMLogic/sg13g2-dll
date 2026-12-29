#!/usr/bin/env python3
"""Refine the option-d open-loop fleet sweep inside the control margins."""
import hashlib
import json
import sys
from pathlib import Path

T = 1e-9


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


def refine(out):
    req = json.loads((out / "open.request.json").read_text())
    report = json.loads((out / "open.envelope.json").read_text())
    digest = hashlib.sha256((out / req["netlist"]).read_bytes()).hexdigest()
    if report.get("environment", {}).get("netlist_sha256") != digest:
        raise ValueError("coarse report does not identify this candidate deck")
    groups = {}
    for c in report.get("corners", []):
        if c["status"] != "pass":
            raise ValueError(f"unusable simulation: {c['corner_id']} ({c['status']})")
        key = (c["process"], c["temperature_c"], c["supply_v"]["Vdd"])
        vc = round(1000 * c["supply_v"]["Vc"])
        m = {item["name"]: item["value"] for item in c["measurements"]}
        d8, d0 = m["rise_t8"], m["rise_t0"]
        if d0 is None or d0 <= 0 or (d8 is not None and d8 <= d0):
            raise ValueError(f"check edge pairing at {c['corner_id']}")
        if vc in groups.setdefault(key, {}):
            raise ValueError(f"duplicate result: {key}, {vc} mV")
        # Column 2 is the PFD feedback branch timed from input REF. The PFD
        # itself compares this branch with refm.
        groups[key][vc] = (d8, None if d8 is None else d8 - d0, m.get("rise_t8_pfd"))

    expected = {}
    for u in req["corners"]["units"]:
        key = (u["process"]["name"], u["temperature_c"], u["supply_v"]["Vdd"])
        expected.setdefault(key, {})[round(1000 * u["supply_v"]["Vc"])] = u
    if groups.keys() != expected.keys():
        raise ValueError("missing or unexpected PVT corners")

    fine = []
    for key, units in expected.items():
        if groups[key].keys() != units.keys():
            raise ValueError(f"incomplete VCTRL grid: {key}")
        in_margin = sorted(v for v in units if 100 <= v <= round(key[2] * 1000) - 100)
        # Column 0 is the public REF-to-T8 crossing. For ff, also refine
        # column 1, the T0-to-T8 crossing for the 0020 K4 secant. Column 2
        # brackets one period from input REF to the PFD feedback branch.
        biases = set()
        for column in ([0, 1, 2] if key[0] == "mos_ff" else [0, 2]):
            biases.update(refinement_points([(v, groups[key][v][column]) for v in in_margin]))
        template = units[in_margin[0]]
        for v in sorted(biases):
            fine.append({**template, "supply_v": {**template["supply_v"], "Vc": v / 1000}})
    if not fine:
        raise ValueError("no in-margin bracket or adjacent pulse-loss boundary to refine")
    req["corners"]["units"] = fine
    with (out / "fine.request.json").open("x") as stream:
        json.dump(req, stream, indent=2)
        stream.write("\n")



def verify(out):
    """1 mV points across any public-T8 1 ns bracket that no fine sample resolved."""
    req = json.loads((out / "fine.request.json").read_text())
    groups = {}
    for name in ("open", "fine"):
        for c in json.loads((out / (name + ".envelope.json")).read_text())["corners"]:
            m = {item["name"]: item["value"] for item in c["measurements"]}
            groups.setdefault(c["process"], {})[round(1000 * c["supply_v"]["Vc"])] = m["rise_t8"]
    units = []
    for process, points in groups.items():
        template = next(u for u in req["corners"]["units"] if u["process"]["name"] == process)
        rail = round(1000 * template["supply_v"]["Vdd"])
        inside = [(v, d) for v, d in sorted(points.items()) if 100 <= v <= rail - 100 and d is not None]
        if any(abs(d - T) <= 0.02 * T for _, d in inside):
            continue
        for (lo, a), (hi, b) in zip(inside, inside[1:]):
            if min(a, b) < T < max(a, b):
                units += [{**template, "supply_v": {**template["supply_v"], "Vc": v / 1000}}
                          for v in range(lo + 1, hi)]
    if not units:
        raise ValueError("no unresolved bracket to verify")
    req["corners"]["units"] = units
    with (out / "verify.request.json").open("x") as stream:
        json.dump(req, stream, indent=2)
        stream.write("\n")

if __name__ == "__main__":
    (verify if sys.argv[2:] == ["--verify"] else refine)(Path(sys.argv[1]))
