#!/usr/bin/env python3
"""Issue #389 step 4: tt/ff periodic near-lock probes. Run: python3 -I gen.py (writes decks/, requests/)."""
import json, pathlib
here = pathlib.Path(__file__).parent
root = here.parents[3]
nl = root / "sim/supervisor-smoke/results/20261203T171313Z-near-lock"
sup = (root / "design/netlist/supervisor.spice").read_text()
def ph(delay):  # periodic trapezoid: 30 ps edges, high 0.47 ns, period 1 ns, rising edge starts at `delay`
    x = f"(time-({delay}))"
    p = f"({x}-floor({x}/1n)*1n)"
    return f"max(0,min(1,{p}/30p))-max(0,min(1,({p}-0.5n)/30p))"
body = f"""* Issue #389 step 4: periodic open-loop near-lock probe at tt / ff. Same bench as
* results/20261203T171313Z-near-lock (T = 1 ns, REF 30 ps edges 50 % duty, TAPN lags REF
* by d, TAPH by d/2, EN rises at 3 ns, 20k / 0.05p loop model holding VCTRL at 0.6 V of the
* ss deck rail -- see Vlp below), but ONE d per unit: Vd is the delay d in ns (alter,
* corners.supply_v), and TAPN/TAPH are periodic behavioural trapezoids so d needs no
* PULSE rebuild. The delay lines are ideal sources, as in the ss deck. Simulated, never measured.
Vdd vdd 0 1.2
Vck ck 0 PULSE(0 1 0.5n 30p 30p 0.47n 1n)
Vd d 0 DC 0.8
Bref ref 0 V = v(vdd)*v(ck)
Btapn tapn 0 V = v(vdd)*({ph('0.5n+v(d)*1n')})
Btaph taph 0 V = v(vdd)*({ph('0.5n+v(d)*0.5n')})
Ven en 0 PWL(0 0 3n 0 3.1n 1.2)
Blp lp 0 V = 0.5*v(vdd)
Rlp lp vctrl 20k
Cl vctrl 0 0.05p
XDUT ref tapn taph en vctrl refm rst vdd 0 supervisor
Cm refm 0 4f
Bhalf half 0 V = 0.5*v(vdd)
"""
(here / "decks/nearlock.spice").write_text(sup.rstrip("\n") + "\n\n" + body)
ds = [round(0.8 + 0.05 * i, 2) for i in range(9)]  # 0.8 .. 1.2 T
W = "from=12n to=20n"
meas = [("t_ref_r", "when v(ref)=v(half) rise=14"), ("t_tapn_r", "when v(tapn)=v(half) rise=14"), ("t_taph_r", "when v(taph)=v(half) rise=14")]
mm = []
for n, e in meas:
    mm.append({"name": n, "spice": f".meas tran {n} {e}", "unit": "s"})
for n, node in [("bup", "xdut.xwin.b_up"), ("aup", "xdut.xwin.a_up"), ("adnn", "xdut.xwin.a_dn_n"), ("over", "xdut.over"), ("set", "xdut.set"), ("rst", "rst")]:
    for k in ("min", "max"):
        mm.append({"name": f"{n}_{k}", "spice": f".meas tran {n}_{k} {k} v({node}) {W}", "unit": "V"})
base = json.loads((nl / "requests/near-lock.json").read_text())
base["_comment"] = ["Issue #389 step 4: tt/ff periodic near-lock probe, d = 0.8..1.2 T in 0.05 T steps, one d per unit (Vd alter). PROBE at the reduced-set corners, not a graded result. Simulated, never measured."]
base["netlist"] = "../decks/nearlock.spice"
base["options"]["osdi_preload"] = [f"/home/ubuntu/share/pdk/ihp-sg13g2/libs.tech/ngspice/osdi/{n}.osdi" for n in ("psp103", "psp103_nqs", "r3_cmc", "mosvar")]
base["analysis"] = {"kind": "tran", "args": "2p 22n"}
base["measurements"] = mm
for k, (p, t, v) in {"tt": ("mos_tt", 27, 1.2), "ff": ("mos_ff", -40, 1.32)}.items():
    r = json.loads(json.dumps(base))
    r["corners"] = {"process": [{"name": p, "sections": [p, {"lib": "libs.tech/ngspice/models/cornerRES.lib", "section": "res_typ"}]}], "temperature_c": [t], "supply_v": {"Vdd": [v] * len(ds), "Vd": ds}}
    (here / f"requests/nearlock_{k}.request.json").write_text(json.dumps(r, indent=1) + "\n")
