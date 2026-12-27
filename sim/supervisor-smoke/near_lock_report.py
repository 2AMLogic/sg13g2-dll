"""Evaluate the near-lock phase sweeps (#478): per corner and frequency, the
settled state of every sampled phase, the entry and release brackets of the
false reset, and the band width as a fraction of T across frequencies.

    python3 -I near_lock_report.py RESULTS_DIR > bands.md     # tables
    python3 -I near_lock_report.py RESULTS_DIR --json         # bands.json

Reads <RESULTS_DIR>/sweep-f<MHz>.envelope.json, one klt sim report per
frequency over the three reduced-set corners (near_lock.py), and the archived
1 GHz ss reference envelopes when present. Nothing here simulates.
"""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import near_lock  # noqa: E402

ARCHIVED = HERE / "results/20261210T201000Z-near-lock/sweep.envelope.json"
CORNERS = {"ss": 1.08, "tt": 1.2, "ff": 1.32}


def mvals(corner):
    return {m["name"]: m.get("value") for m in corner.get("measurements", [])}


def state(lo, hi, half):
    if lo > half:
        return "H"
    if hi < half:
        return "L"
    return "M"


def rows_for(f0_ghz, corner):
    """[(phase, {tag: state}, rst_min, rst_max)] for one corner of one sweep."""
    table, _ = near_lock.windows(f0_ghz)
    half = CORNERS[corner["process"]] / 2
    values = mvals(corner)
    rows = []
    for phase, _, _ in table:
        key = round(phase * 1000)
        if f"rst_{key}_min" not in values:
            continue
        states = {}
        for tag in near_lock.NODES:
            lo, hi = values.get(f"{tag}_{key}_min"), values.get(f"{tag}_{key}_max")
            states[tag] = "?" if lo is None or hi is None else state(lo, hi, half)
        rows.append((phase, states, values[f"rst_{key}_min"], values[f"rst_{key}_max"]))
    return rows


def bracket(rows, want):
    """Adjacent (last non-matching, first matching) phases in the swept order, or None."""
    previous = None
    for phase, states, *_ in rows:
        if phase >= near_lock.CONTROL:
            break
        if states["rst"] == want:
            return (previous, phase) if previous is not None else (None, phase)
        previous = phase
    return None


def band(rows):
    entry = bracket(rows, "H")
    if entry is None:
        return {"entry": None, "release": None, "asserted_phases": []}
    asserted = [p for p, s, *_ in rows if s["rst"] == "H" and p < near_lock.CONTROL]
    release = None
    seen = False
    previous = None
    for phase, states, *_ in rows:
        if phase >= near_lock.CONTROL:
            break
        if states["rst"] == "H":
            seen = True
        elif seen:
            release = (previous, phase)
            break
        previous = phase
    return {"entry": entry, "release": release, "asserted_phases": asserted}


def load_sweeps(out):
    sweeps = {}
    for path in sorted(out.glob("sweep-f*.envelope.json")):
        env = json.loads(path.read_text())
        mhz = int(path.name[len("sweep-f") : -len(".envelope.json")])
        for corner in env.get("corners", []):
            sweeps[(mhz / 1000, corner["process"])] = (env, corner, path.name)
    return sweeps


def archived_ss():
    """The 1 GHz ss reference of record as (phase, states, rst_min, rst_max) rows."""
    if not ARCHIVED.exists():
        return None
    env = json.loads(ARCHIVED.read_text())
    corner = env["corners"][0]
    values = mvals(corner)
    rows = []
    delays = [800, 820, *range(840, 961, 5), 980, 1000, 1800]
    for delay in delays:
        phase = delay / 1000
        states = {}
        for tag in near_lock.NODES:
            lo, hi = values.get(f"{tag}_{delay}_min"), values.get(f"{tag}_{delay}_max")
            states[tag] = "?" if lo is None or hi is None else state(lo, hi, 1.08 / 2)
        rows.append((phase, states, values[f"rst_{delay}_min"], values[f"rst_{delay}_max"]))
    return rows, "results/20261227T161521Z-near-lock-f0/../20261210T201000Z-near-lock/sweep.envelope.json"


def band_facts(f0_ghz, rows, b):
    period = near_lock.period_ps(f0_ghz)
    facts = {
        "f0_ghz": f0_ghz,
        "asserted_phases": b["asserted_phases"],
        "entry": None,
        "release": None,
        "width_T": None,
        "entry_taph_lead_ps": None,
        "release_tapn_lead_ps": None,
        "control_1p8T_rst": next((s["rst"] for p, s, *_ in rows if p == near_lock.CONTROL), None),
        "range": [rows[0][0], max(p for p, *_ in rows if p < near_lock.CONTROL)] if rows else None,
        "step": near_lock.STEP,
    }
    if b["entry"]:
        lo, hi = b["entry"]
        facts["entry"] = [lo, hi]
        facts["entry_taph_lead_ps"] = [(period - x * period) / 2 for x in (lo, hi) if x is not None]
    if b["release"]:
        lo, hi = b["release"]
        facts["release"] = [lo, hi]
        facts["release_tapn_lead_ps"] = [period - x * period for x in (lo, hi)]
        if b["entry"] and b["entry"][0] is not None:
            facts["width_T"] = round(lo - b["entry"][0], 6)
    return facts


def table(rows, corner, f0_ghz):
    half = CORNERS[corner] / 2
    table_, _ = near_lock.windows(f0_ghz)
    starts = {round(p * 1000): (a, b) for p, a, b in table_}
    lines = [
        f"RST high means its minimum over the window exceeds {half} V; low means its maximum is below it.",
        "",
        "| d/T | Window (ns) | b_up | a_up | a_dn_n | OVER | set | RST | RST min (V) | RST max (V) |",
        "|---:|---:|:---:|:---:|:---:|:---:|:---:|:---:|---:|---:|",
    ]
    for phase, states, lo, hi in rows:
        a, b = starts[round(phase * 1000)]
        lines.append(
            f"| {phase:.3f} | {a / 1000:.2f}–{b / 1000:.2f} | {states['bup']} | {states['aup']} | "
            f"{states['adnn']} | {states['over']} | {states['set']} | {states['rst']} | {lo:.5f} | {hi:.5f} |"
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
    for (f0_ghz, corner_name), (env, corner, source) in sorted(sweeps.items()):
        key = f"{round(f0_ghz * 1000):04d}-{corner_name}"
        rows = rows_for(f0_ghz, corner)
        b = band(rows)
        facts[key] = band_facts(f0_ghz, rows, b)
        facts[key]["status"] = corner.get("status")
        facts[key]["runtime_s"] = corner.get("runtime_s")
        facts[key]["diagnostics"] = [d.get("code") for d in corner.get("diagnostics", [])]
        facts[key]["source"] = source
        facts[key]["first_rst_ns"] = next(
            (
                [round(x * 1e9, 4) for x in m["crossings"]["times"][:3]]
                for m in corner.get("measurements", [])
                if m["name"] == "rst_cross" and m.get("crossings")
            ),
            None,
        )
        facts[key]["pt_peak_V"] = mvals(corner).get("pt_peak")
        if not args.json:
            lines += [
                f"## {f0_ghz:g} GHz, {corner_name} / {CORNERS[corner_name]:g} V ({corner['corner_id']})",
                "",
                f"Status {corner.get('status')}, runtime {corner.get('runtime_s')} s. "
                f"Entry bracket {b['entry']}, release bracket {b['release']}.",
                "",
            ]
            lines += table(rows, corner_name, f0_ghz)
            lines.append("")
    if args.json:
        print(json.dumps(facts, indent=2))
    else:
        print("\n".join(lines))


if __name__ == "__main__":
    main()
