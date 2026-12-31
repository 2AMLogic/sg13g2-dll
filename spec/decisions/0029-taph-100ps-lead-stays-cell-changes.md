# 0029 — The 100 ps TAPH lead stays; the `win_det` sampling path must change

- **Status**: proposed — becomes ratified only by the operator's approval and merge of the PR that carries this record.
- **Date**: 2026-12-29
- **Decided by**: Builder agent, issue #509
- **Consumes**: [0018](0018-win-det-taph-sampler-dffr-fast.md)
- **Evidence**: [sim/supervisor-smoke/results/20261229T193656Z-taph-100ps](../../sim/supervisor-smoke/results/20261229T193656Z-taph-100ps/record.md). Simulated, never measured.

## Decision

**Keep 100 ps as the required lead. Change the cell or sampling path, not the lead.** The
change is tracked in #511; this record changes no `design/` cell, `spec/` row or gate limit.

## Basis

At ss / 1.080 V / 125 C with the committed `tap_buffer` on TAPH:

- **Nominal:** stale high at a 100.01 ps pin lead. The committed cell misses 100 ps.
- **MOS mismatch** (32 shared draws, seed 20261211): at 100 ps, **14 fail, 9 pass,
  9 unresolved** (draws 0, 1, 9, 14, 15, 18, 21, 22, 31), so **14–23 failures**.
  The printed 100.00 ps leads for draws 14, 18, 21 and 22 leave the exact side of
  the limit uncertain. This is not a yield.

The lead is not a free parameter. At 1 GHz and the legal delay `d = 0.8 T`, falling TAPH
leads REF by `(T - d)/2 = 100 ps` (0018, review clarification). A longer required lead would
leave that phase unprotected.

## Consequences

- `dffr_fast` remains in place as the disclosed margin step of 0018; it does not meet the
  100 ps criterion at ss.
- The replacement needs margin below 100 ps across mismatch, not only a nominal pass.

## Addendum, 2026-12-31: mismatch count settled

The nine open draws are now decided. At 100 ps the 32 shared draws (seed 20261211) give
**16 fail, 16 pass, 0 unresolved**: a simulated sample result at ss / 1.080 V / 125 C, not a
yield. This replaces the 14–23 bound under "Basis". The decision, the 100 ps lead and all
spec and gate limits are unchanged.

Evidence: [sim/supervisor-smoke/results/20261231T214338Z-taph-100ps-settle](../../sim/supervisor-smoke/results/20261231T214338Z-taph-100ps-settle/record.md).
