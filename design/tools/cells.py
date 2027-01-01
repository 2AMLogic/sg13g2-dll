"""Cell definitions for design/ (PFD, charge pump, bias, loop filter, false-lock
supervisor, lock detector, dll_top).

Every device is `sg13_lv_*` (1.2 V thin oxide, spec/decisions/0007). Topology of
the PFD and charge pump is the one adopted from `2AMLogic/sg13g2-pll` @
83e59fe81db0b09dbefcff35a55965bea0c2a76f (spec/decisions/0006); the cells are
redrawn, not copied, and the PFD reset polarity differs (see
spec/decisions/0008-false-lock-argument.md, "PFD redraw").

Sizes are first-pass. Rendering: design/tools/mksch.py.
"""

from mksch import Cell

L = "0.13u"  # minimum lv channel length (model valid L >= 0.13 um, W >= 0.15 um)

CELLS = []


def add(cell):
    CELLS.append(cell)
    return cell


def logic_ports(ins, outs):
    p = " ".join(f"{n}:i:l" for n in ins) + " " + " ".join(f"{n}:o:r" for n in outs)
    return p + " VDD:io:t VSS:io:b"


# ---------------------------------------------------------------- leaf logic --
c = add(Cell("inv_lv", logic_ports(["A"], ["Y"]), "unit static CMOS inverter, sg13_lv"))
c.mos("MP", "p", "1u", L, D="Y", G="A", S="VDD", B="VDD")
c.mos("MN", "n", "0.5u", L, D="Y", G="A", S="VSS", B="VSS")

c = add(Cell("inv2x_lv", logic_ports(["A"], ["Y"]), "2x inverter, sg13_lv"))
c.mos("MP", "p", "2u", L, D="Y", G="A", S="VDD", B="VDD")
c.mos("MN", "n", "1u", L, D="Y", G="A", S="VSS", B="VSS")

c = add(Cell("nand2_lv", logic_ports(["A1", "A2"], ["Y"]), "2-input NAND, sg13_lv"))
c.mos("MP1", "p", "1u", L, D="Y", G="A1", S="VDD", B="VDD")
c.mos("MP2", "p", "1u", L, D="Y", G="A2", S="VDD", B="VDD")
c.mos("MN1", "n", "1u", L, D="Y", G="A1", S="mid", B="VSS")
c.mos("MN2", "n", "1u", L, D="mid", G="A2", S="VSS", B="VSS")

# PFD-local reset-path cells (issue #113): wider than the shared leaves above so
# the shared `inv_lv`/`nand2_lv`/`inv2x_lv` definitions (and the committed cp,
# supervisor and lock_detector results that cite them) stay untouched.
c = add(Cell("inv4x_lv", logic_ports(["A"], ["Y"]), "4x inverter, sg13_lv (PFD reset path, issue #113)"))
c.mos("MP", "p", "4u", L, D="Y", G="A", S="VDD", B="VDD")
c.mos("MN", "n", "2u", L, D="Y", G="A", S="VSS", B="VSS")

c = add(Cell("nand2x_lv", logic_ports(["A1", "A2"], ["Y"]), "2x 2-input NAND, sg13_lv (PFD reset path, issue #113)"))
c.mos("MP1", "p", "2u", L, D="Y", G="A1", S="VDD", B="VDD")
c.mos("MP2", "p", "2u", L, D="Y", G="A2", S="VDD", B="VDD")
c.mos("MN1", "n", "2u", L, D="Y", G="A1", S="mid", B="VSS")
c.mos("MN2", "n", "2u", L, D="mid", G="A2", S="VSS", B="VSS")

# ------------------------------------------------------------------------ PFD --
c = add(Cell("edgedet", logic_ports(["X"], ["OUT"]),
             "rising-edge pulse generator: X AND NOT(X delayed by 3 inverters, 0.16u channels for the issue #136 window)"))
c.mos("MPD1", "p", "1u", "0.16u", D="d1", G="X", S="VDD", B="VDD")
c.mos("MND1", "n", "0.5u", "0.16u", D="d1", G="X", S="VSS", B="VSS")
c.mos("MPD2", "p", "1u", "0.16u", D="d2", G="d1", S="VDD", B="VDD")
c.mos("MND2", "n", "0.5u", "0.16u", D="d2", G="d1", S="VSS", B="VSS")
c.mos("MPD3", "p", "1u", "0.16u", D="d3", G="d2", S="VDD", B="VDD")
c.mos("MND3", "n", "0.5u", "0.16u", D="d3", G="d2", S="VSS", B="VSS")
c.sub("XN1", "nand2_lv", A1="X", A2="d3", Y="ntmp", VDD="VDD", VSS="VSS")
c.sub("XOUT", "inv_lv", A="ntmp", Y="OUT", VDD="VDD", VSS="VSS")

c = add(Cell("srlatch", logic_ports(["S", "R"], ["Q", "QB"]),
             "set/reset latch from two NAND2 with inverted inputs (S, R active high)"))
c.sub("XIS", "inv_lv", A="S", Y="SB", VDD="VDD", VSS="VSS")
c.sub("XIR", "inv_lv", A="R", Y="RB", VDD="VDD", VSS="VSS")
c.sub("XNQ", "nand2_lv", A1="SB", A2="QB", Y="Q", VDD="VDD", VSS="VSS")
c.sub("XNQB", "nand2_lv", A1="RB", A2="Q", Y="QB", VDD="VDD", VSS="VSS")

# Issue #140 candidate (spec/decisions/0015): the device-level 4u NAND2 latch
# core (cross-coupled pairs, XIS inv2x_lv, XIR inv4x_lv) with the lane output
# moved behind a driver, so the bench load stops sitting on the storage node.
# Q is the buffered output (inv4x of the internal complement, sized for the
# 4 fF bench load), QB is that lightly loaded internal complement, and QN exposes
# the internal storage node the reset NAND taps, so the driver delay does not
# re-enter the reset path. Instantiated by design/pfd.sch since 0015 was ratified
# and the rewire landed (issue #151).
c = add(Cell("srlatch_buf", logic_ports(["S", "R"], ["Q", "QB", "QN"]),
             "set/reset latch, cross-coupled device-level NAND2 (4u) with inverted inputs (S, R active high; XIS inv2x_lv, XIR inv4x_lv), buffered lane output (spec/decisions/0015, issue #140; wired into the PFD by issue #151): Q = inv4x(QB) sized for the bench load, QB is the lightly loaded internal complement and QN the internal storage node tapped by the reset NAND so the driver stays out of the reset path"))
c.sub("XIS", "inv2x_lv", A="S", Y="SB", VDD="VDD", VSS="VSS")
c.sub("XIR", "inv4x_lv", A="R", Y="RB", VDD="VDD", VSS="VSS")
c.mos("MPQ1", "p", "4u", L, D="QN", G="SB", S="VDD", B="VDD")
c.mos("MPQ2", "p", "4u", L, D="QN", G="QB", S="VDD", B="VDD")
c.mos("MNQ1", "n", "4u", L, D="QN", G="SB", S="midq", B="VSS")
c.mos("MNQ2", "n", "4u", L, D="midq", G="QB", S="VSS", B="VSS")
c.mos("MPB1", "p", "4u", L, D="QB", G="RB", S="VDD", B="VDD")
c.mos("MPB2", "p", "4u", L, D="QB", G="QN", S="VDD", B="VDD")
c.mos("MNB1", "n", "4u", L, D="QB", G="RB", S="midb", B="VSS")
c.mos("MNB2", "n", "4u", L, D="midb", G="QN", S="VSS", B="VSS")
c.sub("XOQ", "inv4x_lv", A="QB", Y="Q", VDD="VDD", VSS="VSS")

c = add(Cell("pfd", "REF:i:l FB:i:l UP:o:r DN:o:r VDD:io:t VSS:io:b",
             "tri-state PFD: 2x edgedet + 2x srlatch_buf, reset = AND(QN_up,QN_dn) delayed by NAND + 1 inverter (issue #113); latch lane outputs buffered and the reset NAND re-tapped onto the QN storage nodes per spec/decisions/0015 (issue #151)"))
c.sub("XED_UP", "edgedet", X="REF", OUT="set_up", VDD="VDD", VSS="VSS")
c.sub("XED_DN", "edgedet", X="FB", OUT="set_dn", VDD="VDD", VSS="VSS")
c.sub("XLU", "srlatch_buf", S="set_up", R="reset", Q="UP", QB="up_qb", QN="up_qn", VDD="VDD", VSS="VSS")
c.sub("XLD", "srlatch_buf", S="set_dn", R="reset", Q="DN", QB="dn_qb", QN="dn_qn", VDD="VDD", VSS="VSS")
c.sub("XNR", "nand2x_lv", A1="up_qn", A2="dn_qn", Y="reset_n0", VDD="VDD", VSS="VSS")
c.sub("XR1", "inv4x_lv", A="reset_n0", Y="reset", VDD="VDD", VSS="VSS")

# ------------------------------------------------------------- charge pump --
c = add(Cell("cp_leg_p", "IBP:i:l ICP:i:l UP:i:l UPB:i:l VOUT:o:r VDUMP:o:r VDD:io:t",
             "PMOS current-steering leg: mirror + cascode, switch to VOUT (UPB low) or VDUMP"))
c.mos("M1", "p", "6u", "0.5u", D="tail", G="IBP", S="VDD", B="VDD")
c.mos("M2", "p", "6u", "0.5u", D="sw", G="ICP", S="tail", B="VDD")
c.mos("XSWO", "p", "3u", L, D="VOUT", G="UPB", S="sw", B="VDD")
c.mos("XSWD", "p", "3u", L, D="VDUMP", G="UP", S="sw", B="VDD")

c = add(Cell("cp_leg_n", "IBN:i:l ICN:i:l DN:i:l DNB:i:l VOUT:o:r VDUMP:o:r VSS:io:b",
             "NMOS current-steering leg: mirror + cascode, switch to VOUT (DN high) or VDUMP"))
c.mos("M1", "n", "2u", "0.5u", D="tail", G="IBN", S="VSS", B="VSS")
c.mos("M2", "n", "2u", "0.5u", D="sw", G="ICN", S="tail", B="VSS")
c.mos("XSWO", "n", "1u", L, D="VOUT", G="DN", S="sw", B="VSS")
c.mos("XSWD", "n", "1u", L, D="VDUMP", G="DNB", S="sw", B="VSS")

c = add(Cell("cp_dumpbuf", "VOUT:i:l IBIAS:i:l IBIASP:i:l VDUMP:o:r VDD:io:t VSS:io:b",
             "unity-gain dump buffer: NMOS-input and PMOS-input 5-transistor OTAs in parallel on one output (complementary input range), VDUMP fed back to both inverting inputs (issue #62)"))
c.mos("MNT", "n", "2u", "0.5u", D="tn", G="IBIAS", S="VSS", B="VSS")
c.mos("MNA", "n", "8u", "0.5u", D="da", G="VOUT", S="tn", B="VSS")
c.mos("MNB", "n", "8u", "0.5u", D="VDUMP", G="VDUMP", S="tn", B="VSS")
c.mos("MPA", "p", "6u", "1u", D="da", G="da", S="VDD", B="VDD")
c.mos("MPB", "p", "6u", "1u", D="VDUMP", G="da", S="VDD", B="VDD")
c.mos("MPT", "p", "6u", "0.5u", D="tp", G="IBIASP", S="VDD", B="VDD")
c.mos("MQA", "p", "16u", "0.5u", D="dp", G="VOUT", S="tp", B="VDD")
c.mos("MQB", "p", "16u", "0.5u", D="VDUMP", G="VDUMP", S="tp", B="VDD")
c.mos("MRA", "n", "2u", "1u", D="dp", G="dp", S="VSS", B="VSS")
c.mos("MRB", "n", "2u", "1u", D="VDUMP", G="dp", S="VSS", B="VSS")
c.mos("MCN", "n", "4u", "4u", D="VSS", G="VDUMP", S="VSS", B="VSS")
c.mos("MCP", "p", "4u", "4u", D="VDD", G="VDUMP", S="VDD", B="VDD")

c = add(Cell("cp", "UP:i:l DN:i:l IBP:i:l ICP:i:l IBN:i:l ICN:i:l VOUT:o:r VDD:io:t VSS:io:b",
             "cascoded current-steering charge pump (bias pins external, see cp_bias)"))
c.sub("XIUP", "inv_lv", A="UP", Y="UPB", VDD="VDD", VSS="VSS")
c.sub("XIDN", "inv_lv", A="DN", Y="DNB", VDD="VDD", VSS="VSS")
c.sub("XLEGP", "cp_leg_p", IBP="IBP", ICP="ICP", UP="UP", UPB="UPB", VOUT="VOUT", VDUMP="VDUMP", VDD="VDD")
c.sub("XLEGN", "cp_leg_n", IBN="IBN", ICN="ICN", DN="DN", DNB="DNB", VOUT="VOUT", VDUMP="VDUMP", VSS="VSS")
c.sub("XBUF", "cp_dumpbuf", VOUT="VOUT", IBIAS="IBN", IBIASP="IBP", VDUMP="VDUMP", VDD="VDD", VSS="VSS")

c = add(Cell("cp_bias", "IBP:o:r ICP:o:r IBN:o:r ICN:o:r VDD:io:t VSS:io:b",
             "charge-pump bias: one long-channel PMOS sets Iref, diode stacks give mirror and cascode gates"))
c.mos("MR", "p", "2.2u", "4u", D="ICN", G="VSS", S="VDD", B="VDD")
c.mos("MN3", "n", "2u", "0.5u", D="ICN", G="ICN", S="IBN", B="VSS")
c.mos("MN0", "n", "2u", "0.5u", D="IBN", G="IBN", S="VSS", B="VSS")
c.mos("MP0", "p", "6u", "0.5u", D="IBP", G="IBP", S="VDD", B="VDD")
c.mos("MP3", "p", "6u", "0.5u", D="ICP", G="ICP", S="IBP", B="VDD")
c.mos("MN4", "n", "2u", "0.5u", D="ICP", G="IBN", S="VSS", B="VSS")

# -------------------------------------------------------------- loop filter --
c = add(Cell("loop_filter", "VCTRL:io:t VSS:io:b",
             "first-order loop filter: one MIM capacitor from VCTRL to VSS (decision 0006)"))
c.cap("C1", "26u", "26u", "VCTRL", "VSS")

# ------------------------------------------------------- delay-line PMOS bias --
# Issue #356, spec/decisions/0021-delay-line-pmos-head-bias.md: the cell that
# turns VCTRL into the delay line's PMOS-head bias, VBP = VDD - VCTRL (the
# relation every sizing record of decision 0020 used with an ideal source).
# No single device is wider than 10 um (the PDK model's validity limit, see
# decision 0020's note on the head PMOS); wider devices are parallel instances.
c = add(Cell("vbp_ota", "INP:i:l INN:i:l NB:i:l OUT:o:r VDD:io:t VSS:io:b",
             "two-stage Miller op-amp for vbp_gen: NMOS pair with PMOS mirror load, PMOS common-source second stage with an NMOS sink, tail and sink mirrored from NB"))
c.mos("MT", "n", "4u", "0.5u", D="tl", G="NB", S="VSS", B="VSS")
for k in "AB":
    c.mos(f"M1{k}", "n", "10u", "0.5u", D="a", G="INN", S="tl", B="VSS")
    c.mos(f"M2{k}", "n", "10u", "0.5u", D="b", G="INP", S="tl", B="VSS")
c.mos("MP1", "p", "8u", "0.5u", D="a", G="a", S="VDD", B="VDD")
c.mos("MP2", "p", "8u", "0.5u", D="b", G="a", S="VDD", B="VDD")
for k in "AB":
    c.mos(f"MN5{k}", "n", "4u", "0.5u", D="OUT", G="NB", S="VSS", B="VSS")
for k in "ABCD":
    c.mos(f"MP5{k}", "p", "8u", "0.5u", D="OUT", G="b", S="VDD", B="VDD")
c.res("RZ", "0.5u", "8u", "b", "cz")
c.cap("CC", "10u", "10u", "cz", "OUT")

c = add(Cell("vbp_gen", "VCTRL:i:l VBP:o:r VDD:io:t VSS:io:b",
             "VBP = VDD - VCTRL: unity buffer (gate-only load on VCTRL) into an inverting amplifier of two equal rppd resistors about VDD/2"))
c.res("RB", "0.5u", "190u", "VDD", "nb")
c.mos("MNB", "n", "2u", "0.5u", D="nb", G="nb", S="VSS", B="VSS")
c.res("RR1", "0.5u", "95u", "VDD", "vref")
c.res("RR2", "0.5u", "95u", "vref", "VSS")
c.sub("XAB", "vbp_ota", INP="VCTRL", INN="vbuf", NB="nb", OUT="vbuf", VDD="VDD", VSS="VSS")
c.sub("XAI", "vbp_ota", INP="vref", INN="f", NB="nb", OUT="VBP", VDD="VDD", VSS="VSS")
c.res("RIN", "0.5u", "190u", "vbuf", "f")
c.res("RF", "0.5u", "190u", "f", "VBP")


# ----------------------------------------------------- false-lock supervisor --
# Requirements: spec/decisions/0005 parts 1 and 3, 0008 "Start-up requirement".
# Design choices (time-out, thresholds, sizes) are in design/NOTES.md; none is a
# spec row.
c = add(Cell("nand3_lv", logic_ports(["A1", "A2", "A3"], ["Y"]), "3-input NAND, sg13_lv"))
c.mos("MP1", "p", "1u", L, D="Y", G="A1", S="VDD", B="VDD")
c.mos("MP2", "p", "1u", L, D="Y", G="A2", S="VDD", B="VDD")
c.mos("MP3", "p", "1u", L, D="Y", G="A3", S="VDD", B="VDD")
c.mos("MN1", "n", "1.5u", L, D="Y", G="A1", S="m1", B="VSS")
c.mos("MN2", "n", "1.5u", L, D="m1", G="A2", S="m2", B="VSS")
c.mos("MN3", "n", "1.5u", L, D="m2", G="A3", S="VSS", B="VSS")

c = add(Cell("dffr_lv", "D:i:l CK:i:l CLRB:i:l Q:o:r QB:o:r VDD:io:t VSS:io:b",
             "rising-edge D flip-flop, NAND master-slave, active-low asynchronous clear of both latches (Q=0 while CLRB low; releasing it with CK high does not clock)"))
c.sub("XIC", "inv_lv", A="CK", Y="ckb", VDD="VDD", VSS="VSS")
c.sub("XID", "inv_lv", A="D", Y="dn", VDD="VDD", VSS="VSS")
c.sub("XSM", "nand3_lv", A1="D", A2="ckb", A3="CLRB", Y="sm", VDD="VDD", VSS="VSS")
c.sub("XRM", "nand2_lv", A1="dn", A2="ckb", Y="rm", VDD="VDD", VSS="VSS")
c.sub("XQM", "nand2_lv", A1="sm", A2="qmb", Y="qm", VDD="VDD", VSS="VSS")
c.sub("XQMB", "nand3_lv", A1="rm", A2="qm", A3="CLRB", Y="qmb", VDD="VDD", VSS="VSS")
c.sub("XSS", "nand3_lv", A1="qm", A2="CK", A3="CLRB", Y="ss", VDD="VDD", VSS="VSS")
c.sub("XRS", "nand2_lv", A1="qmb", A2="CK", Y="rs", VDD="VDD", VSS="VSS")
c.sub("XQ", "nand2_lv", A1="ss", A2="QB", Y="Q", VDD="VDD", VSS="VSS")
c.sub("XQB", "nand3_lv", A1="rs", A2="Q", A3="CLRB", Y="QB", VDD="VDD", VSS="VSS")

# Issue #195 candidate (spec/decisions/0018): the 2x 3-input NAND beside the
# issue #113 2x family, for the win_det TAPH sampler's local `dffr_fast` master
# loop only. The shared `nand3_lv` definition (and the committed counter,
# refmask and lock-detector results that cite it) stays untouched.
c = add(Cell("nand3x_lv", logic_ports(["A1", "A2", "A3"], ["Y"]),
             "2x 3-input NAND, sg13_lv (win_det TAPH sampler, issue #195)"))
c.mos("MP1", "p", "2u", L, D="Y", G="A1", S="VDD", B="VDD")
c.mos("MP2", "p", "2u", L, D="Y", G="A2", S="VDD", B="VDD")
c.mos("MP3", "p", "2u", L, D="Y", G="A3", S="VDD", B="VDD")
c.mos("MN1", "n", "3u", L, D="Y", G="A1", S="m1", B="VSS")
c.mos("MN2", "n", "3u", L, D="m1", G="A2", S="m2", B="VSS")
c.mos("MN3", "n", "3u", L, D="m2", G="A3", S="VSS", B="VSS")

# Issue #195 (spec/decisions/0018): the win_det-local fast sampler variant of
# dffr_lv, instantiated only as win_det.XBUP (TAPH sampled by REF). Same
# topology, ports and cell edges as dffr_lv; the D=0 (TAPH-fall) master path
# D -> XID -> XRM -> XQMB -> XQM (+ loop regen) is the path that lost the
# setup race at ss (needs > 100 ps lead where the d=0.8 T no-fault phase
# provides exactly 100 ps, sim/supervisor-smoke/results/20261121T004400Z-setup),
# so exactly its stages are scaled: XID inv_lv -> inv2x_lv, XRM/XQM nand2_lv ->
# nand2x_lv, XQMB nand3_lv -> nand3x_lv. XIC and XSM keep the shared sizes.
# When ckb is low, the series devices in XSM and XRM cut D off. The
# slave clock passes through one inv_lv pair (XD1/XD2 -> ckd) to delay
# slave enable on REF rise. XBUP and XAUP share that nominal REF edge.
# Each XIC drives its own ckb, with a wider XRM input in XBUP, so their
# physical master cut-off times can differ. DR-0018 gives the final-cell
# setup and excursion results. Every other dffr_lv consumer keeps the
# characterized shared cell.
c = add(Cell("dffr_fast", "D:i:l CK:i:l CLRB:i:l Q:o:r QB:o:r VDD:io:t VSS:io:b",
             "rising-edge D flip-flop, win_det-local fast variant of dffr_lv (spec/decisions/0018, issue #195): same topology and cell edges, D-path and master-loop gates scaled 2x (XID inv2x, XRM/XQM nand2x, XQMB nand3x) and slave clock delayed through an inv_lv pair (ckd); XIC, XSM and the slave gates keep dffr_lv's sizes"))
c.sub("XIC", "inv_lv", A="CK", Y="ckb", VDD="VDD", VSS="VSS")
c.sub("XID", "inv2x_lv", A="D", Y="dn", VDD="VDD", VSS="VSS")
c.sub("XSM", "nand3_lv", A1="D", A2="ckb", A3="CLRB", Y="sm", VDD="VDD", VSS="VSS")
c.sub("XRM", "nand2x_lv", A1="dn", A2="ckb", Y="rm", VDD="VDD", VSS="VSS")
c.sub("XQM", "nand2x_lv", A1="sm", A2="qmb", Y="qm", VDD="VDD", VSS="VSS")
c.sub("XQMB", "nand3x_lv", A1="rm", A2="qm", A3="CLRB", Y="qmb", VDD="VDD", VSS="VSS")
c.sub("XD1", "inv_lv", A="CK", Y="ckd1", VDD="VDD", VSS="VSS")
c.sub("XD2", "inv_lv", A="ckd1", Y="ckd", VDD="VDD", VSS="VSS")
c.sub("XSS", "nand3_lv", A1="qm", A2="ckd", A3="CLRB", Y="ss", VDD="VDD", VSS="VSS")
c.sub("XRS", "nand2_lv", A1="qmb", A2="ckd", Y="rs", VDD="VDD", VSS="VSS")
c.sub("XQ", "nand2_lv", A1="ss", A2="QB", Y="Q", VDD="VDD", VSS="VSS")
c.sub("XQB", "nand3_lv", A1="rs", A2="Q", A3="CLRB", Y="QB", VDD="VDD", VSS="VSS")

# Half-period window detector (0005 part 3). Three samples of the two taps:
#   a_up = TAPN at REF rise, a_dn = TAPN at REF fall, b_up = TAPH at REF rise.
# OVER = b_up & a_up & ~a_dn, true for d in (1.5 T, 2 T) (mod 2 T).
c = add(Cell("win_det", "REF:i:l TAPN:i:l TAPH:i:l OVER:o:r VDD:io:t VSS:io:b",
             "half-period window detector: OVER when tap N falls in the late half and tap N/2 has wrapped; b_up sampled by the issue #195 dffr_fast on REF delayed by an inv_lv pair (issue #511), a_up/a_dn keep dffr_lv"))
c.sub("XIREF", "inv_lv", A="REF", Y="refb", VDD="VDD", VSS="VSS")
c.sub("XAUP", "dffr_lv", D="TAPN", CK="REF", CLRB="VDD", Q="a_up", QB="a_up_n", VDD="VDD", VSS="VSS")
c.sub("XADN", "dffr_lv", D="TAPN", CK="refb", CLRB="VDD", Q="a_dn", QB="a_dn_n", VDD="VDD", VSS="VSS")
# Issue #511 (spec/decisions/0032): the TAPH sample is taken one inv_lv pair
# after the REF rise, which buys falling-TAPH setup lead at the pin. Only XBUP
# uses the delayed clock; the two TAPN samplers stay on REF.
c.sub("XCK1", "inv_lv", A="REF", Y="refd_n", VDD="VDD", VSS="VSS")
c.sub("XCK2", "inv_lv", A="refd_n", Y="refd", VDD="VDD", VSS="VSS")
c.sub("XBUP", "dffr_fast", D="TAPH", CK="refd", CLRB="VDD", Q="b_up", QB="b_up_n", VDD="VDD", VSS="VSS")
c.sub("XNO", "nand3_lv", A1="b_up", A2="a_up", A3="a_dn_n", Y="over_n", VDD="VDD", VSS="VSS")
c.sub("XIO", "inv_lv", A="over_n", Y="OVER", VDD="VDD", VSS="VSS")

# Rail proximity: resistor ladder VDD - 1u - REFH - 22u - REFL - 1u - VSS (REFH =
# 23/24 VDD, REFL = 1/24 VDD: 50 mV at 1.2 V), NMOS-input OTA for the high rail,
# PMOS-input OTA for the low rail, each followed by two inverters.
c = add(Cell("rail_cmp", "VCTRL:i:l NHI:o:r NLO:o:r NEAR:o:r VDD:io:t VSS:io:b",
             "VCTRL within ~50 mV of VDD (NHI) or VSS (NLO); NEAR = NHI or NLO"))
c.res("RA", "0.5u", "8u", "VDD", "refh")
for i in range(22):
    c.res(f"RB{i + 1}", "0.5u", "8u", "refh" if i == 0 else f"lad{i}", "refl" if i == 21 else f"lad{i + 1}")
c.res("RC", "0.5u", "8u", "refl", "VSS")
# Both inputs are level-shifted away from the rail by matched source followers so
# the pair keeps headroom (a pair fed directly at VDD - 50 mV sits in triode).
# NMOS-input pair: M1 (gate VCTRL) on the mirror diode, M2 (gate REFH) on the output
c.mos("MFH1", "n", "2u", "1u", D="VDD", G="VCTRL", S="vsh", B="VSS")
c.mos("MFH2", "n", "2u", "1u", D="VDD", G="refh", S="rsh", B="VSS")
c.mos("MSH1", "n", "0.5u", "1u", D="vsh", G="VDD", S="VSS", B="VSS")
c.mos("MSH2", "n", "0.5u", "1u", D="rsh", G="VDD", S="VSS", B="VSS")
c.mos("MTH", "n", "0.5u", "1u", D="tlh", G="VDD", S="VSS", B="VSS")
c.mos("MH1", "n", "4u", "1u", D="dh", G="vsh", S="tlh", B="VSS")
c.mos("MH2", "n", "4u", "1u", D="oh", G="rsh", S="tlh", B="VSS")
c.mos("MLH1", "p", "2u", "1u", D="dh", G="dh", S="VDD", B="VDD")
c.mos("MLH2", "p", "2u", "1u", D="oh", G="dh", S="VDD", B="VDD")
c.sub("XH1", "inv_lv", A="oh", Y="ohb", VDD="VDD", VSS="VSS")
c.sub("XH2", "inv_lv", A="ohb", Y="NHI", VDD="VDD", VSS="VSS")
# PMOS-input pair: M1 (gate REFL) on the mirror diode, M2 (gate VCTRL) on the output
c.mos("MFL1", "p", "8u", L, D="VSS", G="VCTRL", S="vsl", B="VDD")
c.mos("MFL2", "p", "8u", L, D="VSS", G="refl", S="rsl", B="VDD")
c.mos("MSL1", "p", "1.5u", "1u", D="vsl", G="VSS", S="VDD", B="VDD")
c.mos("MSL2", "p", "1.5u", "1u", D="rsl", G="VSS", S="VDD", B="VDD")
c.mos("MTL", "p", "1.5u", "1u", D="tll", G="VSS", S="VDD", B="VDD")
c.mos("MPL1", "p", "4u", "0.5u", D="dl", G="rsl", S="tll", B="VDD")
c.mos("MPL2", "p", "4u", "0.5u", D="ol", G="vsl", S="tll", B="VDD")
c.mos("MLL1", "n", "1u", "0.5u", D="dl", G="dl", S="VSS", B="VSS")
c.mos("MLL2", "n", "1u", "0.5u", D="ol", G="dl", S="VSS", B="VSS")
c.sub("XL1", "inv_lv", A="ol", Y="olb", VDD="VDD", VSS="VSS")
c.sub("XL2", "inv_lv", A="olb", Y="NLO", VDD="VDD", VSS="VSS")
c.sub("XNH", "inv_lv", A="NHI", Y="nhi_n", VDD="VDD", VSS="VSS")
c.sub("XNL", "inv_lv", A="NLO", Y="nlo_n", VDD="VDD", VSS="VSS")
c.sub("XNE", "nand2_lv", A1="nhi_n", A2="nlo_n", Y="NEAR", VDD="VDD", VSS="VSS")

# 5-stage ripple counter of REF rising edges while NEAR; TO rises at the 16th.
c = add(Cell("timeout_cnt", "REF:i:l NEAR:i:l TO:o:r VDD:io:t VSS:io:b",
             "5-bit ripple counter of REF rises, cleared while NEAR is low; TO = bit 5 (16 REF cycles)"))
for i in range(1, 6):
    ck = "REF" if i == 1 else f"qb{i - 1}"
    q = "TO" if i == 5 else f"q{i}"
    c.sub(f"XC{i}", "dffr_lv", D=f"qb{i}", CK=ck, CLRB="NEAR", Q=q, QB=f"qb{i}", VDD="VDD", VSS="VSS")

# 0008: REF is enabled into the PFD by a flip-flop clocked on the falling REF edge,
# cleared by every supervisor reset.
c = add(Cell("refmask", "REF:i:l RSTB:i:l REFM:o:r VDD:io:t VSS:io:b",
             "masks REF until the first falling REF edge after RSTB goes high"))
c.sub("XIR", "inv_lv", A="REF", Y="refb", VDD="VDD", VSS="VSS")
c.sub("XEN", "dffr_lv", D="VDD", CK="refb", CLRB="RSTB", Q="en", QB="en_n", VDD="VDD", VSS="VSS")
c.sub("XAN", "nand2_lv", A1="REF", A2="en", Y="refm_n", VDD="VDD", VSS="VSS")
c.sub("XAI", "inv_lv", A="refm_n", Y="REFM", VDD="VDD", VSS="VSS")

c = add(Cell("supervisor",
             "REF:i:l TAPN:i:l TAPH:i:l EN:i:l VCTRL:io:l REFM:o:r RST:o:r VDD:io:t VSS:io:b",
             "false-lock supervisor: reset VCTRL high on EN low / over-delay / rail time-out, mask first REF edge after release"))
c.sub("XWIN", "win_det", REF="REF", TAPN="TAPN", TAPH="TAPH", OVER="over", VDD="VDD", VSS="VSS")
c.sub("XRAIL", "rail_cmp", VCTRL="VCTRL", NHI="nhi", NLO="nlo", NEAR="near", VDD="VDD", VSS="VSS")
c.sub("XCN", "nand2_lv", A1="near", A2="RSTB", Y="cnt_clr_n", VDD="VDD", VSS="VSS")
c.sub("XCI", "inv_lv", A="cnt_clr_n", Y="cnt_en", VDD="VDD", VSS="VSS")
c.sub("XCNT", "timeout_cnt", REF="REF", NEAR="cnt_en", TO="to", VDD="VDD", VSS="VSS")
c.sub("XET", "edgedet", X="to", OUT="pt", VDD="VDD", VSS="VSS")
c.sub("XIPO", "inv_lv", A="over", Y="over_n", VDD="VDD", VSS="VSS")
c.sub("XIPT", "inv_lv", A="pt", Y="pt_n", VDD="VDD", VSS="VSS")
c.sub("XSET", "nand3_lv", A1="over_n", A2="pt_n", A3="EN", Y="set", VDD="VDD", VSS="VSS")
c.sub("XISB", "inv_lv", A="set", Y="set_n", VDD="VDD", VSS="VSS")
c.sub("XRN", "nand2_lv", A1="nhi", A2="set_n", Y="clr_n", VDD="VDD", VSS="VSS")
c.sub("XRI", "inv_lv", A="clr_n", Y="clr", VDD="VDD", VSS="VSS")
c.sub("XLAT", "srlatch", S="set", R="clr", Q="RST", QB="RSTB", VDD="VDD", VSS="VSS")
c.mos("MRST", "p", "20u", L, D="VCTRL", G="RSTB", S="VDD", B="VDD")
c.sub("XMSK", "refmask", REF="REF", RSTB="RSTB", REFM="REFM", VDD="VDD", VSS="VSS")

# ------------------------------------------------------------ lock detector --
# Requirement: spec row 12 (LOCK lags the Locked predicate by <= 128 input cycles in
# both directions; senses the delay error AND the 5 mV VCTRL criterion). Issue #54.
# Built against the draft (proposed) spec. Every number the row does not fix is a
# design choice listed in design/NOTES.md "Lock detector".
#
# vmov_cmp: VCTRL movement sensor (issues #539 and #542, spec/decisions/0031 and
# 0034). Two matched NMOS source followers copy VCTRL, each with two equal rppd
# resistors (RT, RB) between the follower source and its cascoded current sink.
# Copy A is used at its taps above and below the middle (vsah, vsal = middle
# +- I x R). Copy B's middle tap goes through an R-C low-pass (R 5 x 4.2 kohm
# rppd, C 34 um x 34 um MIM, tau of a few tens of ns). Two balanced OTAs and
# their readers compare the filtered copy with vsah and vsal, so STILL is high
# while the filtered copy lies between them. Each reader is followed by a stage
# that trips where the reader's two branches see equal voltages, so equal OTA
# inputs are the trip point and the threshold on the filter lag (vsa - vsb) is
# the resistor drop I x R. The archived threshold sweep is in
# sim/lock-detector-smoke/ (the #542 records). A slow ramp appears at the filter
# as slope x tau, a fast step as its full size (decaying with tau).
c = add(Cell("vmov_cmp", "VCTRL:i:l STILL:o:r VDD:io:t VSS:io:b",
             "VCTRL movement sensor: STILL = 1 while lowpass(copy) lies within +-I*R of the direct copy"))
for leg, mid, hi, lo in (("A", "vsa", "vsah", "vsal"), ("B", "vsb0", "vsbh", "vsbl")):
    c.mos(f"MF{leg}", "n", "8u", "1u", D="VDD", G="VCTRL", S=hi, B="VSS")
    c.res(f"RT{leg}", "1u", "1u", hi, mid)
    c.res(f"RB{leg}", "1u", "1u", mid, lo)
    # Cascoded sink (issue #542): MC holds MS's drain near I x RC whatever VCTRL
    # is, so the sink current, and with it the I x R threshold, stops following
    # VCTRL through MS's output conductance.
    c.mos(f"MS{leg}", "n", "8u", "2u", D=f"x{leg.lower()}", G="nbias", S="VSS", B="VSS")
    c.mos(f"MC{leg}", "n", "8u", "0.5u", D=lo, G="nc", S=f"x{leg.lower()}", B="VSS")
# Sink bias, referenced to an NMOS Vgs so the threshold does not follow the
# supply: MK1 holds its gate voltage across RS (MK2's source resistor), MK2's
# drain current is that voltage over RS, and MKP1/MKP2 mirror it into the
# reference leg MBD/MBC that biases the two sinks. MK1's drain load RK runs from
# VDD, so the loop has no zero-current state.
# The reference leg is a self-biased cascode: the mirrored current flows through
# RC into MBC's drain, which is the mirror gate line nbias; the top of RC is the
# cascode gate line nc. MBD's drain therefore rests about I x RC above ground
# (less the small Vgs difference between MBC and MBD), and the sinks copy it.
for name, n, start, end, length in (("RK", 6, "VDD", "kg", "16u"), ("RS", 6, "ks", "VSS", "10.2u")):
    node = start
    for i in range(1, n + 1):
        nxt = end if i == n else f"{name.lower()}{i}"
        c.res(f"{name}{i}", "0.5u", length, node, nxt)
        node = nxt
c.mos("MK1", "n", "8u", "2u", D="kg", G="ks", S="VSS", B="VSS")
c.mos("MK2", "n", "8u", "2u", D="kp", G="kg", S="ks", B="VSS")
c.mos("MKP1", "p", "8u", "2u", D="kp", G="kp", S="VDD", B="VDD")
c.mos("MKP2", "p", "8u", "2u", D="nc", G="kp", S="VDD", B="VDD")
c.res("RC", "0.5u", "15u", "nc", "nbias")
c.mos("MBC", "n", "8u", "0.5u", D="nbias", G="nc", S="xd", B="VSS")
c.mos("MBD", "n", "8u", "2u", D="xd", G="nbias", S="VSS", B="VSS")
for i in range(5):
    c.res(f"RL{i + 1}", "0.5u", "8u", "vsb0" if i == 0 else f"lp{i}", "vsb" if i == 4 else f"lp{i + 1}")
c.cap("CL", "34u", "34u", "vsb", "VSS")
# The follower outputs sit about one NMOS Vgs below VCTRL, so the comparators use
# PMOS input pairs. Each OTA has a balanced pair (4 um / 4 um); its output oa/ob
# rests at the mirror-diode node da/db when the inputs are equal.
# In each replica reader, the OTA output drives the sense NMOS (MQNxS) and the
# same OTA's mirror-diode node drives an equal-size replica NMOS (MQNxR), so the
# reader trips at equal OTA inputs. A PMOS mirror copies the replica branch
# current to the sense branch (MQPxR diode, MQPxS mirror, 4 um / 1 um so ra/rb
# stay above the replica NMOS saturation knee at low VCTRL; issue #340). As the
# OTA output rises, the sense NMOS pulls its flag down. sa/sb are active-high
# stillness flags.
# Each flag then drives a PMOS (MXPx, a copy of the reader's mirror diode)
# against an NMOS (MXNx, a copy of the replica NMOS, on the same mirror-diode
# gate). That stage is balanced where the flag equals the reader's diode node
# ra/rb, which is where the reader's sense and replica branches carry equal
# voltages as well as equal currents. The comparator therefore trips at equal
# OTA inputs whatever the OTA's tail current is, so the trip point no longer
# moves with the input common mode (issue #542). sa_n/sb_n are active-high
# movement flags.
# A: the flag falls when the filtered copy rises above vsah (VCTRL falling).
c.mos("MTA", "p", "1.5u", "1u", D="tla", G="VSS", S="VDD", B="VDD")
c.mos("MA1", "p", "4u", "1u", D="da", G="vsb", S="tla", B="VDD")
c.mos("MA2", "p", "4u", "1u", D="oa", G="vsah", S="tla", B="VDD")
c.mos("MLA1", "n", "1u", "0.5u", D="da", G="da", S="VSS", B="VSS")
c.mos("MLA2", "n", "1u", "0.5u", D="oa", G="da", S="VSS", B="VSS")
c.mos("MQPAR", "p", "4u", "1u", D="ra", G="ra", S="VDD", B="VDD")
c.mos("MQNAR", "n", "2u", "0.5u", D="ra", G="da", S="VSS", B="VSS")
c.mos("MQPAS", "p", "4u", "1u", D="sa", G="ra", S="VDD", B="VDD")
c.mos("MQNAS", "n", "2u", "0.5u", D="sa", G="oa", S="VSS", B="VSS")
c.mos("MXPA", "p", "4u", "1u", D="sa_n", G="sa", S="VDD", B="VDD")
c.mos("MXNA", "n", "2u", "0.5u", D="sa_n", G="da", S="VSS", B="VSS")
# B: the flag falls when the filtered copy drops below vsal (VCTRL rising).
c.mos("MTB", "p", "1.5u", "1u", D="tlb", G="VSS", S="VDD", B="VDD")
c.mos("MB1", "p", "4u", "1u", D="db", G="vsal", S="tlb", B="VDD")
c.mos("MB2", "p", "4u", "1u", D="ob", G="vsb", S="tlb", B="VDD")
c.mos("MLB1", "n", "1u", "0.5u", D="db", G="db", S="VSS", B="VSS")
c.mos("MLB2", "n", "1u", "0.5u", D="ob", G="db", S="VSS", B="VSS")
c.mos("MQPBR", "p", "4u", "1u", D="rb", G="rb", S="VDD", B="VDD")
c.mos("MQNBR", "n", "2u", "0.5u", D="rb", G="db", S="VSS", B="VSS")
c.mos("MQPBS", "p", "4u", "1u", D="sb", G="rb", S="VDD", B="VDD")
c.mos("MQNBS", "n", "2u", "0.5u", D="sb", G="ob", S="VSS", B="VSS")
c.mos("MXPB", "p", "4u", "1u", D="sb_n", G="sb", S="VDD", B="VDD")
c.mos("MXNB", "n", "2u", "0.5u", D="sb_n", G="db", S="VSS", B="VSS")
# Each flag has its own inverting stage (MXPx/MXNx above), so the two flags
# never share a series NMOS stack (issue #340); a 2-input NOR restores
# STILL = ~(sa_n | sb_n) = sa AND sb.
c.mos("MNORP1", "p", "2u", L, D="still_p", G="sa_n", S="VDD", B="VDD")
c.mos("MNORP2", "p", "2u", L, D="STILL", G="sb_n", S="still_p", B="VDD")
c.mos("MNORN1", "n", "1u", L, D="STILL", G="sa_n", S="VSS", B="VSS")
c.mos("MNORN2", "n", "1u", L, D="STILL", G="sb_n", S="VSS", B="VSS")

# Delay-error window: with refd = REF delayed by d (2 inverters) and tapd = TAPN delayed by
# 2d (4 inverters), s1 = TAPN sampled at refd rise (1 iff the tap edge is earlier than REF + d)
# and s2 = tapd sampled at refd rise (1 iff the tap edge is earlier than REF - d), so
# s1 & ~s2 is true for a tap-N edge within +-d of the REF edge. GOOD = s1 & ~s2 & STILL.
# The 7-stage ripple counter of REF rises (cleared while GOOD is low) rises at the 64th
# consecutive good REF cycle (issue #539: 128 left no time for re-assertion after the
# sensor's filter recovers, within row 12's 128 cycles); a latch holds LOCK until the first not-GOOD sample.
c = add(Cell("lock_detector", "REF:i:l TAPN:i:l VCTRL:i:l LOCK:o:r VDD:io:t VSS:io:b",
             "lock detector: tap-N edge window and VCTRL stillness must hold 64 REF cycles; LOCK drops on the first failing sample"))
c.sub("XD1", "inv_lv", A="REF", Y="rd1", VDD="VDD", VSS="VSS")
c.sub("XD2", "inv_lv", A="rd1", Y="refd", VDD="VDD", VSS="VSS")
c.sub("XT1", "inv_lv", A="TAPN", Y="td1", VDD="VDD", VSS="VSS")
c.sub("XT2", "inv_lv", A="td1", Y="td2", VDD="VDD", VSS="VSS")
c.sub("XT3", "inv_lv", A="td2", Y="td3", VDD="VDD", VSS="VSS")
c.sub("XT4", "inv_lv", A="td3", Y="tapd", VDD="VDD", VSS="VSS")
c.sub("XS1", "dffr_lv", D="TAPN", CK="refd", CLRB="active", Q="s1", QB="s1_n", VDD="VDD", VSS="VSS")
c.sub("XS2", "dffr_lv", D="tapd", CK="refd", CLRB="VDD", Q="s2", QB="s2_n", VDD="VDD", VSS="VSS")
c.sub("XMOV", "vmov_cmp", VCTRL="VCTRL", STILL="still", VDD="VDD", VSS="VSS")
c.sub("XGN", "nand3_lv", A1="s1", A2="s2_n", A3="still", Y="bad", VDD="VDD", VSS="VSS")
c.sub("XGI", "inv_lv", A="bad", Y="good", VDD="VDD", VSS="VSS")
for i in range(1, 8):
    ck = "REF" if i == 1 else f"qb{i - 1}"
    q = "to" if i == 7 else f"q{i}"
    c.sub(f"XC{i}", "dffr_lv", D=f"qb{i}", CK=ck, CLRB="good", Q=q, QB=f"qb{i}", VDD="VDD", VSS="VSS")
c.sub("XET", "edgedet", X="to", OUT="pt", VDD="VDD", VSS="VSS")
c.sub("XLAT", "srlatch", S="pt", R="bad", Q="lockq", QB="lockqb", VDD="VDD", VSS="VSS")
c.sub("XO1", "inv_lv", A="lockq", Y="lockn", VDD="VDD", VSS="VSS")
c.sub("XO2", "inv2x_lv", A="lockn", Y="LOCK", VDD="VDD", VSS="VSS")
# With REF static at either rail, the pull-up holds idle high. Clearing XS1
# forces BAD, clearing the qualification counter and resetting the output latch.
# Each REF rise pulls idle low. The MIM slows its return to VDD between edges.
c.sub("XEDGE", "edgedet", X="REF", OUT="refpulse", VDD="VDD", VSS="VSS")
c.mos("MACT", "n", "8u", L, D="idle", G="refpulse", S="VSS", B="VSS")
c.res("RIDLE", "0.5u", "64u", "VDD", "idle")
c.cap("CIDLE", "12u", "12u", "idle", "VDD")
c.sub("XACT", "inv_lv", A="idle", Y="active", VDD="VDD", VSS="VSS")

# -------------------------------------------------------------------- top level --
# The assembly #58 asks for, from the blocks above and the hand-written delay_line.
# Wiring that is a design choice, not a pin-for-pin consequence:
# - the delay line runs from the raw REF, so the taps keep toggling through a
#   supervisor reset; only the PFD's REF is the masked REFM (0008).
# - TAPH, the half-period reference of 0005 part 3, is tap N/2 = T4.
# - the lock detector and the supervisor count raw REF cycles.
# - VBN is VCTRL (0008: NMOS-starved tail). VBP, VDD - VCTRL in every sizing
#   record, is generated inside by vbp_gen (issue #356, decision 0021).
TAPS = [f"T{k}" for k in range(9)]

c = add(Cell("dll_top",
             "VDD:io:t REF:i:l EN:i:l " + " ".join(f"{t}:o:r" for t in TAPS)
             + " LOCK:o:r VCTRL:io:l VSS:io:b",
             "DLL top level (issue #58): delay line, PFD, charge pump and its bias, loop filter, false-lock supervisor and lock detector, and the delay line's PMOS-head bias generator (vbp_gen)"))
c.sub("XDL", "delay_line", IN="REF", VBP="vbp", VBN="VCTRL", VDD="VDD", VSS="VSS", **{t: t for t in TAPS})
c.sub("XPFD", "pfd", REF="refm", FB="T8", UP="up", DN="dn", VDD="VDD", VSS="VSS")
c.sub("XCP", "cp", UP="up", DN="dn", IBP="ibp", ICP="icp", IBN="ibn", ICN="icn", VOUT="VCTRL", VDD="VDD", VSS="VSS")
c.sub("XBIAS", "cp_bias", IBP="ibp", ICP="icp", IBN="ibn", ICN="icn", VDD="VDD", VSS="VSS")
c.sub("XLF", "loop_filter", VCTRL="VCTRL", VSS="VSS")
c.sub("XVBP", "vbp_gen", VCTRL="VCTRL", VBP="vbp", VDD="VDD", VSS="VSS")
c.sub("XSUP", "supervisor", REF="REF", TAPN="T8", TAPH="T4", EN="EN", VCTRL="VCTRL", REFM="refm", RST="rst", VDD="VDD", VSS="VSS")
c.sub("XLOCK", "lock_detector", REF="REF", TAPN="T8", VCTRL="VCTRL", LOCK="LOCK", VDD="VDD", VSS="VSS")
