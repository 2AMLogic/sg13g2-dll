# 0021 — The delay line's PMOS-head bias is generated on chip by `vbp_gen`; the sibling's `vco_bias` is declined

- **Status**: proposed. **This record relaxes no `spec/` row.** It adds the cell that 0020 decision 4 left open (VBP was a `dll_top` input) and states how it is graded. Its merge ratifies nothing.
- **Date**: 2026-12-09
- **Decided by**: Builder agent, issue #356 (found while building #58)
- **Consumes**: 0020 (the delay cell, its `VBP = VDD - VCTRL` relation and its bounded-step table), 0008 (VBN is VCTRL), 0007 (lv devices on the 1.2 V rail), `spec/target-spec.md` row 4 (systematic spacing, 2 % of T)
- **Related**: #357 (slow-corner delay range: any change to the delay cell is its decision, not this one's), #367 (layout consumes the interface), #28 (repoints the other benches)

## Context

Each `delay_cell` stage has a tail NMOS on VBN and a head PMOS on VBP. Every sizing record of 0020 drove them with `VBN = Vc` and `VBP = Vdd - Vc` from ideal sources, and `dll_top` exposed VBP as a port. Nothing inside the block made the head follow VCTRL.

## Decisions

| # | Question | Decision |
|---|---|---|
| 1 | Sibling topology | **Declined.** `2AMLogic/sg13g2-pll@83e59fe` `design/vco_bias.sch` (read) is a beta-multiplier core with a source-degenerated V-I converter and a two-bit band select, drawn on `sg13_hv_*` at `L = 1 µm`. It turns a control voltage into a current and a mirrored VBP and VBN pair whose relation is its own. This block needs VBP = VDD − VCTRL on `sg13_lv_*` with VBN fixed to VCTRL by 0008. Adopting it would mean a redraw on another device family and a re-derivation of the relation. `reuse.lock.json` `not_adopted` records it. |
| 2 | Cell | `vbp_gen` (`design/vbp_gen.sch`): a unity-gain buffer, so VCTRL sees only a gate, into an inverting amplifier of two equal `rppd` resistors (190 µm each, about 100 kΩ) about a VDD/2 reference from two equal resistors. `VBP = 2·VDD/2 − VCTRL`. Both amplifiers are the same two-stage op-amp `vbp_ota` (NMOS pair, PMOS mirror, PMOS common-source second stage, 10 µm MIM Miller capacitor with a resistor). Bias is one diode-connected NMOS from a 100 kΩ resistor to VDD. |
| 3 | Port | `dll_top` has **no `VBP` pin**; `XVBP` drives the delay line. VBN is still VCTRL. |
| 4 | Sweep interval | VCTRL = **0.50 .. 0.90 V**, at every corner. The lower end is the top of the dead zone in the 0020 sizing records (no edge at or below 0.50 V at ss, 1 GHz); the upper end is the fastest in-window bias those records sampled at ss (0.90 V, 115.8 ps mean step). The interval is the same absolute range at every corner, so a corner is not graded on bias it never uses. |
| 5 | Tracking error | e = VBP − (VDD − VCTRL), reported at 10 mV spacing over the interval at the three reduced-set corners of `sim/corners.json`, and as the worst of the 10 mV sweep and the 40 mV sample points. |
| 6 | Integration criterion | **B1** worst \|e\| ≤ E_LIM per corner, with **E_LIM = 5 ps ÷ (K_dl / 8)**. 5 ps is a quarter of the 20 ps systematic spacing budget (row 4: 2 % of T at 1 GHz). K_dl is the delay-per-volt of 0020's bounded-step table (ss 1.005, tt 3.158, ff fine row 5.782 ns/V), divided by the eight taps to a per-tap figure, and taken to act wholly through VBP, which is an upper bound on the head's share. That gives **39.8 mV (ss), 12.7 mV (tt), 6.9 mV (ff)**. **B2** the cell draws at most 10 nA from VCTRL over the interval (the charge pump moves VCTRL with 6.4 to 18.6 µA, so 10 nA is under 0.2 %). **B3** every measurement has a value at every corner. The cell is integrated only if B1–B3 pass. |

## Result (simulated, never measured)

`sim/vbp-bias/results/20261209T211745Z/record.md`, reduced set, ngspice 47 on the batch fleet:

| corner | worst \|e\| over the interval | limit | \|i(VCTRL)\| | I(VDD) at VCTRL 0.70 V |
|---|---:|---:|---:|---:|
| tt / 1.20 V / 27 °C | 2.71 mV | 12.7 mV | 0.002 nA | 146.8 µA |
| ss / 1.08 V / 125 °C | 29.35 mV (at 0.90 V) | 39.8 mV | 0.002 nA | 122.0 µA |
| ff / 1.32 V / −40 °C | 1.28 mV | 6.9 mV | 0.003 nA | 175.2 µA |

B1–B3 pass at all three corners. At ss the error grows toward the top of the interval (+14.5 mV at 0.86 V, +29.4 mV at 0.90 V) as the buffer and the amplifier lose headroom; it is 53 mV at 0.94 V and 83 mV at 0.98 V, outside the interval and not graded. The margin at ss is 10 mV, the least of the three corners.

## What this does not show

- **Only the reduced set.** sf and fs, the other 39 of the 45 corners, resistor ratio mismatch, offset spread and Monte Carlo are not run. The ratio of the two `rppd` resistors and of the reference divider sets the error floor; a 0.25 % mismatch is about 1.5 mV.
- **No separate stability run.** There is no AC or step bench for the two amplifiers. The closed-loop smoke below ran with the cell in place and shows no oscillation signature in the gates, which is not a margin.
- **Reset state.** With VCTRL at VDD, the supervisor's minimum-delay start, the ideal relation gives VBP = 0. The cell is outside its interval there and its VBP is about 0.18 to 0.23 V at 0.98 V (ss, tt), so the head is slightly less on than in the ideal-source records.
- **Supply current.** 122 to 175 µA at VCTRL 0.70 V, against 1.67 mA (tt) to 2.6 mA (ff) for the whole smoke deck. It is not in the recorded power figure (`sim/power/results/20261207T145221Z/`, which predates the cell); it is in any later run.
- **An earlier prototype was discarded.** Its first op-amps used single devices up to 64 µm. The PDK model is valid to about 10 µm per device (see 0020), and those runs gave non-physical rail limits. Every device in `vbp_ota` is 10 µm or less, with parallel instances for width.
- **Layout.** Matched resistors and an unmatched-device-free reference are layout properties; none of this is extracted.

## Closed-loop smoke (cutover evidence)

`sim/dll-top-smoke/results/20261209T211914Z/record.md`: the same S1–S9 grader as the ideal-bias record `20261206T214650Z`, at tt, ss and ff, with `dll_top` generating its own bias. **All three corners were graded and the gate outcomes are identical to the ideal-bias baseline** (exit 6, the failures 0020 already records): tt fails S1–S6 and S9 with OVER asserted before EN rises, ss fails S5, S7 and S9 with the line's minimum delay above one period (1.174 ns at cycle 5 against 1.152 ns with the ideal source), ff fails S2, S5, S6, S7 and S9 with the over-delay window detector firing during acquisition. The record names the first failing stage per corner as before. Slow-corner timing closure stays with #357.

## Consequences

- `design/NOTES.md` and `design/README.md` no longer describe VBP as a port. `sim/dut/dll_top_bench.spice` (the #28 wrapper) is repointed in the same change: it passes the 15-node `dll_top` pin list, ties `VSS` to 0 and drives no bias source.
- Item-1 attestation (`manifests/item-1-design-sources.json` and its evidence) is regenerated with the changed schematics and netlist.
