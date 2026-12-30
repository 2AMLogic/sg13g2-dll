# Rising TAPH through the REF rise: capture boundary and `b_up` peak (issue #389 step 5)

**PROBE, not a graded spec result.** ss 1.080 V 125 C, tt 1.200 V 27 C, ff 1.320 V -40 C,
nominal devices, SG13G2 v0.3.0, ngspice 47, batch fleet. Simulated, never measured. The cell is the
current `dffr_fast` (step 1: `../20261210T233400Z-ckb-reorder/record.md`).

## Result

Rising TAPH, offset = TAPH 50 % rise minus REF 50 % rise at the pins (negative = TAPH rises
first), 10 ps source steps (pin step 10.0-10.2 ps). `b_up` is scored at 2.4 ns.

| corner | latest TAPH rise still captured high | first rise not captured (b_up low) | `b_up` peak where it stays low | half rail |
|---|---|---|---|---|
| ss | -75.2 ps | -65.2 ps | 15.0 mV | 0.54 V |
| tt | -38.8 ps | -28.8 ps | 11.6 mV | 0.60 V |
| ff | -32.2 ps | -22.2 ps | 20.4 mV | 0.66 V |

So TAPH must rise 65-75 ps (ss), 29-39 ps (tt) or 22-32 ps (ff) before REF to be sampled
high, bracketed to 10 ps. At every later offset, out to +173 ps (ss), +110 ps (tt) and
+77 ps (ff) after the REF rise, `b_up` stays low: its peak is the corner's
millivolt-level ripple, far below half rail, and OVER peaks below 0.85 mV
(`over_pk` 0.53 / 0.69 / 0.84 mV). No unit shows a late-TAPH low-to-high feedthrough in
this window. The rising direction needs less lead than the falling direction does
at ss (99.9-101.0 ps, `../20261210T233500Z-tapbuf-setup`), so the falling edge is the
limiting one at every corner.

## Method

- Deck `decks/rise_hold.spice` (SHA-256 `ba580b0da3109b7a80407175e140b9b5ed55de18eb8b23ca81cc06dc0a0b80dc`)
  = committed `design/netlist/supervisor.spice` + committed `design/netlist/tap_buffer.spice`
  (both verbatim) + the step-2 bench with TAPH one rising 30 ps source edge held high,
  driven through the committed `tap_buffer` onto the TAPH pin. The REF edge is the second
  REF rise (1.5 ns). 31 source offsets per corner, -280 to +20 ps in 10 ps steps (alter of `Vlead`
  through `corners.supply_v`), `tran 1p 3n`. The pin offset is `t_taph_r - t_ref_r2` per unit.
- Score: `bup_end` at 2.4 ns against half rail; `bup_max` over 1.3-2.4 ns; `bup_pre_max`
  1.3-1.5 ns (before the REF edge); `over_pk` over 1.3-2.4 ns.
- Jobs: ss `klt-sim-f84983618def`, tt `klt-sim-1558ad5b7a62`, ff `klt-sim-b77ec1c1cd4f`; `tab.py`
  prints the per-unit table.
- The TAPN stimulus is the 0.8 T copy of the smoke bench, so `a_up` is high and `a_dn_n` is high at this
  edge, and OVER is not masked at the low-capture offsets.

## What this does not show

- It is not a hold-time specification: it brackets where a rising TAPH stops being captured,
  and shows no feedthrough after it. Late-edge `b_up` ripple is nominal-device only, no mismatch.
- The tap-buffer input is an ideal 30 ps source, as in step 2. Real tap slews and the
  delay line's loading are part of #41.
- A 10 ps grid; a narrower sensitive window between steps would not be seen.
