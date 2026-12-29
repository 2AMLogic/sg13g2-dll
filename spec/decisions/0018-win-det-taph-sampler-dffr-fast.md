# 0018 — Use a local `dffr_fast` for the `win_det` TAPH sampler

- **Status**: proposed — becomes ratified only by the operator's approval and merge of the PR that carries this record. Agents do not approve it or mark anything ratified.
- **Date**: 2026-11-23
- **Decided by**: Builder agent, issue #195 (the remedy follow-up #145/#189/#148 named in `design/NOTES.md`)
- **Consumes**: [0005](0005-false-lock-exclusion.md) (part 3, the over-delay window); [0008](0008-false-lock-argument.md) (the start-up/first-edge mask requirement); [0015](0015-pfd-buffered-lane-output.md) (the 1 GHz target and the shared edge detector stay)
- **Related**: #148 (parent); #189/#193 (the ss setup bracket this remedy answers); #145 (the ss probe that found the failure); #196 (the lock-detector VCTRL sensor, explicitly out of scope here)

## The failure this decision answers

At ss / 1.080 V / 125 C the supervisor held RST high through the 1 GHz smoke
stimulus: the `win_det` sample `b_up` (TAPH sampled by REF, a shared
`dffr_lv`) latched the stale high at the second REF rise, `over_n` asserted
permanently, `set` was held, and the rail time-out never ran
(`sim/supervisor-smoke/results/20261115T185844Z-probe/`). The issue #189 setup
sweep bracketed the cause as a cell-speed failure: at ss the sampler captures
TAPH low only for TAPH-fall-to-REF-rise leads ≥ 110 ps, the no-fault
d = 0.8 T phase provides exactly 100 ps (50 % crossings), and the tt control
needs only (60, 80] ps
(`sim/supervisor-smoke/results/20261121T004400Z-setup/`).

## Decision

**Replace exactly one instance: `win_det.XBUP` (and only it) instantiates the
new `dffr_fast`.** The shared `dffr_lv`, every leaf it is built from, and every
other `dffr_lv` consumer — `win_det`'s own `a_up`/`a_dn`, the `timeout_cnt`
stages, `refmask`'s enable flop, the `lock_detector` samplers and counter —
are untouched. The regenerated exports are the references for the updated
supervisor and top-level layout checks. [LVS results](../../layout/README.md#dll_top-assembly-issue-367)
This follows the locality pattern of `srlatch_fast`/`srlatch_buf` (0011/0015): a shared
cell is never resized in place for one consumer; a named variant is.

`dffr_fast` (defined in `design/tools/cells.py`, generated, not hand-drawn) is
the `dffr_lv` master/slave topology with the same ports and rising-edge
assignment. It combines two changes.

1. **The D=0 (TAPH-fall) master path is scaled 2x.** The path that lost the
   ss race is `D -> XID -> XRM -> XQMB -> XQM` (+ master-loop regen) racing
   the cut-off `CK -> XIC -> ckb-side`: exactly its stages are scaled — `XID`
   `inv_lv` -> `inv2x_lv`, `XRM`/`XQM` `nand2_lv` -> `nand2x_lv`, `XQMB`
   `nand3_lv` -> the new `nand3x_lv` (P 2 µm / N 3 µm, beside the issue #113
   2x family). `XIC`, `XSM` and the slave gates keep their original sizes.
   When `ckb` is low, the series devices in `XSM` and `XRM` isolate the
   opaque master from `D`. As in `dffr_lv`, `CLRB` clears both latches.
2. **The slave is clocked through one `inv_lv` pair (`XD1`/`XD2` -> `ckd`).**
   The pair delays slave enable on REF rise to give the master time to resolve.
   The figures reported for the intermediate sizing without the pair are
   **unverified design observations**, including the comparison in the
   [setup record](../../sim/supervisor-smoke/results/20261123T101910Z-setup/record.md).
   No intermediate deck, request or result accompanies the reported ss peaks
   of 0.92 V at `b_up` and 0.62 V at `over` at 100 ps lead, or the 144
   `set` crossings in the full supervisor. The committed
   replays below exercise both changes together. At ss and 100 ps lead,
   `b_up` peaks at 8.7 mV and `over` at 0.51 mV. In the full-supervisor probe,
   `set` crosses once per stimulus event.

### What moves the setup bracket

The 30 ps shift is the difference between the smallest passing ss leads
(110 and 80 ps). The sweep compares two complete cells. **This record does
not credit the shift to the 2x D-path scaling, and it does not rank the
candidate causes.** In the netlist, `dn` and `rm` scale driver and receiver
together (2.0 -> 4.0 and 2.5 -> 5.0 µm), so those two stages stay near
self-loaded. `qm` and `qmb` do not: each also drives unscaled slave gates, so
load per unit of drive falls from 5.0 to 3.75 µm (`qm`) and from 4.0 to 3.0 µm
(`qmb`). Faster master regeneration and a later master cutoff (the `ckb` load
rises from 4.5 to 6.5 µm on an unchanged `XIC`) are both plausible, and the
same before/after run also changes the slave clock. Their shares of the 30 ps
are **unresolved**; no run separates them. Gate widths alone do not determine
how much faster the data propagates.

There is a second way to win the setup race. The unchanged `XIC` drives
4.5 µm of gate width on `ckb` in the shared cell and 6.5 µm in the variant.
If a later master cutoff contributes, it can accept data closer to REF rise
while requiring the old data to remain stable longer *after* REF rise (setup
bought with hold). A rising TAPH then
has the short `XSM → XQM` path into a still-open master. The delayed slave
can also give the master longer to resolve before its state appears at Q.
The replays do not separate data-path delay, clock cutoff and slave enable.
The −50 ps control changes TAPH from high to low after REF rise. It tests
one polarity at one offset and gives no rising-data hold-time bound.

### Falling-edge transparency

On REF rise, the shared cell enables its slave directly from CK while the
master is still closing through `XIC`. The variant delays slave enable
through `XD1 → XD2`. On REF **fall**, the master can reopen when `ckb`
rises while the slave is still enabled until `ckd` falls. These are one-
and two-inverter paths with different loads. Feedthrough depends on whether
a change can propagate through the master (for rising D, `XSM → XQM`)
and reach the slave before it closes. Counting inverters gives no timing
margin across corners. Further sizing or a different load changes that race.

At the 100 ps lead, the setup replay's 1.3–2.4 ns peak window spans a REF
fall, but its **single** TAPH pulse has already fallen and stays low.
The 8.7 mV ss and 10.6 mV tt peaks bound that stimulus. The periodic
0.8 T / 1.8 T supervisor probe records five `set` crossings at each
corner, one per stimulus event. At d = T, TAPH rises at REF fall. A
falling-edge excursion check there tests a different data transition.

### Nominal over-delay window and tested phases (0005 part 3)

The predicate `OVER = b_up & a_up & ~a_dn` gives the ideal window
d in (1.5 T, 2 T). `a_up` and `b_up` use the rising REF edge, and `a_dn`
uses the falling REF edge via `refb`. Although `XAUP` and `XBUP` share REF at
their clock pins, each has its own `XIC` inverter and local `ckb` net.
Only `XBUP` has the additional `ckb` load discussed above.

At ss and tt the full-supervisor probes release RST at d = 0.8 T and assert
it for the fault at d = 1.8 T. The setup sweep brackets capture for a
**falling** TAPH. The effective aperture for a **rising** TAPH near 2 T and
the physical window boundaries remain uncharacterized. Immediately below T,
TAPN rises before REF rise by T − d and TAPH falls before it by (T − d)/2.
If `a_up` captures high and `a_dn` captures low while `b_up` still holds a
stale high, all three terms enable OVER at a nominally legal delay. At
d = 0.9 T these leads are 100 and 50 ps. The single-pulse setup sweep holds
TAPN at its 0.8 T phase, so it cannot locate the full predicate's boundary.

**The full supervisor falsely asserts RST at 0.9 T** in the new ss probe
with both taps moving. In two settled periods, `b_up`, `a_up` and
`a_dn_n` all stay high. OVER and RST each stay above 1.079 V. The shared-cell control also falsely holds RST high at
0.9 T. At exactly T, `a_up` and `a_dn_n` stay low and mask the high `b_up`. At REF fall,
`ckb` rises 40.9 ps before `ckd` falls (half-rail crossings). This clock
overlap and the false reset at 0.9 T are separate observations. The latter
is a sustained stale sample. At 0.8 T, `b_up` stays below 9.5 mV through
two full clock periods, including both falling edges. These observations
leave the continuous acquisition range and hold-time limits open.
[Slow-corner phase probe](../../sim/supervisor-smoke/results/20261203T171313Z-near-lock/record.md).

Relative to the #145
tt control, RST asserts 68 ps later for the over-delay fault and releases
34 ps later. Both times fall within the committed smoke-gate limits.

### Scope: a margin step, not the remedy for 0005 part 3

0005 part 3 remains open. Falling TAPH leads REF rise by (T − d)/2,
which goes to zero as d approaches T.
The setup deck fixes TAPN and varies one falling TAPH edge, so it brackets the
sampler, not the supervisor. Converting the sampled bracket endpoints with
(T − d)/2 gives **isolated-bench phase equivalents**: at ss, 80 ps passes
(0.84 T) and 70 ps fails (0.86 T). At tt, 60 ps passes (0.88 T) and 40 ps
fails (0.92 T). The conversion cannot establish which
other phases make RST assert, because the periodic deck moves both taps and
scores the full predicate. At the tested ss phases, the variant keeps RST low
at 0.8 T and T, holds it high at 0.9 T, and asserts it at the
1.8 T fault. Both cells hold RST high at 0.9 T. For x = T − d, stale-high
`b_up` can assert OVER only where `a_up` captures TAPN high at lead x and
`a_dn_n` is high. A faster TAPH sampler could confine its stale-high range
to phases masked by `a_up`. The ordering of the capture boundaries and
the extent of the false-reset band remain open in #321 and #389.

Consequence for acquisition: 0005 parts 1 and 2 start at minimum delay and
ramp d up through T. If that ramp enters the false-reset band, the latch
`XLAT` stores RST and VCTRL rails. `set` is combinational, `set = OVER OR pt OR
!EN`, and the latch clears on `nhi AND !set`. A restart therefore needs the set
inputs to deassert while `nhi` is high: sustained OVER inhibits the clear even
if VCTRL reaches the high rail. At 0.9 T the restart is conditional on that, not
guaranteed. This record leaves closed-loop acquisition at ss open. The false reset at 0.9 T
can prevent acquisition, and #321 tracks that failure.
A latched rail reset at a legal delay is the park 0005/0008 exist to
exclude. The cell is landed as a **disclosed margin step** that moves the
d = 0.8 T no-fault phase from failing to passing; it is not evidence that
part 3 is met.

**Reconciliation with sg13g2-pll DR-012.** DR-012 met the same split
(isolated-deck bracket improves, in-situ behaviour does not close) by
recording that width sizing does not close and keeping the branch open.
This record departs only in that the resized cell is landed, because it
measurably restores release at 0.8 T and its blast radius is one instance
(`win_det.XBUP`); like DR-012 it keeps the parent requirement open and
claims no closure. If #321 shows that the band cannot be removed by this
cell family, the structural alternatives (a sampling point not tied to
(T − d)/2, or a different OVER predicate) belong in a superseding record,
not further sizing here.

### Why first-edge masking (0008) is preserved

`refmask` is untouched — its `XEN` flop is the shared `dffr_lv`, `RSTB`-cleared
and clocked on the falling REF edge, exactly as 0008 requires. Both mask gates
(`d_mask0`, `d_mask_timeout`) pass on the revised netlist at tt (evidence
below).

### What 0015 keeps

The 1 GHz target stands (the remedy is sized against the 1 GHz smoke
stimulus); the shared `edgedet` one-shot is untouched — and is now
*exercised* at ss on the live `to` -> `pt` -> `set` -> RST path, which the
#145 failure had starved of an edge (the ss one-shot width on this load:
189 ps, vs 118.5 ps at tt in #145).

## Evidence (simulated, never measured)

The November 23 replays used the revised `design/netlist/supervisor.spice`
(`sha256:567be887ad74152b5b9991f6b93573106e341e03bed6110ba552b5f68613a884`;
the envelopes' `netlist_identity` hashes the staged decks — the sweep deck
`sha256:f9909bb81b0dab0e96084eb919cb6988e6e1d9d3ed9724fb47a435524869b3f1`,
the probe and smoke decks
`sha256:5789b6699877ab8a7258142e3676d357ea05bc9792290a87ee4a08fc05cc476b`),
ngspice 47, batch backend for the setup and two-unit probe, local backend
for the tt smoke, reduced-set corners only (never a graded result; the
45-corner grade is #41's):

1. **Setup sweep replay**
   (`sim/supervisor-smoke/results/20261123T101910Z-setup/`, jobs
   `klt-sim-dd632feb59ff` ss / `klt-sim-45666f940182` tt): the ss bracket
   moves from (100, 110] ps to **(70, 80] ps** — largest failing 70 ps,
   smallest passing 80 ps — so, **at d = 0.8 T on this bench only**, the committed 100 ps
   no-fault lead clears the ss requirement by ≥ 20 ps **on that bench**.
   The 20 ps is the gap from the 100 ps ideal-source lead to the smallest
   passing ss sweep point, 80 ps. This bench uses ideal 30 ps edges at ss and
   tt with 10 ps sweep resolution near the ss bracket. The lead with a real
   tap buffer driving the larger TAPH load (4.0 -> 5.5 µm of summed gate
   width), and the sensitivity to mismatch, remain unknown. tt moves from
   (60, 80] to (40, 60] ps. At the
   100 ps operating point: capture low at both corners with no half-rail
   excursion (`bup_max` 8.7 mV ss / 10.6 mV tt; `over_pk` 0.51 / 0.68 mV).
   The -50 ps control (TAPH falls after the edge) still captures high at both
   corners.
2. **Two-unit probe replay**
   (`sim/supervisor-smoke/results/20261123T101910Z-probe/`, job
   `klt-sim-7e0b469a052b`): the issue #145 comparison request verbatim on the
   revised deck. ss: RST runs the full expected sequence (release 3.817 ns,
   over-delay assert 26.160 ns at the 1.8 T fault, release 51.802 ns, time-out
   assert 83.137 ns, release 83.257 ns); `b_up` low through the no-fault
   window; `set` crosses exactly once per stimulus event. tt control: its
   committed sequence reproduced. Both units pass.
3. **tt smoke gates**
   (`sim/supervisor-smoke/results/20261123T103022Z-smoke/`): all six gates
   pass on the revised netlist, including `d_mask0` 1.026 ns and
   `d_mask_timeout` 0.951 ns.

## Review findings left open (EE key, head 453069e)

These need new simulation, which this revision does not add. Each is open work,
not closed by this record:

- **REF-fall transparency.** The relative timing depends on the loaded
  `CK → XIC → ckb` and `CK → XD1 → XD2 → ckd` paths. The
  [REF-fall probe](../../sim/supervisor-smoke/results/20261208T034312Z-refall/record.md)
  shows `ckb` rising before `ckd` falls at all 13 offsets (−60 to +100 ps)
  at ss, tt and ff with `b_up` initially low and `a_up`/`a_dn_n` high.
  At zero offset the overlap is about 41, 24 and 16 ps, respectively.
  The largest simulated `b_up` peak is about 14.9 mV, and OVER stays below
  0.17 mV in all 39 runs. The [−60 ps offset](../../sim/supervisor-smoke/results/20261208T034312Z-refall/record.md#erratum-60-ps-offset)
  still holds TAPH high through the overlap. The probe uses nominal devices,
  ideal-source TAPH and 10–20 ps offset steps. Gating the slave enable with
  `CK AND ckd` is a candidate follow-up. Its turn-off delay must be included
  when checking whether the slave closes before the master opens.
- **Re-bracket the setup lead with a real `tap_buffer` driving TAPH**, before any
  headroom figure is quoted.
- **Near-lock evidence is one corner.** The periodic phase probe is ss/1.080 V/125 C
  at four phases 0.1 T apart. It locates neither edge of the false-reset band.
  "Restores release" holds in situ at one phase (0.8 T) at that corner only;
  no tt or ff periodic probe exists.
- **Monte Carlo** on the setup bracket. Mismatch sensitivity is unknown.
  The 20 ps difference and the sweep spacing describe the nominal bench.
- **Hold bound** for a rising TAPH through the REF edge, the direction the OVER
  predicate needs near d = 2 T. The -50 ps control tests one polarity at one offset.

### Addendum 2026-12-10 (issue #389): simulated results for the five findings

Every number is simulated, never measured, at the reduced-set corners
(ss 1.080 V 125 C, tt 1.200 V 27 C, ff 1.320 V -40 C), nominal devices unless
stated. None changes a `spec/` row or a gate limit, and none changes the cell.

1. **Reorder `ckb` off `ckd1`: rejected, a no-op.** `ckb` is already driven by its
   own `XIC` from `CK`; `ckd1` only feeds `XD2`; both are `!CK` through one `inv_lv`.
   No reorder removes the overlap (about 41 / 24 / 16 ps at ss / tt / ff, refall
   record). Slave gating with `CK AND ckd` stays a named candidate and is not made here.
   [Record](../../sim/supervisor-smoke/results/20261210T233400Z-ckb-reorder/record.md).
2. **Setup re-bracket with the committed `tap_buffer` on TAPH** (ideal 30 ps source into
   the buffer; pin leads). Largest failing / smallest passing lead: **ss (99.9, 101.0] ps**
   (1 ps step), tt (59.0, 69.0] ps and ff (34.9, 44.9] ps (10 ps step). The ideal-source
   brackets were (70, 80] ps ss and (40, 60] ps tt. **Nominal ss capture at
   100 ps remains unresolved** between the fail at 99.96 ps and pass at 100.99 ps.
   The 20 ps headroom in Evidence item 1 applies to its ideal-source bench.
   The buffered tt and ff brackets both put 100 ps above the first passing lead.
3. **Monte Carlo at ss** (`monte_carlo`, `mos_ss_mismatch`, n = 32, seed 20261211,
   `vary: mismatch`, `seed_scope: shared`, MOS mismatch only): smallest passing lead
   (5.3 ps grid, upper end of each bracket) min 93.9 / median 103.1 / max 108.9 ps,
   mean 102.8 ps, sigma 3.7 ps (n = 32). At 100 ps the original grid gives
   8 fail, 6 pass and 18 unresolved. Pooling three same-seed refinement shards
   provisionally gives **12 fail, 11 pass and 9 unresolved** (12 to 21 failures
   if the builds agree). The original and refinement ngspice 47 binaries
   differ, and the planned replay at a common source lead is still open in #509.
   These counts cover MOS mismatch at ss.
   [Record](../../sim/supervisor-smoke/results/20261210T233500Z-tapbuf-setup/record.md)
   (steps 2 and 3).
4. **tt and ff periodic near-lock** (d = 0.80-1.20 T in 0.05 T steps, one grid, ideal
   sources): RST is sustained at **0.95 T only** at both corners (lowest = highest = 0.95 T),
   released at every other d including 0.80 T and 0.90 T. The edges lie in the 0.05 T
   cells (0.90, 0.95) T and (0.95, 1.00) T. ss is #321's.
   [Record](../../sim/supervisor-smoke/results/20261210T233600Z-nearlock-ttff/record.md).
5. **Rising TAPH through the REF rise** (tap-buffer driven, 10 ps steps): the latest
   rise still captured high is at pin offset -75.2 ps ss, -38.8 ps tt, -32.2 ps ff; the first
   not captured is -65.2 / -28.8 / -22.2 ps. Where `b_up` stays low its peak is at most
   15.0 / 11.6 / 20.4 mV against half rails of 0.54 / 0.60 / 0.66 V, out to +173 / +110 /
   +77 ps after the REF rise. The rising direction needs less lead than the falling one at
   every corner.
   [Record](../../sim/supervisor-smoke/results/20261210T233700Z-tapbuf-rise-hold/record.md).

### Review clarification, 2026-12-29

At 1 GHz and the legal delay `d = 0.8 T`, the falling TAPH edge leads REF by
`(T − d)/2 = 100 ps` for evenly spaced taps and 50% duty. That is the time the
sampler has to capture low. Allowing a longer required setup time would leave
this phase unprotected. Keep 100 ps as the acceptance criterion. Positive
nominal ss margin remains unverified on the buffered bench, and the original
grid alone establishes at least 8 misses among the 32 mismatch draws.

Issue #389 uses the three reduced corners to compare the buffered setup
probe with the ideal-source results at ss and tt and add an ff point. Decision 0001 reserves the full 45-corner matrix
for grading. On the sampling REF rise,
`XIC` pulls `ckb` **low** to close the master. Its PMOS pulls `ckb` high on
REF fall. The buffer and the master data path each contain both device types,
so the slow-N/fast-P (`mos_sf`) setup bracket requires simulation. Its result
at 1.08 V / 125 °C is open. The ss result bounds only the three corners tested.
The deterministic control (mismatch off, `mos_ss`, same 32 draws) repeats
identically across draws at 260 ps (capture high) and 270 ps (low) source lead.
T1 items 5 and 6 remain unmet.

Still open at 100 ps are the nominal ss result, the cross-build replay and
the exact mismatch failure count. Issue #509 tracks all three and the lead
decision. Mismatch beyond MOS and ss, the rising-TAPH hold bound near 2 T,
real tap slew and loading (#41), and the false-reset band edges between the
0.05 T grid points (ss bound in #321) remain open. The rising-edge probe above brackets
capture for a single transition with nominal devices. The near-lock sweep
varies tap delay at a fixed 1 GHz. Closed-loop acquisition at the five row 2
input frequencies and the row 7 enable-to-lock time still need their own runs.

**Update 2026-12-29 (#509):** nominal ss capture fails at a 100.01 ps pin lead. The lead
stays and the sampling path must change; see [0029](0029-taph-100ps-lead-stays-cell-changes.md).

## Costs and what is not established

`XBUP` grows from 10 to 12 leaf instances. The following sums count transistor
gate widths driven directly by each `XBUP` input in `design/netlist/supervisor.spice`.

| Input | `dffr_lv` | `dffr_fast` |
|---|---|---|
| TAPH (`D`) | `XID` 1.5 + `XSM` 2.5 = **4.0 µm** | `XID` 3.0 + `XSM` 2.5 = **5.5 µm** |
| REF (`CK`) | `XIC` 1.5 + `XSS` 2.5 + `XRS` 2.0 = **6.0 µm** | `XIC` 1.5 + `XD1` 1.5 = **3.0 µm** |

`XID` accounts for the entire 1.5 µm increase on TAPH. The wider `XQMB`
(`nand3x_lv`) sits inside the master. On the clock path, `ckd1` drives
`XD2`, and `ckd` drives `XSS` and `XRS`. Effective input capacitance and
slew with a real tap buffer require separate characterization. The smoke
bench drives TAPH and REF with ideal sources. The real-line tap-buffer
drive is part of #41.

- **Limits of the November 23 replays**: the relative contributions of the 2x D-path scaling,
  heavier `ckb` loading and delayed slave enable to the 30 ps shift; rising-TAPH
  feedthrough with `b_up` low beyond the REF-fall probe's limits (nominal
  devices, offset steps of 10-20 ps, ideal drive; the overlap itself remains); mismatch spread (no Monte Carlo run — the bracket is a
  nominal-corner bracket); hold-time behaviour of `b_up` (TAPH rising through
  the REF edge — the direction the window needs at d near 2 T); falling-edge
  feedthrough with real tap slews and mismatch (#213); the ff
  reduced-set corner and full PVT (#41); the closed loop (`sim/false-lock`
  bench); the (2 T, 3.5 T) coverage gap (unchanged by this record); that the
  a_up/a_dn samplers (unchanged cells) meet their own margins at ss.
- This record changes no `spec/` row and no gate limits; the smoke request
  `sim/supervisor-smoke/requests/sup.request.json` is untouched (its gates
  pass un-re-derived).
