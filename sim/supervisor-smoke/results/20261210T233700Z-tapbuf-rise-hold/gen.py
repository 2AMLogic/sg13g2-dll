#!/usr/bin/env python3
"""Issue #389 step 5: rising-TAPH hold bound through the REF rise, tap_buffer-driven TAPH.
Run: python3 -I gen.py (writes decks/, requests/ beside it)."""
import json, pathlib
here = pathlib.Path(__file__).parent
root = here.parents[3]
st = root / "sim/supervisor-smoke/results/20261210T233500Z-tapbuf-setup"
sup = (root / "design/netlist/supervisor.spice").read_text()
tb = (root / "design/netlist/tap_buffer.spice").read_text()
body = """* Issue #389 step 5: rising-TAPH hold bound. Same bench as the step-2 setup deck (REF = the
* smoke bench clock, 0.5 ns base delay, 30 ps edges, 1 ns period; TAPN the unchanged 0.8 T
* copy; committed tap_buffer XTB drives the TAPH pin; over carries the XIPO inv_lv load), but
* TAPH makes ONE rising 30 ps source edge whose 50 % point is `off` after the SECOND REF rise
* (1.5 ns); `off` < 0 means TAPH rises before REF. Vlead is `off` in ns, swept by alter
* (corners.supply_v VLEAD). The pin offset is read per unit from t_taph_r - t_ref_r2.
* TAPH stays high through 2.4 ns (b_up is scored there, before the next REF rise at 2.5 ns).
* Simulated, never measured.
Vdd vdd 0 1.2
Vck ck 0 PULSE(0 1 0.5n 30p 30p 0.47n 1n)
Vtn tn 0 PULSE(0 1 1.3n 30p 30p 0.47n 1n)
Vlead lead 0 DC 0.000
Bref ref 0 V = v(vdd)*v(ck)
Btapn tapn 0 V = v(vdd)*v(tn)
Btaph taph_src 0 V = v(vdd)*max(0,min(1,(time-1.485e-9-v(lead)*1e-9)/30e-12))
XTB taph_src taph vdd 0 tap_buffer
Bhalf half 0 V = 0.5*v(vdd)
XWIN ref tapn taph over vdd 0 win_det
XLO over over_ld vdd 0 inv_lv
"""
(here / "decks/rise_hold.spice").write_text(sup.rstrip("\n") + "\n\n" + tb.split("\n", 2)[2] + "\n" + body)
base = json.loads((st / "requests/setup_tapbuf_ss.request.json").read_text())
base["_comment"] = ["Issue #389 step 5: rising-TAPH hold bound through REF rise at the reduced-set corners (decks/rise_hold.spice). Pin offset = t_taph_r - t_ref_r2. PROBE, not a graded result. Simulated, never measured."]
base["netlist"] = "../decks/rise_hold.spice"
base["measurements"] = [
 {"name": "t_ref_r2", "spice": ".meas tran t_ref_r2 when v(ref)=v(half) rise=2", "unit": "s"},
 {"name": "t_taph_r", "spice": ".meas tran t_taph_r when v(taph)=v(half) rise=1", "unit": "s"},
 {"name": "bup_end", "spice": ".meas tran bup_end find v(xwin.b_up) at=2.4n", "unit": "V"},
 {"name": "bup_max", "spice": ".meas tran bup_max max v(xwin.b_up) from=1.3n to=2.4n", "unit": "V"},
 {"name": "bup_pre_max", "spice": ".meas tran bup_pre_max max v(xwin.b_up) from=1.3n to=1.5n", "unit": "V"},
 {"name": "over_pk", "spice": ".meas tran over_pk max v(over) from=1.3n to=2.4n", "unit": "V"}]
offs = [round(-0.28 + 0.01 * i, 2) for i in range(31)]  # source offsets -280..+20 ps, 10 ps steps
for k, (p, t, v) in {"ss": ("mos_ss", 125, 1.08), "tt": ("mos_tt", 27, 1.2), "ff": ("mos_ff", -40, 1.32)}.items():
    r = json.loads(json.dumps(base))
    r["corners"] = {"process": [p], "temperature_c": [t], "supply_v": {"Vdd": [v] * len(offs), "VLEAD": offs}}
    (here / f"requests/rise_hold_{k}.request.json").write_text(json.dumps(r, indent=1) + "\n")
