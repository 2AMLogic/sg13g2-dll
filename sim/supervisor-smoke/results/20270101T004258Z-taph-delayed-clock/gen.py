#!/usr/bin/env python3
"""Stage the #511 after-change decks and requests (delayed TAPH sampling clock).

Every deck is the CURRENT design export (supervisor.spice, plus the committed
tap_buffer.spice where the baseline bench used it) followed by the probe body of
the archived baseline deck, copied from the archive unchanged. Requests are the
archived ones with only the fields named below replaced. Run once, from any
directory: python3 -I gen.py (writes decks/ and requests/ beside this file).
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RESULTS = HERE.parent
SETUP = RESULTS / "20261210T233500Z-tapbuf-setup"
RISE = RESULTS / "20261210T233700Z-tapbuf-rise-hold"
TTFF = RESULTS / "20261210T233600Z-nearlock-ttff"
SETTLE = RESULTS / "20261231T214338Z-taph-100ps-settle"

SUP = (ROOT / "design/netlist/supervisor.spice").read_text()
# Same two header lines dropped as in the baseline generators.
TB = (ROOT / "design/netlist/tap_buffer.spice").read_text().split("\n", 2)[2]

CORNERS = {"ss": ("mos_ss", 125, 1.08), "tt": ("mos_tt", 27, 1.2),
           "ff": ("mos_ff", -40, 1.32), "sf": ("mos_sf", 125, 1.08)}


def probe_body(deck, marker):
    """The archived deck from the first line starting with `marker` to its end."""
    text = deck.read_text()
    return text[text.index("\n" + marker) + 1:]


def write_deck(name, body, with_buffer):
    parts = [SUP.rstrip("\n"), ""] + ([TB] if with_buffer else []) + [body]
    (HERE / "decks" / name).write_text("\n".join(parts))


def write_request(name, request, comment, deck, corner, extra, leads_name, leads, mc=False):
    process, temp, vdd = CORNERS[corner]
    request = json.loads(json.dumps(request))
    request["_comment"] = [comment, "Simulated, never measured."]
    request["netlist"] = f"../decks/{deck}"
    old = request["corners"]["process"][0]
    if isinstance(old, dict):  # near-lock: MOS section plus res_typ
        entry = {"name": process, "sections": [process, old["sections"][1]]}
    else:
        entry = process + ("_mismatch" if mc else "")
    request["corners"] = {"process": [entry], "temperature_c": [temp],
                          "supply_v": {"Vdd": [vdd] * len(leads), leads_name: leads}}
    request["options"]["timeout_s"] = extra
    request["backend"] = "batch"
    request["batch"] = {"max_units_per_job": 96, "max_concurrent_jobs": 4, "capacity_wait_s": 600}
    (HERE / "requests" / f"{name}.request.json").write_text(json.dumps(request, indent=2) + "\n")


def steps(first_ps, last_ps, step_ps):
    return [round(ps / 1000, 6) for ps in range(first_ps, last_ps + 1, step_ps)]


def main():
    write_deck("setup_tapbuf.spice",
               probe_body(SETUP / "decks/setup_tapbuf.spice", "* win_det / dffr_lv setup-margin probe body"), True)
    write_deck("rise_hold.spice",
               probe_body(RISE / "decks/rise_hold.spice", "* Issue #389 step 5"), True)
    write_deck("nearlock.spice",
               probe_body(TTFF / "decks/nearlock.spice", "* Issue #389 step 4"), False)

    # Falling-TAPH setup. Source leads 40-300 ps in 5 ps steps at each corner
    # (the buffer adds about 164 / 111 / 75 ps at ss / tt / ff), plus the
    # source lead near each corner's 100 ps pin lead. t_bup_r is dropped: it
    # has no value when capture is low.
    base = json.loads((SETUP / "requests/setup_tapbuf_ss_fine.request.json").read_text())
    base["measurements"] = [m for m in base["measurements"] if m["name"] != "t_bup_r"]
    for corner in CORNERS:
        write_request(f"setup_{corner}", base, f"#511 falling-TAPH setup, {corner}, 5 ps source grid.",
                      "setup_tapbuf.spice", corner, 30, "VLEAD", steps(40, 300, 5))

    # Rising TAPH: the baseline offsets, extended upward because the later
    # sampling edge moves the capture boundary later.
    base = json.loads((RISE / "requests/rise_hold_ss.request.json").read_text())
    for corner in ("ss", "tt", "ff"):
        write_request(f"rise_{corner}", base, f"#511 rising-TAPH capture through REF, {corner}.",
                      "rise_hold.spice", corner, 30, "VLEAD", steps(-280, 130, 10))

    # Periodic near-lock: the #389 tt/ff bench and grid, now at ss too, with the
    # d = 0.8 .. 1.2 T grid refined to 0.01 T and the 1.8 T control.
    base = json.loads((TTFF / "requests/nearlock_tt.request.json").read_text())
    ds = [round(0.8 + 0.01 * i, 2) for i in range(41)] + [1.8]
    for corner in ("ss", "tt", "ff"):
        write_request(f"nearlock_{corner}", base, f"#511 periodic near-lock, {corner}, d = 0.80-1.20 T in 0.01 T and 1.8 T.",
                      "nearlock.spice", corner, 600, "Vd", ds)

    # The over-delay side of the same bench: d = 1.25 .. 2.05 T in 0.05 T.
    over = [round(1.25 + 0.05 * i, 2) for i in range(17)]
    for corner in ("ss", "tt", "ff"):
        write_request(f"overdelay_{corner}", base, f"#511 periodic over-delay, {corner}, d = 1.25-2.05 T in 0.05 T.",
                      "nearlock.spice", corner, 600, "Vd", over)


if __name__ == "__main__":
    main()
