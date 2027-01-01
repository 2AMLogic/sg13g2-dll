# 0032 — Sample TAPH one inverter pair after the REF rise

- **Status**: proposed — becomes ratified only by the operator's approval and merge of the PR that carries this record.
- **Date**: 2027-01-01
- **Decided by**: Builder agent, issue #511
- **Consumes**: [0029](0029-taph-100ps-lead-stays-cell-changes.md) (the 100 ps lead stays); [0018](0018-win-det-taph-sampler-dffr-fast.md) (`dffr_fast`); [0005](0005-false-lock-exclusion.md) part 3
- **Evidence**: [sim/supervisor-smoke/results/20270101T004258Z-taph-delayed-clock](../../sim/supervisor-smoke/results/20270101T004258Z-taph-delayed-clock/record.md). Schematic simulations at 1 GHz, never measured.

## Decision

Clock `win_det.XBUP` from REF delayed by two `inv_lv` (`XCK1`, `XCK2`, net `refd`).
`dffr_fast`, both TAPN samplers, the `OVER` predicate, every spec row and every gate limit are
unchanged. The 100 ps criterion of 0029 is unchanged.

## Why a later sampling edge

The committed cell needed about 100 ps at ss and missed 16 of 32 mismatch draws. 0018 had
already scaled the data path 2x. A later sampling edge adds lead by construction, without
loading TAPH (the delay line's tap) or changing a characterised cell. It costs two inverters.
It moves the point at which REF reads TAPH, so the rising direction and the near-lock region
were re-simulated.

## Results

Pin leads and offsets in ps at the 50 % crossings. ss = `mos_ss` / 1.080 V / 125 °C, tt =
`mos_tt` / 1.200 V / 27 °C, ff = `mos_ff` / 1.320 V / −40 °C, `mos_sf` at 1.080 V / 125 °C.

| quantity | before (0018 cell) | after |
|---|---|---|
| ss falling-TAPH bracket | (100.01, 100.99] | (−11.21, −10.19] |
| tt falling-TAPH bracket | (59.0, 69.0] | (−9.00, −8.00] |
| ff falling-TAPH bracket | (34.9, 44.9] | (−9.15, −8.15] |
| `mos_sf` falling-TAPH bracket | not archived | (−15.24, −14.24] |
| ss MOS mismatch at 100 ps, 32 draws, seed 20261211 | 16 fail, 16 pass | 0 fail, 32 pass |
| smallest mismatch margin to 100 ps | none (16 draws fail) | 98.11 ps (draw 24) |
| ss / tt / ff rising-TAPH bracket | (−75.2, −65.2] / (−38.8, −28.8] / (−32.2, −22.2] | (34.84, 44.82] / (31.23, 41.21] / (17.76, 27.73] |
| periodic bench, RST sustained for d in 0.80–1.20 T | tt and ff at 0.95 T | none at ss, tt or ff, 0.01 T steps |
| ss ordered sweep, RST sustained for d in 0.800–1.000 T | 0.845–0.950 T | none |

A negative falling lead means TAPH falls after the REF rise and is still captured low. The
nominal margin to 100 ps is 110.19 ps at ss, 108.00 ps at tt, 108.15 ps at ff and 114.24 ps at
`mos_sf`, on brackets 1.00–1.02 ps wide. The mismatch count is a simulated sample result at
one corner, not a yield.

The effective sampling edge is the 50 % rise of `refd`: 85.1 ps after the REF rise at ss,
56.1–56.2 ps at tt, 39.7 ps at ff and 69.0 ps at `mos_sf`. The ss boundary moved by 111.18 ps,
26.1 ps more than that delay; no run separates the remainder.

The intended reset still asserts: RST is high at the 1.80 T control at ss, tt and ff, and from
1.60 T (ss) or 1.55 T (tt, ff) to 1.95 T on a 0.05 T grid. All six tt smoke gates pass. The
over-delay assertion and its release each move 0.06 ns later.

## Is the real-tap mechanism of 0026 still open?

**Yes.** No simulation with the loaded delay line was run, so this record claims no remedy for
it. 0026 traces stale `b_up` to T4 falling 54.0 ps (tt) and 27.0 ps (ff) before the sampling
REF rise on the loaded line. Those leads are above the buffered nominal brackets in the table,
but the brackets come from one reference `tap_buffer` with its own load and slew, not from T4
on the line. Whether a reset region remains below one period needs the `dll_top` near-lock
probe and closed-loop runs on this design.

## Consequences

- `b_up` now reads TAPH later. On ideal taps it reads high from 1.07 T (ss), 1.05 T (tt) and
  1.03 T (ff) instead of from below one period, and `a_up` reads low from 0.96 / 0.98 / 0.99 T,
  so the two are never both high between 0.80 and 1.20 T.
- A TAPH rise up to 34.84 ps (ss), 31.23 ps (tt) or 17.76 ps (ff) after the REF rise is sampled
  high. Before, TAPH had to rise before REF.
- `OVER` updates later by the clock delay.
- REF drives one `inv_lv` gate in place of the two clock inverters of `dffr_fast`.
- `win_det` and `supervisor` are redrawn: DRC clean and LVS match against this schematic.
  `dll_top.gds` carries the redrawn supervisor and is DRC clean. Its LVS stays unmet, as on
  `main`: the stream still draws the lock detector from before decision 0031 (#543).
- The re-extraction reads T4 at 98.9 fF (was 97.3) and T8 at 159.4 fF (was 155.4); T5 to T7
  are unchanged at 9.6 to 9.9 fF. The two fan-out taps now carry 10.7x and 17.2x the median of
  the other seven (was 10.5x and 16.8x). No simulation of the new extraction is recorded, so
  the effect on phase spacing is not known.

## What is not established

Real loaded taps and their slew (0026, #41); mismatch at tt, ff or `mos_sf`, of resistors and
capacitors, and of the rising boundary, the near-lock states or the `a_up` mask; PVT beyond the
four points; delays between the sampled points and a decreasing sweep; closed-loop acquisition
and rows 2, 7 and 8; metastability; jitter and supply current of the added inverters.
