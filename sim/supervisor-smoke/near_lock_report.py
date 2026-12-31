"""Evaluate the near-lock phase sweeps (#478): per corner and frequency, the
settled state of every sampled phase, the entry and release brackets of the
false reset, and the band width as a fraction of T across frequencies.

    python3 -I near_lock_report.py RESULTS_DIR > tables.md
    python3 -I near_lock_report.py RESULTS_DIR --json > bands.json

Reads <RESULTS_DIR>/sweep-f<MHz>.envelope.json, one klt sim report per
frequency over the three reduced-set corners (near_lock.py). Nothing here simulates.
"""

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import near_lock  # noqa: E402


def mvals(corner):
    return {
        m["name"]: m.get("value")
        for m in corner.get("measurements", [])
        if m.get("status", "pass") == "pass"
    }


def state(lo, hi, half):
    if lo is None or hi is None or lo > hi:
        return "?"
    if lo > half:
        return "H"
    if hi < half:
        return "L"
    return "M"


def rows_for(f0_ghz, corner):
    """[(phase, {tag: state}, rst_min, rst_max)] for one corner of one sweep."""
    table, _ = near_lock.windows(f0_ghz)
    half = corner["supply_v"]["Vdd"] / 2
    values = mvals(corner)
    rows = []
    for phase, _, _ in table:
        key = round(phase * 1000)
        states = {}
        for tag in near_lock.NODES:
            lo, hi = values.get(f"{tag}_{key}_min"), values.get(f"{tag}_{key}_max")
            states[tag] = state(lo, hi, half)
        rows.append((phase, states, values.get(f"rst_{key}_min"), values.get(f"rst_{key}_max")))
    return rows


def load_sweeps(out):
    sweeps = {}
    for path in sorted(out.glob("sweep-f*.envelope.json")):
        env = json.loads(path.read_text())
        mhz = int(path.name[len("sweep-f") : -len(".envelope.json")])
        for corner in env.get("corners", []):
            sweeps[(mhz / 1000, corner["process"], corner["corner_id"])] = (corner, path.name)
    return sweeps


def band_facts(f0_ghz, rows, corner_status):
    """Bracket a single settled high interval with adjacent settled low samples."""
    sweep = [(p, states["rst"]) for p, states, *_ in rows if p < near_lock.CONTROL]
    control = next((states["rst"] for p, states, *_ in rows if p == near_lock.CONTROL), None)
    facts = {
        "f0_ghz": f0_ghz,
        "band_status": "ungraded",
        "asserted_phases": None,
        "entry": None,
        "release": None,
        "width_T": None,
        "entry_taph_lead_ps": None,
        "release_tapn_lead_ps": None,
        "control_1p8T_rst": control,
        "range": [sweep[0][0], sweep[-1][0]] if sweep else None,
        "step": near_lock.STEP,
    }
    if corner_status != "pass":
        return facts

    facts["asserted_phases"] = [p for p, rst in sweep if rst == "H"]
    facts["band_status"] = "indeterminate"
    if control != "H":
        return facts
    states = "".join(rst for _, rst in sweep)
    if states and all(rst == "L" for rst in states):
        facts["band_status"] = "no assertion"
        return facts

    # Missing or mixed samples and separated high intervals cannot establish
    # both edges of one band. The 1.8 T control is outside the swept range.
    interval = re.fullmatch(r"L+(H+)L+", states)
    if interval:
        first_high, first_low = interval.span(1)
        entry = [sweep[first_high - 1][0], sweep[first_high][0]]
        release = [sweep[first_low - 1][0], sweep[first_low][0]]
        period = near_lock.period_ps(f0_ghz)
        facts.update(
            band_status="bounded",
            entry=entry,
            release=release,
            width_T=round(release[0] - entry[0], 6),
            entry_taph_lead_ps=[(period - x * period) / 2 for x in entry],
            release_tapn_lead_ps=[period - x * period for x in release],
        )
    return facts


def table(rows, vdd, f0_ghz):
    half = vdd / 2
    table_, _ = near_lock.windows(f0_ghz)
    starts = {round(p * 1000): (a, b) for p, a, b in table_}
    lines = [
        f"RST is high when its minimum exceeds {half} V and low when its maximum is below that threshold.",
        "",
        "| d/T | Window (ns) | b_up | a_up | a_dn_n | OVER | set | RST | RST min (V) | RST max (V) |",
        "|---:|---:|:---:|:---:|:---:|:---:|:---:|:---:|---:|---:|",
    ]
    for phase, states, lo, hi in rows:
        a, b = starts[round(phase * 1000)]
        lo_text = "?" if lo is None else f"{lo:.5f}"
        hi_text = "?" if hi is None else f"{hi:.5f}"
        lines.append(
            f"| {phase:.3f} | {a / 1000:.2f}–{b / 1000:.2f} | {states['bup']} | {states['aup']} | "
            f"{states['adnn']} | {states['over']} | {states['set']} | {states['rst']} | {lo_text} | {hi_text} |"
        )
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--json", action="store_true", help="print bands.json")
    args = parser.parse_args()
    sweeps = load_sweeps(args.out)
    facts = {}
    lines = []
    units = Counter((f0_ghz, process) for f0_ghz, process, _ in sweeps)
    for (f0_ghz, corner_name, corner_id), (corner, source) in sorted(sweeps.items()):
        key = f"{round(f0_ghz * 1000):04d}-{corner_name}"
        # Two units of one process (other supply or temperature) keep both.
        if units[(f0_ghz, corner_name)] > 1:
            key += f" ({corner_id})"
        rows = rows_for(f0_ghz, corner)
        band = band_facts(f0_ghz, rows, corner.get("status"))
        facts[key] = band
        facts[key]["status"] = corner.get("status")
        facts[key]["runtime_s"] = corner.get("runtime_s")
        facts[key]["diagnostics"] = [d.get("code") for d in corner.get("diagnostics", [])]
        facts[key]["source"] = source
        facts[key]["first_rst_ns"] = next(
            (
                [round(x * 1e9, 4) for x in (m["crossings"].get("times") or [])[:3]]
                for m in corner.get("measurements", [])
                if m["name"] == "rst_cross" and m.get("crossings")
            ),
            None,
        )
        facts[key]["pt_peak_V"] = mvals(corner).get("pt_peak")
        if not args.json:
            summary = f"Band {band['band_status']}."
            if band["band_status"] == "bounded":
                entry_lo, entry_hi = band["entry"]
                release_lo, release_hi = band["release"]
                summary = (
                    f"Entry ({entry_lo:.3f}, {entry_hi:.3f}] T, "
                    f"release ({release_lo:.3f}, {release_hi:.3f}] T."
                )
            vdd = corner["supply_v"]["Vdd"]
            lines += [
                f"## {f0_ghz:g} GHz, {corner_name} / {vdd:g} V ({corner['corner_id']})",
                "",
                f"Status {corner.get('status')}, runtime {corner.get('runtime_s')} s. {summary}",
                "",
            ]
            lines += table(rows, vdd, f0_ghz)
            lines.append("")
    if args.json:
        print(json.dumps(facts, indent=2))
    else:
        print("\n".join(lines))


if __name__ == "__main__":
    main()
