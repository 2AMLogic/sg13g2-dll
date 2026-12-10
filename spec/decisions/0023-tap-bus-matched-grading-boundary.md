# 0023 — The taps leave `dll_top` on one matched bus, and post-layout spacing is graded at the `dll_top` ports

- **Status**: proposed. **This record relaxes no `spec/` row and edits no `design/` cell.** It takes the first of the two options #416 offers and names the boundary a post-layout spacing number is for. Its merge ratifies nothing.
- **Date**: 2026-12-10
- **Decided by**: Builder agent, issue #416 (the option its curation recommended).
- **Consumes**: [`../target-spec.md`](../target-spec.md) row 4 (grading condition: "post-layout extracted result is the graded one"), [0017](0017-row-4-monte-carlo-limit-commit-later.md) (the precondition for the row-4 Monte Carlo limit: post-layout, locked), [0007](0007-rail-1p2v-thin-oxide.md) decision 7 (the 20 fF tap load), the `dll_top` assembly of #367
- **Related**: #173 (the bench whose boundary this names), #26 and #27 (DRC and LVS of `dll_top`), #25

## Problem

#367 wired `T0..T8` as it wired every other net: one channel track each, in the order the netlist lists them. The taps' pins are one height, their tracks climb 2.5 um per tap, and the two taps the netlist fans out from carry that fan-out on top. Drawn metal per tap on the stream #367 committed (`dll_top.gds`, sha256 `e9bd245b…56b80d0`), measured the way #416 measures it (`layout/dll_top/generate.py`, `tap_routes`):

| tap | Metal4 run (um) | Metal3 verticals, summed (um) |
|---|---:|---:|
| T0 | 0.60 | 91.80 |
| T1 | 0.60 | 94.30 |
| T2 | 0.60 | 96.80 |
| T3 | 0.60 | 99.30 |
| T4 | 1054.30 | 138.70 |
| T5 | 0.60 | 104.30 |
| T6 | 0.60 | 106.80 |
| T7 | 0.60 | 109.30 |
| T8 | 1389.21 | 381.40 |

Seven taps end at their own port label; T4 also reaches the supervisor and T8 the PFD, the supervisor and the lock detector, which sit at the right-hand end of the row. Every tap buffer drives a different load, so the skew between taps is not zero and depends on which tap is asked. CLAUDE.md's rule is that phase spacing comes from matched delay cells **and matched loads**; the `delay_line` array keeps the first half (`layout/tests/test_delay_line.py`) and this routing broke the second.

## Decisions

| # | Question | Decision |
|---|---|---|
| 1 | Match the tap routes, or grade at a narrower boundary? | **Match the routes** (#416 option 1). Option 2 would leave the routing as it is and exclude it from the spacing claim; that gives up the matched-load half of the rule to save the work, and is not taken. |
| 2 | What is one tap's route a copy of? | The heaviest tap's. A tap's main vertical rises from its pin to the highest tap track, so all nine are one length. Its Metal4 run is as long as the longest, the unused part being dummy. Every drop into another block (T4 to the supervisor; T8 to the PFD, the supervisor and the lock detector) is copied onto every other tap at the same offset from its own vertical and of the same length. On the drawn stream each tap is the last tap moved: same run, same verticals, via for via. |
| 3 | Where in the channel do the taps sit? | On consecutive tracks between the two supply rails, at the top of the channel. A switching tap run then neighbours only another tap or a rail, not VCTRL or a bias track. |
| 4 | The risers beside T0 | T0's pin is a 0.6 um Metal2 stub next to the delay line's REF, vbp, VCTRL, VDD and VSS pins, whose tracks run the full width of the block. Those five risers keep 5 um from T0's instead of 0.6 um (VCTRL) and 0.65 um (REF), so T0's vertical is not the only tap vertical with close neighbours, and VCTRL's riser is no longer one of them. |
| 5 | **Which boundary is a post-layout spacing number for?** | **The `dll_top` ports `T0..T8`.** A post-layout phase-spacing number, for row 4 or for the Monte Carlo bench of #173, is taken on the extracted `dll_top` with the tap buffers, their top-level routes and whatever the netlist connects to them included. It is not a number for the `delay_line` tap pins, and no record states it as one. The bench #173 builds states this boundary next to its number. |
| 6 | What is not matched? | What the netlist connects to a tap. The supervisor, PFD and lock-detector inputs are a load only T4 and T8 drive, and routing cannot copy a gate. |

## Result

Drawn metal per tap on the stream of this record (`layout/dll_top/dll_top.gds`, sha256 `d33cdfc3…7baebf`), same measurement:

| tap | track y (um) | Metal4 run (um) | Metal3 verticals (um, one per riser) | sum (um) | Via3 |
|---|---:|---:|---|---:|---:|
| T0 | 140.34 | 1389.21 | 136.8, 139.9, 72.6, 132.1, 61.9 | 543.30 | 5 |
| T1 | 142.84 | 1389.21 | 136.8, 139.9, 72.6, 132.1, 61.9 | 543.30 | 5 |
| T2 | 145.34 | 1389.21 | 136.8, 139.9, 72.6, 132.1, 61.9 | 543.30 | 5 |
| T3 | 147.84 | 1389.21 | 136.8, 139.9, 72.6, 132.1, 61.9 | 543.30 | 5 |
| T4 | 150.34 | 1389.21 | 136.8, 139.9, 72.6, 132.1, 61.9 | 543.30 | 5 |
| T5 | 152.84 | 1389.21 | 136.8, 139.9, 72.6, 132.1, 61.9 | 543.30 | 5 |
| T6 | 155.34 | 1389.21 | 136.8, 139.9, 72.6, 132.1, 61.9 | 543.30 | 5 |
| T7 | 157.84 | 1389.21 | 136.8, 139.9, 72.6, 132.1, 61.9 | 543.30 | 5 |
| T8 | 160.34 | 1389.21 | 136.8, 139.9, 72.6, 132.1, 61.9 | 543.30 | 5 |

The 136.8 um riser is the tap's own; 139.9, 72.6 and 132.1 are T8's drops to the PFD, the supervisor and the lock detector; 61.9 is T4's drop to the supervisor. T8 owns three of the four drops, T4 one and the other seven none; on every other tap a drop is a dummy on that tap's own net.

**Capacitance and resistance, a lumped-RC estimate.** Method: `klt extract --deck sg13g2 --parasitics --parasitics-net-pattern 'T[0-8]' --critical-net-pattern 'T[0-8]' --parasitics-top-cell-only --top dll_top --format json layout/dll_top/dll_top.gds` (klt 0.8.0, `scripts/klt.sh`), once on each stream; one ground capacitance and one series resistance per net from the deck's coefficient table, the top-level part split from the part inside the sub-blocks (`*_top_cell` in the report). **The report for the stream of this record is committed**: [`layout/dll_top/tap_parasitics.json`](../../layout/dll_top/tap_parasitics.json) (the header, the summary, the three `warnings` and the nine tap nets of the klt envelope; its `provenance.input.content_hash` is the stream's hash). The "before" column came from the same command on `e9bd245b…` and is not committed. It is not a field solve, and its resistance is **not a driver-to-sink path resistance**: klt's model is one lumped series resistance per net, spread as a star over the net's device terminals (`parasitics.model.resistance` in the report). Nothing a tap track couples into its neighbour tracks on the same layer is in these numbers: the report holds 36 vertical-overlap coupling capacitors (1.81 fF in all) and no lateral one. The reason is the deck, not the geometry: the report's `warnings` say that the `sg13g2` deck's `PARASITICS.metal_sidewalls` "curates no lateral (same-layer) coupling coefficient for any metal level", and `parasitics.lateral_coupling` is `null`, so there is no coefficient to apply at any spacing (2AMLogic/klayout-tools#9653). A second, prospective limit sits behind it: klt charges lateral coupling only inside a layer's minimum-spacing lookback, which the 1.9 um gap between tap runs is outside of, so filling the deck table alone would not make this bus couple (also #9653). Both are limits of the model, not a measured zero.

| tap | top-level C before (fF) | top-level C after (fF) | C inside the destination blocks, after (fF) | top-level R after (ohm) | whole-net R before / after (ohm) |
|---|---:|---:|---:|---:|---:|
| T0 | 6.18 | 124.41 | 2.58 | 363.12 | 36 / 372 |
| T1 | 6.34 | 124.41 | 2.57 | 363.12 | 36 / 372 |
| T2 | 6.51 | 124.41 | 2.57 | 363.12 | 37 / 372 |
| T3 | 6.68 | 124.41 | 2.57 | 363.12 | 38 / 372 |
| T4 | 76.25 | 124.41 | 20.18 | 363.12 | 270 / 437 |
| T5 | 7.01 | 124.41 | 2.57 | 363.12 | 39 / 372 |
| T6 | 7.17 | 124.41 | 2.56 | 363.12 | 40 / 372 |
| T7 | 7.34 | 124.41 | 2.56 | 363.12 | 41 / 372 |
| T8 | 113.66 | 124.41 | 40.85 | 363.12 | 475 / 523 |

The top-level interconnect is now one number on all nine taps, **in R as well as C**: 124.41 fF and 363.12 ohm, equal to every digit the report prints. The whole-net R differs (372 / 437 / 523 ohm) only by what sits inside the destination blocks, which is decision 6's unmatched part, and by the star split over more terminals on T4 and T8; none of that 151 ohm is top-level wire, so it is not a wire-resistance spread between T8 and T0. What is left unequal is decision 6: the pins T4 and T8 fan out to, 18 fF more than a tap that ends at its port on T4 and 38 fF more on T8. Delay is not extracted; see the next section.

## What the matched load does to the buffer that drives it

*Hand estimate, wire capacitance only. Nothing in this section is simulated or measured; the loads below are the extracted interconnect capacitance of each tap net (metal layers only) plus the 20 fF consumer load, and **do not include the input capacitance of the MOS gates those nets drive**, which the extraction's metal sum does not quantify; each figure is replaced by the bench of #173 (row 4) or the supervisor re-check below.*

Every tap is driven by `tap_buffer`'s output stage, a 3 um PMOS / 1.5 um NMOS inverter (L = 0.13 um) sized for the 20 fF of 0007 decision 7. The load it now sees is that 20 fF, plus the tap's net (extraction, above), which includes the metal inside the destination blocks but not their gates' input capacitance:

| tap | load before (fF) | load after (fF) | increase (fF) | extra 0.69 R C at 1.1 kohm (ps, tt) |
|---|---:|---:|---:|---:|
| T0..T3, T5..T7 | 28.8 to 29.9 | 147.0 | about 118 | about 90 |
| T4 | 116.4 | 164.6 | 48.2 | 37 |
| T8 | 174.5 | 185.3 | 10.8 | 8 |

(load = 20 + top-level C + C inside the destination blocks; "before" from the table above.)

**Assumption, and what it is worth.** The effective drive resistance is taken as 1.1 kohm (0.9 to 1.5 kohm) at tt / 1.20 V / 27 C: 0.75 VDD over I_dsat x W, with I_dsat taken as 0.55 mA/um (N) and 0.25 mA/um (P), 1.09 and 1.2 kohm for the two devices. Those two currents are generic values for a 1.2 V thin-oxide 130 nm process, **not read from the `sg13_lv` model card**. A slow corner is slower by a factor this record does not derive (about 1.7 is an assumed order of magnitude for ss / 1.08 V / 125 C); every delay below scales with it, and no corner other than tt is computed.

What follows from it, for the three concerns the EE key raised (F1 to F3):

1. **The buffer is at about 18 FO-units rather than 2.5 (F1).** The output stage's own gate is about 8 fF (4.5 um of 1.8 fF/um, same caveat), so 20 fF was a fan-out of about 2.5 and 147 fF is about 18. Edge time (10 to 90 %, 2.2 R C) goes from about 70 ps to about 360 ps at T0..T7 at tt, 36 % of a 1 GHz period and more at a slow corner. The tap edges are slower and the buffer's delay `t_b` longer, **by the same amount on the seven taps with the same load**, which is what the match was for: the common part cancels in the spacing. It does not cancel in anything that is measured against REF or against a different load (F2, F3), and it does not cancel on T4 and T8.
2. **The T8 load rises 6 %, not 6x (F3).** T8 carried 114 fF of top-level interconnect in the stream #367 committed, so the heavy buffer on the loop's feedback tap predates this record: against the 20 fF that 0020's range numbers were taken at, T8's buffer was already about 117 ps slower at tt in that stream (0.69 x 1.1 kohm x 154 fF), and the match adds about 8 ps to that. The line has to supply T - t_b between REF and T8; a larger t_b means less delay is wanted from the line at the lock point and **more at the minimum-delay end**, which is what 0020 records as already missing at ss (1.152 ns REF to T8 against 1.0 ns, smoke at 20 fF). The ss shortfall therefore grows by the loaded-T8 `t_b` excess, by this estimate more than the 8 ps above. This record does not re-run that range; it records that 0020's figure and #357's decision were taken at a load the stream has not had since #367.
3. **The over-delay window moves with `t_b` of T4's buffer (F2).** The `OVER` argument in `design/NOTES.md` has T4 falling (T - D - t_b)/2 before the next REF rise, 80 ps at tt against a 60 to 80 ps setup window, with t_b about 0.1 ns; that formula assumes the T4 and T8 buffers have equal delay, which this record's loads no longer give. With separate output delays b4 and b8 the lead is (T - D + b8)/2 - b4, so at fixed D the changes in the table above (T4 +37 ps, T8 +8 ps, wire-only) move it by 8/2 - 37 = -33 ps. That is relative to the previous routed stream, whereas the 80 ps starting value is the schematic smoke's, so the two are not on one baseline and **no resulting margin is stated**: the earlier 62 ps figure is withdrawn. The D at which `OVER` asserts moves by an amount of that order; a slower T4 edge moves where it is sampled by an amount not estimated here. 0005's supervisor argument and 0008's false-lock record were written at the old t_b and **are not re-run by this record**; the supervisor re-check is required for the matched state as drawn, not only for the options under "Open".

**What decision 6 leaves in row 4 (market F3).** The interconnect inside the destination blocks that routing cannot copy is 17.6 fF more on T4 and 38.3 fF more on T8 than on the other taps (about 2.6 fF). These are **metal capacitance, not gate load**: summing `parasitics.nets[].by_layer[].capacitance_ff` in `layout/dll_top/tap_parasitics.json` gives 126.99, 144.60 and 165.26 fF for T0, T4 and T8, exactly the reported net totals, and every `by_layer` entry is a metal layer; the same nets list 0, 4 and 18 MOS gate terminals, whose input capacitance is additional and not quantified here. At 1.1 kohm the wire alone is 0.69 R x dC = about 13 ps for T4 (11 to 18 ps over 0.9 to 1.5 kohm) and about 29 ps for T8 (24 to 40 ps), **wire-only estimates and a lower bound on the extra buffer delay** at tt, against row 4's 20 ps (2 % T). On this estimate the T8 term alone is above the row-4 window at tt, and it grows at a slow corner. This record does not say row 4 will close: it says decision 6, as it stands, is not expected to leave room for it, and that #173's bench, taken at the `dll_top` ports, will show it. Removing it needs a change to what T4 and T8 drive (#419, "Open" below), not a change to the routing.

**Drive condition (market F2).** The 124.41 fF is `dll_top`'s own interconnect, on top of and already included in what the buffer drives; it is not part of the 20 fF of 0007 decision 7, which is the *consumer's* load at the tap port. A statement of what `dll_top` delivers must say "each tap drives about 147 fF at the port (T4 165 fF, T8 185 fF), of which 20 fF is the consumer's", not "8 phases into 20 fF".

## What the match costs

Every tap now carries the metal of the heaviest one. Seven taps that drew 6 to 7 fF of top-level interconnect draw 124 fF: six times the 20 fF tap load every graded testbench assumes (0007), on a buffer sized for that load. Summed over the nine taps the top-level capacitance rises from 237 fF to 1120 fF.

**Power, an order of magnitude and not a result (market F4, EE F4).** The whole switched tap *wire* capacitance (metal only; MOS gate input capacitance of the driven pins is not in the extraction's metal sum and is not included), from the committed extraction, is 1120 fF top-level + 79 fF inside the destination blocks + 9 x 20 fF of consumer load = about 1379 fF. Charged and discharged once a period, C V^2 f is about 2.0 mW at 1.20 V and 1 GHz and about 2.4 mW at 1.32 V, the worst supply corner row 10 grades. The tap interconnect alone (top-level and in-block, 1199 fF) is about 1.7 mW at 1.20 V and 2.1 mW at 1.32 V. Against row 10's 5 mW target that leaves room at 1 GHz; **against its 2 mW stretch it does not, at either supply, with this routing**. The earlier "about 1.3 mW" counted only the 883 fF the match added, not what the taps cost in total, and is withdrawn. Short-circuit current in the buffers and the delay line's own supply are not in this figure. It says nothing about the 500 MHz fallback (half). Recording a post-layout power number is #173's and row 10's job; it does not change a spec row.

T8, the tap the loop feeds back from, gains 6 % of load (above); T4, which the supervisor samples, gains 41 % over what it carried before (116 to 165 fF) and its edges slow with it.

## What this does not show

- **No phase-spacing number, and no simulated delay at all.** Nothing here is simulated; the section on the buffer is a hand estimate with a stated assumption. Whether the nine matched routes give even spacing at the `dll_top` ports is the question #173's bench answers, on this stream.
- **No DRC or LVS of `dll_top`** (#26, #27). The dummy metal is on the tap nets, which raises the metal a `T4` or `T8` gate sees; that is an antenna-rule question for #26, not answered here.
- **No lateral coupling.** The estimate above carries ground capacitance and 36 vertical-overlap capacitors (1.81 fF) and no lateral term; the `sg13g2` deck curates no lateral coupling coefficient for any metal level (the report's `warnings`; 2AMLogic/klayout-tools#9653), and, once it does, klt's lateral model looks only inside a layer's minimum-spacing lookback, which the gap between tap runs is outside of; so this is a limit of the model. The nine runs run 1.9 um apart for most of their length and switch an eighth of a period apart; with slow edges that coupling is signal-dependent, and it is the same for the seven taps with a tap on both sides and different for T0 and T8, which have a supply rail on one. That asymmetry is left in and is not sized.
- **The risers are not equally alone.** The nearest other riser to a tap's own is 5.0 um for T0 (REF's), 16.4 um for T1, 23.9 um for T2..T5 and 5.7 um for T6..T8, where a lower tap's dummy drop runs beside it. Before, T0's sat 0.6 um from VCTRL's and 0.65 um from REF's. What is left at 5 um is not sized here; the estimate above does not see it.

## Against the sibling precedent (EE F7)

No `<pdk>-dll` sibling exists. The nearest same-PDK precedent is `sg13g2-aib` DR-0010, which matches arrival at its I/O column with a balanced tree drawn symmetric about the column's centre and verifies it from per-net extracted R, C **and delay**, with a spread statistic across the set. This record differs, and says why:

| | DR-0010 (`sg13g2-aib`) | 0023 |
|---|---|---|
| How equal | a symmetric tree: equal by geometry | nine copies of one route: equal by construction, checked on the stream (`check_matched_taps`, `check_tap_copies`) |
| Why not the same | the column is a regular array a tree can span | the taps leave one delay line at nine pins on one side and end at one port each; no tree is symmetric about them, and the destination blocks are at the far end of the row |
| Level | not stated | the heaviest tap's: the heaviest is set by the fan-out wire, which routing cannot shorten, so matching down is not available (decision 2; #419) |
| R, C | per net, compared | per net, top-level and whole: C 124.41 fF and R 363.12 ohm on all nine at the top level, spread of the whole net 38.3 fF (C) and 151 ohm (R), all of it inside the destination blocks |
| Delay | per net, extracted | **not produced**; klt 0.8.0 gives R and C and no delay, and the hand estimate above is not a substitute for it. #173's bench measures it at the ports |
| Spread statistic | across the set | top-level: 0 fF and 0 ohm; whole net: the ranges above. No worst-pair delay statistic |

DR-0010 asked of the tools a per-net delay and a spread statistic across a set, and said they would be filed when the layout was in hand. This layout is; neither is produced by klt 0.8.0 (nor by 0.10.0), and the tool gap is filed at `2AMLogic/klayout-tools#9674`, described as a gap and not as this design.

## Open, not decided here

The 124 fF is the size of T8's fan-out wire, and matching cannot make it smaller: only T8's own net carrying less wire can. Two ways, both outside #416:

1. **Buffer the fan-out at the netlist.** A tap buffer per branch off T4 and T8 leaves each tap's own net a short run, and the matched copy of it a few tens of fF. It is a design change: a buffer in the PFD's feedback path moves where one period of delay is measured, and one before the supervisor's window detector moves its sampling point, so both need the false-lock record (0008) and the supervisor timing re-examined.
2. **Place the supervisor and the lock detector next to the delay line.** By the pin positions of the committed streams, not drawn, that shortens T8's run from 1389 um to about 976 um, so it lowers the cost by about a third and does not remove it.

Until one is taken, the taps are even and heavy.
