# 0031 — Sample TAPH one inverter pair after the REF rise

- **Status**: proposed — becomes ratified only by the operator's approval and merge of the PR that carries this record.
- **Date**: 2027-01-01
- **Decided by**: Builder agent, issue #511
- **Consumes**: [0029](0029-taph-100ps-lead-stays-cell-changes.md) (the 100 ps lead stays); [0018](0018-win-det-taph-sampler-dffr-fast.md) (`dffr_fast`); [0005](0005-false-lock-exclusion.md) part 3
- **Evidence**: [sim/supervisor-smoke/results/20270101T004258Z-taph-delayed-clock](../../sim/supervisor-smoke/results/20270101T004258Z-taph-delayed-clock/record.md). Schematic simulations, never measured.

## Decision

Clock `win_det.XBUP` from REF delayed by two `inv_lv` (`XCK1`, `XCK2`, net `refd`).
`dffr_fast`, both TAPN samplers, the `OVER` predicate, every spec row and every gate limit are
unchanged. The 100 ps criterion of 0029 is unchanged.

## Why a later sampling edge

The committed cell needed about 100 ps at ss and missed half of 32 mismatch draws. 0018 had
already scaled the data path 2x. A later sampling edge adds lead by construction, without
loading TAPH (the delay line's tap) or changing a characterised cell. It costs two inverters.
It moves the point at which REF reads TAPH, so the rising direction and the near-lock region
had to be re-simulated.

## Results (1 GHz, schematic)

| quantity | before (0018 cell) | after |
|---|---|---|
| ss falling-TAPH bracket, pin lead | (99.96, 100.99] ps | (-11.21, -10.19] ps |
| tt / ff / mos_sf bracket | (59.0, 69.0] / (34.9, 44.9] ps / not run | see the evidence record |
| ss mismatch at 100 ps, 32 draws | 16 fail, 16 pass | 0 fail, 32 pass |
| ss rising TAPH, first offset not captured | -65.2 ps | +44.8 ps |
| ss periodic reset band below one period | 0.845 T to 0.950 T | none at 0.80 to 1.20 T, 0.01 T steps |

A negative lead means TAPH falls after the REF rise and is still captured low. The delayed clock
rises 85 ps after REF at ss and 56 ps at tt (50 % crossings). The capture boundary moves by about
111 ps at ss, more than the clock delay alone, because the reference point of the old bench was
the undelayed REF pin and the cell now receives a driven clock edge; the run does not separate the
two shares.

## Is the real-tap mechanism of 0026 still open?

**Yes.** No loaded-tap simulation was run, so this record claims no remedy for it. On ideal taps
the sampling edge has moved later, which by 0026's own arithmetic moves the predicted entry of the
stale-`b_up` region toward one period, but a later edge does not remove the input offset of T4 or
the pulse-width excess. Whether any reset region remains below one period on the loaded line needs
the `dll_top` near-lock probe and closed-loop runs on this design.

## Consequences

- `OVER` updates later by the clock delay. At tt the smoke bench's over-delay assert and release
  move 60 ps later; all six gates pass.
- The sampled `b_up` region shifts: on ideal taps at ss `b_up` reads high from 1.07 T instead of
  below 0.845 T, and `a_up` reads low from 0.96 T, so the two no longer overlap below 1.2 T.
- The layout of `win_det`, `supervisor` and `dll_top` is regenerated (DRC clean, LVS match) and the
  extraction redone. No simulation of the new extraction is recorded.

## What is not established

Real loaded taps and their slew (0026, #41); mismatch beyond MOS and ss (resistors, capacitors,
tt, ff); mismatch of the rising boundary, near-lock band or `a_up` mask; PVT beyond the four
points; the region between 1.2 T and 1.5 T on the periodic bench (only 1.8 T is tested above
1.2 T); closed-loop acquisition and rows 2, 7 and 8; metastability; jitter or power of the added
inverters.
