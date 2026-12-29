#!/usr/bin/env python3
"""Generate the issue #389 step-2 deck and requests (tap_buffer-driven setup sweep).
Run from the repo root:  python3 -I <this file>   (writes decks/ and requests/ beside it)."""
import json, pathlib, re
here = pathlib.Path(__file__).parent
root = here.parents[3]
old = root / "sim/supervisor-smoke/results/20261123T101910Z-setup"
sup = (root / "design/netlist/supervisor.spice").read_text()
tb = (root / "design/netlist/tap_buffer.spice").read_text()
oldbody = (old / "decks/sup_setup.spice").read_text().splitlines()
# probe body of the old deck: everything after the committed netlist export
body = "\n".join(oldbody[324:])
# the ideal TAPH source now drives the committed tap_buffer, whose OUT is the TAPH pin
body = body.replace("Btaph taph 0", "Btaph taph_src 0")
body = body.replace("XWIN ref tapn taph over vdd 0 win_det",
                    "XTB taph_src taph vdd 0 tap_buffer\nXWIN ref tapn taph over vdd 0 win_det")
hdr = """* Issue #389 step 2: setup re-bracket with the committed tap_buffer driving TAPH.
* Deck = design/netlist/supervisor.spice (committed export, verbatim) +
* design/netlist/tap_buffer.spice (committed, verbatim) + the #195 setup probe
* body with ONE change: the ideal TAPH source (taph_src, 30 ps edges) drives
* XTB (tap_buffer) whose OUT is the TAPH pin that win_det.XBUP.D sees. VLEAD is
* the SOURCE lead; the pin lead is read per unit from t_ref_r2 - t_taph_f.
* Simulated, never measured.
"""
(here / "decks/setup_tapbuf.spice").write_text(sup.rstrip("\n") + "\n\n" + tb.split("\n", 2)[2] + "\n" + body + "\n")
base = json.loads((old / "requests/supss_setup.request.json").read_text())
base["_comment"] = [
 "Issue #389 step 2: win_det TAPH setup re-bracket with the committed tap_buffer driving TAPH (decks/setup_tapbuf.spice).",
 "Same stimulus, loads, grading (bup_end at 2.4 ns vs 50 % rail) as the #195 replay; VLEAD is the ideal SOURCE lead into tap_buffer, the PIN lead is t_ref_r2 - t_taph_f.",
 "PROBE at the reduced-set corners, not a graded result. /home/ubuntu/share/pdk/ihp-sg13g2/libs.tech/ngspice/osdi substituted at staging. Simulated, never measured."]
base["netlist"] = "../decks/setup_tapbuf.spice"
corners = {"ss": ("mos_ss", 125, 1.08), "tt": ("mos_tt", 27, 1.2), "ff": ("mos_ff", -40, 1.32)}
leads = [round(0.04 + 0.01 * i, 2) for i in range(21)]
for k, (p, t, v) in corners.items():
    r = json.loads(json.dumps(base))
    r["corners"] = {"process": [p], "temperature_c": [t],
                    "supply_v": {"Vdd": [v] * len(leads), "VLEAD": leads}}
    (here / f"requests/setup_tapbuf_{k}.request.json").write_text(json.dumps(r, indent=1) + "\n")
