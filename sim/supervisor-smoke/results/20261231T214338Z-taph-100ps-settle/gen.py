"""Stage the #509 settling request: source leads aimed just either side of 100 ps.

The pin lead at a given source lead differs from draw to draw, so each
unresolved draw gets its own source leads, interpolated from its archived
(source lead, pin lead) points. Every request unit still runs all 32 draws.
Run from anywhere; writes requests/settle.request.json beside this file.
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent
BASE = RESULTS / "20261229T193656Z-taph-100ps"
GRID = RESULTS / "20261210T233500Z-tapbuf-setup/setup_tapbuf_ss_mc.envelope.json/report.json"
UNRESOLVED = (0, 1, 9, 14, 15, 18, 21, 22, 31)
TARGETS_PS = (99.90, 99.97, 100.03, 100.10)
REPLAY_NS = 0.265  # source lead shared with the original grid


def points(draw):
    """Return {source lead (ps): pin lead (ps)} for one draw from the archive."""
    out = {}
    for path in [GRID, *sorted(BASE.glob("out/setup_tapbuf_mm_*/report.json"))]:
        for unit in json.loads(path.read_text())["corners"]:
            if unit["monte_carlo"]["sample_index"] != draw:
                continue
            read = {m["name"]: m["value"] for m in unit["measurements"]}
            if read.get("t_taph_f") is not None:
                out[unit["supply_v"]["VLEAD"] * 1000] = (read["t_ref_r2"] - read["t_taph_f"]) * 1e12
    return out


def source_for(known, target):
    """Interpolate the source lead (ns) that gives `target` ps at the pin."""
    (s0, p0), (s1, p1) = sorted(sorted(known.items(), key=lambda kv: abs(kv[1] - target))[:4])[::3]
    return round((s0 + (target - p0) * (s1 - s0) / (p1 - p0)) / 1000, 6)


def main():
    leads = {REPLAY_NS}
    for draw in UNRESOLVED:
        known = points(draw)
        leads.update(source_for(known, target) for target in TARGETS_PS)
    request = json.loads((BASE / "requests/setup_tapbuf_mm_e.request.json").read_text())
    request["options"]["timeout_s"] = 30
    request["corners"]["supply_v"] = {"Vdd": [1.08] * len(leads), "VLEAD": sorted(leads)}
    request["batch"] = {"max_units_per_job": 96, "max_concurrent_jobs": 6, "capacity_wait_s": 600}
    (HERE / "requests/settle.request.json").write_text(json.dumps(request, indent=2) + "\n")
    print(f"{len(leads)} source leads, {32 * len(leads)} units")


if __name__ == "__main__":
    main()
