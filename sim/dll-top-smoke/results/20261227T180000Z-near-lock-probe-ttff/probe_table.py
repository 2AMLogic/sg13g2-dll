"""Render the #477 probe tables from probe_trace.json.

Usage: python3 -I probe_table.py probe_trace.json

All times are ps relative to the REF rise of the row unless named otherwise.
Negative means before the rise. Sampled launch quantities are relative to
its own REF rise, one period earlier, and 'new' refers to the current launch.
"""

import json
import sys
from pathlib import Path

STARTS = {
    "vic1p000_vtclkn1p000_vtdis100000p000_vtonn1p000": "s1 min rail",
    "vic0p000_vtclkn1p000_vtdis100000p000_vtonn1p000": "s2 max rail",
    "vic0p500_vtclkn1p000_vtdis100000p000_vtonn1p000": "s3 mid",
    "vicn1p000_vtclkn1p000_vtdis100000p000_vtonn1p000": "s5a power-up",
    "vicn1p000_vtclkn1p000_vtdis100000p000_vton200p000": "s5b enable while running",
    "vicn1p000_vtclkn1p000_vtdis800p000_vtonn1p000": "s5c re-enable",
    "vicn1p000_vtclk200p000_vtdis100000p000_vtonn1p000": "s5d late clock",
}
PERIOD_PS = 1000
TERMS = ("b_up", "a_up", "a_dn_n")
MASTER = (("xbup.dn", "dn rise"), ("xbup.ckb", "ckb fall"), ("xbup.qmb", "qmb rise"), ("xbup.qmb", "qmb fall"), ("xbup.qm", "qm fall"), ("xbup.qm", "qm rise"), ("xbup.ckd", "ckd rise"))
# Column labels for the master table, in order.
LABELS = ("dn rise", "ckb fall", "qmb rise", "qmb fall", "qm fall", "qm rise", "ckd rise")


def start_of(name):
    for key, label in STARTS.items():
        if key in name:
            return label
    return name


def corner_of(name):
    for proc, prefix, suffix, vdd, temp in (
        ("tt", "mos_tt_Vdd1p200_", "_27C", 1.200, 27),
        ("ff", "mos_ff_Vdd1p320_", "_n40C", 1.320, -40),
    ):
        if name.startswith(prefix) and name.endswith(suffix):
            return proc, vdd, temp
    raise ValueError(f"unknown probe corner: {name}")


def fmt(x):
    return "-" if x is None or x == [] else (f"{x[0]:+.1f}" if isinstance(x, list) else f"{x:+.1f}" if isinstance(x, float) else str(x))


def tap_crossings(row, edge):
    offsets = (row[f"{edge}_before_ps"], row[f"{edge}_after_ps"])
    return [offset for offset in offsets if offset is not None]


def transitions(row, signal):
    level = "H" if row[f"{signal}_before"] else "L"
    events = sorted(
        (offset, direction)
        for direction in ("rise", "fall")
        for offset in row[f"{signal}_{direction}_after_ps"]
    )
    return ", ".join([level] + [f"{direction}s {offset:+.1f}" for offset, direction in events])


def sampled_pulse(previous, row):
    """Associate the observed T8 crossing with the preceding REF interval."""
    if previous is None or row["t8_rise_before_ps"] is None:
        return None, None, None
    delay = round(PERIOD_PS + row["t8_rise_before_ps"], 1)
    if previous["delay_ps"] != delay:
        return None, None, None
    t4_rise = previous["t4_rise_ps"]
    if t4_rise is None:
        return delay, None, None
    t4_offset = round(t4_rise - delay / 2, 1)
    fall = row["t4_fall_before_ps"]
    if fall is None:
        fall = row["t4_fall_after_ps"]
    width = None
    if fall is not None:
        duration = PERIOD_PS + fall - t4_rise
        if 0 < duration < PERIOD_PS:
            width = round(duration, 1)
    return delay, t4_offset, width


def main(path):
    data = json.loads(Path(path).read_text())
    for name, u in data.items():
        proc, vdd, temp = corner_of(name)
        print(f"### {proc} / {vdd:.3f} V / {temp} °C, {start_of(name)}\n")
        print(f"REF rises: {u['ref_rises']}; run to {u['end_ns']} ns; REF rise 10-90 {u['ref_rise_10_90_ps'][0]} ps. OVER rises (ns): {', '.join(f'{x:.4f}' for x in u['over_rises_ns'])}; RST rises: {', '.join(f'{x:.4f}' for x in u['rst_rises_ns'])}; RST falls: {', '.join(f'{x:.4f}' for x in u['rst_falls_ns'])}. At the end RST {u['rst_end_v']:.3f} V, OVER {u['over_end_v']:.3f} V, VCTRL {u['vctrl_end_v']:.3f} V.\n")
        print("| Tap | rise after REF, first | min | max | last | rise 10-90 | fall 90-10 |")
        print("|---|---:|---:|---:|---:|---:|---:|")
        for tap, s in u["taps"].items():
            print(f"| {tap} | {fmt(s['rise_after_ref_ps_first'])} | {fmt(s['rise_after_ref_ps_min'])} | {fmt(s['rise_after_ref_ps_max'])} | {fmt(s['rise_after_ref_ps_last'])} | {fmt(s['rise_10_90_ps'])} | {fmt(s['fall_90_10_ps'])} |")
        rows = [r for r in u["per_edge"] if r["delay_ps"] is not None]
        deltas = [r["t4_minus_half_delay_ps"] for r in rows if r["t4_minus_half_delay_ps"] is not None]
        if deltas:
            print(f"\nT4 rose {min(deltas):.1f} to {max(deltas):.1f} ps after half the REF-to-T8 delay over {len(deltas)} launches.")
        falls = [offset for row in u["per_edge"] for offset in tap_crossings(row, "t4_fall")]
        if falls:
            print(f"T4 fell between {min(falls):+.1f} and {max(falls):+.1f} ps relative to the sampling REF rise.\n")
        sampled = {}
        previous = None
        for row in u["per_edge"]:
            sampled[row["ref_edge"]] = sampled_pulse(previous, row)
            previous = row
        print("Delays, offsets and widths are in ps. Tap crossings are timed from this REF rise "
              "over half a period on each side. The sampler and OVER columns give the level just "
              "before REF and each transition in the following period, in ps from REF.\n")
        print("| REF rise (ns) | Sampled delay | Sampled T4 offset | Sampled T4 width | New delay | T4 fall | T8 rise | T8 fall | b_up | a_up | a_dn_n | OVER | RST (V) | VCTRL (V) |")
        print("|---:|---:|---:|---:|---:|---:|:---:|:---:|:---:|:---:|:---:|:---:|---:|---:|")
        for r in u["per_edge"]:
            delay, offset, width = sampled[r["ref_edge"]]
            taps = [
                ", ".join(f"{t:+.1f}" for t in tap_crossings(r, edge)) or "-"
                for edge in ("t4_fall", "t8_rise", "t8_fall")
            ]
            signals = [transitions(r, name) for name in (*TERMS, "over")]
            print(
                f"| {r['ref_ns']:.4f} | {fmt(delay)} | {fmt(offset)} | {fmt(width)} | {fmt(r['delay_ps'])} | "
                + " | ".join(taps + signals)
                + f" | {r['rst_v']:.3f} | {r['vctrl_v']:.3f} |"
            )
        if u["assertions"]:
            print("\nAt each OVER rise: the T4 fall and T8 rise relative to the REF rise that produced the samples (positive = before the rise), and the `b_up` master.\n")
            print("| OVER rise (ns) | REF rise (ns) | Sampled delay | New delay | T4 fall lead | T8 rise lead | " + " | ".join(LABELS) + " | b_up rise | a_up rise | a_dn_n |")
            print("|---:|---:|---:|---:|---:|---:|" + "---:|" * len(MASTER) + "---:|---:|:---:|")
            for a in u["assertions"]:
                delay, _, _ = sampled[a["ref_edge"]]
                cells = []
                for n, which in MASTER:
                    kind = "fall" if which.endswith("fall") else "rise"
                    cells.append(fmt(a[f"{n}_{kind}_after_ps"] or a[f"{n}_{kind}_before_ps"]))
                print(
                    f"| {a['over_rise_ns']:.4f} | {a['ref_ns']:.4f} | {fmt(delay)} | {fmt(a['delay_ps'])} | {fmt(a['t4_fall_lead_ps'])} | {fmt(a['t8_rise_lead_ps'])} | "
                    + " | ".join(cells)
                    + f" | {fmt(a['b_up_rise_after_ps'])} | {fmt(a['a_up_rise_after_ps'])} | {transitions(a, 'a_dn_n')} |"
                )
        print()


if __name__ == "__main__":
    main(sys.argv[1])
