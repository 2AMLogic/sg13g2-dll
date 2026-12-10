#!/usr/bin/env python3
"""Generate vbp_gen.gds -- layout of design/netlist/vbp_gen.spice (issue #411).

The delay line's PMOS-bias generator (T1 item 2): a diode NMOS MNB biased
through a 190 um rppd RB, a 95 um + 95 um rppd divider (vref), and two
instances of the `vbp_ota` sub-circuit -- XAB buffers VCTRL into vbuf, XAI
integrates vref against the filtered feedback f and drives VBP. One flat
cell, every device drawn by the pinned klt generators (`mos_array`,
`res_array`, `cap_array`), interconnect drawn here (layout/common.py).

    row y=0      MNB | OTA(XAB) | OTA(XAI)
    OTA          N4 [MT MN5A MN5B] | N10 [M1A M2A M2B M1B] | Pm [MP1 MP2]
                 | Po [MP5A..D]  then RZ (rppd 8 um) and CC (cmim 10x10)
    resistors    one rppd row each, above the device row, pads at both ends

Routing model (common.py): horizontal runs are net-unique Metal2 tracks, bottom
band for S/D nets, top band for gates, vertical connections are Metal1 stubs
or channels joined to tracks by drawn Via1s. The MiM cap's plates (TopMetal1
top plate = netlist pin 1, Metal5 bottom plate = pin 2) are brought down to
Metal2 through Via4/Via3/Via2 stacks.

Run from the repo root:

    uv run --with klayout==0.30.13 python3 layout/vbp_gen/generate.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from common import Cell, Part, write_flat_reference  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "vbp_gen.gds")

VIA2, M3, VIA3, M4, VIA4, M5 = (29, 0), (30, 0), (49, 0), (50, 0), (66, 0), (67, 0)
TOPVIA1, TM1 = (125, 0), (126, 0)

# --- Metal2 track bands ----------------------------------------------------
BOTTOM = ["VSS", "VDD", "tl1", "vbuf", "a1", "b1", "tl2", "VBP", "a2", "b2"]
Y_B = {n: -1.0 - 0.8 * k for k, n in enumerate(BOTTOM)}
TOP = ["nb", "vbuf", "VCTRL", "a1", "b1", "f", "vref", "a2", "b2"]
Y_T = {n: 12.0 + 0.8 * k for k, n in enumerate(TOP)}
MIN_GAP = 4.5
Y_ROW0, ROW_PITCH = 26.0, 2.4

c = Cell("vbp_gen")
xs_b = {n: [] for n in BOTTOM}     # x extents each track must reach
xs_t = {n: [] for n in TOP}


def mos(name, flavor, w, l, cols):
    return Part(name, "mos_array",
                {"rows": 1, "cols": cols, "dummy": 1, "flavor": flavor,
                 "w_um": w, "l_um": l, "topology": "array",
                 "gate_contact": True}, HERE)


def pc(pl, i, term):
    a, b = pl.pad(i, term)
    return (a + b) / 2


def bot(net, pl, i, term):
    c.stub_sd_dn(net, pl, i, term, Y_B[net])
    xs_b[net].append(pc(pl, i, term))


def top(net, pl, i):
    c.stub_g_up(net, pl, i, Y_T[net])
    xs_t[net].append(pc(pl, i, "g"))


def link(net, x):
    c.vlink(net, x, Y_B[net], Y_T[net])
    xs_b[net].append(x)
    xs_t[net].append(x)


# --- MiM cap, rppd resistors ----------------------------------------------------
CAP = Part("vb_cap", "cap_array", {"num": 1, "plate_w_um": 10.0, "plate_h_um": 10.0}, HERE)
CAP_TOP = (CAP.ports["C0_TOP"]["x_um"], CAP.ports["C0_TOP"]["y_um"])


def res(name, l):
    return Part(name, "res_array",
                {"num": 1, "dummy": 0, "flavor": "rppd", "length_um": l,
                 "width_um": 0.5}, HERE)


R190, R95, RZP = res("vb_r190", 190.0), res("vb_r95", 95.0), res("vb_rz", 8.0)


def stack_up(x, y, top_layer_m5_pad=False):
    """Via2 + M3 pad + Via3 + M4 pad + Via4, centred on (x, y), from the
    Metal2 track at y up to a Metal5 shape drawn by the caller."""
    h = 0.25
    c.rect(VIA2, x - 0.095, y - 0.095, x + 0.095, y + 0.095)
    c.rect(M3, x - h, y - h, x + h, y + h)
    c.rect(VIA3, x - 0.095, y - 0.095, x + 0.095, y + 0.095)
    c.rect(M4, x - h, y - h, x + h, y + h)
    c.rect(VIA4, x - 0.095, y - 0.095, x + 0.095, y + 0.095)


# --- MNB ------------------------------------------------------------------------
X0 = 0.0
MNB = mos("vb_mnb", "nfet", 2.0, 0.5, 1)
mnb = c.place(MNB, X0 - MNB.bbox["x0"], 0.0)
c.stub_d_up("nb", mnb, 0, Y_T["nb"])
c.stub_g_up("nb", mnb, 0, Y_T["nb"])
xs_t["nb"] += [pc(mnb, 0, "d"), pc(mnb, 0, "g")]
bot("VSS", mnb, 0, "s")
x_left = mnb.bbox()[0]
c.psub_tap(x_left - 2.2, -0.5, "VSS", Y_B["VSS"])
xs_b["VSS"].append(x_left - 2.0)

# --- the two OTAs -----------------------------------------------------------------
N4P = mos("vb_n4", "nfet", 4.0, 0.5, 3)
N10P = mos("vb_n10", "nfet", 10.0, 0.5, 4)
PMP = mos("vb_pm", "pfet", 8.0, 0.5, 2)
POP = mos("vb_po", "pfet", 8.0, 0.5, 4)


def ota(ox, inn, inp, out, k, n_in_link):
    """k = '1'/'2'; nets: inn/inp/out names; tl/a/b are tl<k> a<k> b<k>."""
    tl, a, b = "tl" + k, "a" + k, "b" + k
    n4 = c.place(N4P, ox - N4P.bbox["x0"], 0.0)
    x = n4.bbox()[2]
    xl0 = x + 2.4
    n10 = c.place(N10P, x + MIN_GAP - N10P.bbox["x0"], 0.0)
    x = n10.bbox()[2]
    xtap, xla = x + 1.4, x + 4.2
    pm = c.place(PMP, x + 7.0 - PMP.bbox["x0"], 0.0)
    x = pm.bbox()[2]
    xlb = x + 2.8
    po = c.place(POP, x + MIN_GAP - POP.bbox["x0"], 0.0)
    # N4: u0 MT (d tl), u1/u2 MN5A/B (d out), all s VSS, g nb
    bot("VSS", n4, 0, "s"); bot("VSS", n4, 1, "s"); bot("VSS", n4, 2, "s")
    bot(tl, n4, 0, "d"); bot(out, n4, 1, "d"); bot(out, n4, 2, "d")
    for i in range(3):
        top("nb", n4, i)
    # N10: M1A M2A M2B M1B -- s tl, d a/b/b/a, g inn/inp/inp/inn
    for i in range(4):
        bot(tl, n10, i, "s")
    for i, (d, g) in enumerate([(a, inn), (b, inp), (b, inp), (a, inn)]):
        bot(d, n10, i, "d")
        top(g, n10, i)
    # Pm: MP1 (diode a), MP2 (d b); gates a, s VDD
    bot("VDD", pm, 0, "s"); bot("VDD", pm, 1, "s")
    bot(a, pm, 0, "d"); bot(b, pm, 1, "d")
    top(a, pm, 0); top(a, pm, 1)
    # Po: s VDD, d out, g b
    for i in range(4):
        bot("VDD", po, i, "s"); bot(out, po, i, "d"); top(b, po, i)
    # body ties
    c.psub_tap(xtap, -0.5, "VSS", Y_B["VSS"])
    xs_b["VSS"].append(xtap + 0.3)
    c.well_tie(pm, "VDD", Y_B["VDD"])
    c.well_tie(po, "VDD", Y_B["VDD"])
    xs_b["VDD"] += [pm.bbox()[2] + 0.75, po.bbox()[2] + 0.75]
    # links between bands
    link(a, xla)
    link(b, xlb)
    if n_in_link:
        link(inn, xl0)           # inn == out net
    # RZ: b -- cz, CC: cz (top plate) -- out (bottom plate)
    rz_x = po.bbox()[2] + 3.0
    y_b = Y_T[b]
    rz = c.place(RZP, rz_x, y_b - 0.25)
    xa = rz_x + RZP.ports["R0_A"]["x_um"]
    xb = rz_x + RZP.ports["R0_B"]["x_um"]
    c.via(b, xa, y_b)
    xs_t[b].append(xa)
    cx = xb + 3.5
    cy = y_b - CAP_TOP[1]
    c.place(CAP, cx, cy)
    xz = cx + CAP_TOP[0]
    cz = "cz" + k
    c.via(cz, xb, y_b)
    c.m2(cz, y_b, xb, xz)
    # top plate: Metal5 pad + TopVia1 (TopMetal1 strap is the generator's)
    c.rect(M5, xz - 0.45, y_b - 0.45, xz + 0.45, y_b + 0.45)
    c.rect(TOPVIA1, xz - 0.21, y_b - 0.21, xz + 0.21, y_b + 0.21)
    stack_up(xz, y_b)
    # bottom plate: out track -> Via2 -> M3 run -> Via3 -> M4 -> Via4 -> plate
    xc = cx + 1.5
    ypl = cy + 5.6
    xs_b[out].append(xc)
    h = 0.25
    c.rect(VIA2, xc - 0.095, Y_B[out] - 0.095, xc + 0.095, Y_B[out] + 0.095)
    c.rect(M3, xc - h, Y_B[out] - h, xc + h, ypl + h)
    c.rect(VIA3, xc - 0.095, ypl - 0.095, xc + 0.095, ypl + 0.095)
    c.rect(M4, xc - h, ypl - h, xc + h, ypl + h)
    c.rect(VIA4, xc - 0.095, ypl - 0.095, xc + 0.095, ypl + 0.095)
    return cx + CAP.bbox["x1"]


end1 = ota(mnb.bbox()[2] + 5.0, "vbuf", "VCTRL", "vbuf", "1", True)
end2 = ota(end1 + 5.0, "f", "vref", "VBP", "2", False)

# --- resistor rows ---------------------------------------------------------------
LEFT = ["VDD", "VSS", "vbuf", "VBP"]
RIGHT = ["nb", "vref", "f"]
ANCHOR = {"VDD": ("B", "VDD"), "VSS": ("B", "VSS"), "vbuf": ("T", "vbuf"),
          "VBP": ("B", "VBP"), "nb": ("T", "nb"), "vref": ("T", "vref"),
          "f": ("T", "f")}
ROWS = [("RB", R190, "VDD", "nb"), ("RR1", R95, "VDD", "vref"),
        ("RR2", R95, "VSS", "vref"), ("RIN", R190, "vbuf", "f"),
        ("RF", R190, "VBP", "f")]
XCH = {n: x_left - 6.0 - 0.8 * i for i, n in enumerate(LEFT)}
XR0 = XCH["VDD"] + 3.0
x_r_end = max(XR0 + R190.ports["R0_B"]["x_um"], end2) + 2.5
XCH.update({n: x_r_end + 0.8 * i for i, n in enumerate(RIGHT)})
chan_ys = {n: [] for n in XCH}
for r, (name, part, ln, rn) in enumerate(ROWS):
    oy = Y_ROW0 + ROW_PITCH * r
    yr = oy + part.ports["R0_A"]["y_um"]
    c.place(part, XR0, oy)
    for net, port in ((ln, "R0_A"), (rn, "R0_B")):
        xp = XR0 + part.ports[port]["x_um"]
        c.via(net, xp, yr)
        c.via(net, XCH[net], yr)
        c.m2(net, yr, xp, XCH[net])
        chan_ys[net].append(yr)
for net, (band, key) in ANCHOR.items():
    y0 = (Y_B if band == "B" else Y_T)[key]
    (xs_b if band == "B" else xs_t)[key].append(XCH[net])
    c.via(net, XCH[net], y0)
    ys = chan_ys[net] + [y0]
    c.vrun(net, XCH[net], min(ys), max(ys))

# --- draw the tracks ----------------------------------------------------------------
for n, xs in xs_b.items():
    if xs:
        c.m2(n, Y_B[n], min(xs), max(xs))
for n, xs in xs_t.items():
    if xs:
        c.m2(n, Y_T[n], min(xs), max(xs))

# --- pins ------------------------------------------------------------------------------
c.label("VDD", min(xs_b["VDD"]), Y_B["VDD"])
c.label("VSS", min(xs_b["VSS"]), Y_B["VSS"])
c.label("VCTRL", xs_t["VCTRL"][0], Y_T["VCTRL"])
c.label("VBP", min(xs_b["VBP"]), Y_B["VBP"])

c.write(OUT)
write_flat_reference(HERE, "vbp_gen", "design/netlist/vbp_gen.spice")
print("wrote", OUT)
