# win_det TAPH setup re-bracket with the committed `tap_buffer` driving TAPH, and Monte Carlo (issue #389 steps 2 and 3)

**PROBE, not a graded spec result.** Single-corner sweeps at the reduced set of
`sim/corners.json` (ss 1.080 V 125 C, tt 1.200 V 27 C, ff 1.320 V -40 C), SG13G2
v0.3.0 `cornerMOSlv.lib`, ngspice 47, batch fleet (`klt sim --backend batch
--wait-for-capacity 600`). Simulated, never measured. The cell is the current
`dffr_fast` (step 1 rejected the reorder: `../20261210T233400Z-ckb-reorder/record.md`).

## Result

With the committed `tap_buffer` driving `win_det.XBUP.D`, the **ss setup bracket
moves from (70, 80] ps (ideal source) to (99.9, 101.0] ps** at the TAPH pin. The
committed 100 ps no-fault lead sits inside that 1.1 ps bracket: 99.9 ps latches
the stale high, 101.0 ps captures low. **At ss on this bench the 100 ps lead has
no margin and is not cleared**; 0018's "clears by >= 20 ps" holds for the ideal-source
bench only. tt and ff still clear 100 ps. Under mismatch (32 draws at ss) the smallest
passing lead is spread over roughly 94-109 ps, so a large share of draws fail at
100 ps. The lead stays 100 ps; changing it needs a decision record.

## Method

- Deck `decks/setup_tapbuf.spice` (SHA-256 of the staged deck
  `344e377367cf96c3466af2332efb4543f0cdf070e20f3d10ba7477a7ed5507a2`, matches the
  envelope `runner_netlist_closure`) = committed `design/netlist/supervisor.spice`
  (`sha256:567be887ad74152b5b9991f6b93573106e341e03bed6110ba552b5f68613a884`,
  verbatim) + committed `design/netlist/tap_buffer.spice` (verbatim) + the
  `20261123T101910Z-setup` probe body with one change: the ideal TAPH source (30 ps
  edges) drives `XTB tap_buffer` whose `OUT` is the TAPH pin. Everything else is
  unchanged: REF is the smoke clock, REF drives `XIREF` plus the three sampler clock
  pins, TAPN is the 0.8 T copy, `over` carries the `XIPO` inv_lv load. `gen.py`
  regenerates decks and requests.
- `VLEAD` is the **source** lead; the buffer adds a corner-dependent delay (about
  164 ps at ss, 111 ps at tt, 75 ps at ff, falling edge). The **pin lead** is `t_ref_r2 - t_taph_f`
  per unit (50 % crossings), and is the lead quoted below.
- Score: `bup_end` at 2.4 ns against half rail (as in the #195 replay). A unit
  whose `bup_end` is low is "capture low" (pass). `t_bup_r` errors exactly when
  `b_up` never crosses half rail, which is the pass case, so batch status `error`
  on these jobs is that no-crossing observation, not a fault; the tables use
  `bup_end`.
- Sweep step (pin lead): 10 ps for ss (10.1-10.5 ps), tt and ff (10.0 ps), then
  1 ps (1.0-1.1 ps) across the ss bracket.

## Step 2: nominal bracket per corner

| corner | largest failing (ps) | smallest passing (ps) | step | ideal-source bracket (0018) | 100 ps clears? |
|---|---|---|---|---|---|
| ss | 99.9 | 101.0 | 1 ps | (70, 80] | **no** (inside the bracket; 99.9 fails) |
| tt | 59.0 | 69.0 | 10 ps | (40, 60] | yes: passes at 99.0 ps, 30 ps above the smallest passing lead |
| ff | 34.9 | 44.9 | 10 ps | not run | yes: passes at 104.9 ps, 60 ps above the smallest passing lead |

Jobs: ss `klt-sim-aa46254bd58d` (source 40-240 ps: all 21 units fail, pin lead
-126 to +75 ps), `klt-sim-9af84b358c1a` (source 250-450 ps: fails at 85.3 and 95.8,
passes from 106.3), `klt-sim-e35f9215f169` (source 260-270 ps, 1 ps steps);
tt `klt-sim-4b3cdbf2aabf`; ff `klt-sim-1bc924d8a0c8`. Archived in
`setup_tapbuf_<corner>[_ext|_fine].envelope.json/report.json`; `tab.py` prints
the per-unit table. Per-unit corner decks and logs are not archived (the
envelope carries the per-unit measurements); the requests regenerate them.

Fine ss sweep (pin lead, `bup_end`, `bup_max`): 95.8 ps high 1.0782 V; 96.8 high;
97.8 high; 98.9 high; **99.9 high 1.0781 V** (`bup_max` 1.085 V); **101.0 low -47 uV**
(`bup_max` 10.6 mV, `over_pk` 0.53 mV); 102.1 to 106.3 low. At the capture-low leads the largest `b_up` peak is 10.6 mV (ss), 10.7 mV (tt) and
13.6 mV (ff), and the largest `over_pk` 0.53 / 0.69 / 0.84 mV, against half rails
of 0.54 / 0.60 / 0.66 V: no half-rail excursion where capture is low.

## Step 3: Monte Carlo on the ss bracket

`requests/setup_tapbuf_ss_mc.request.json`, job `klt-sim-7cf3a95d8f1f`: a
`monte_carlo` request (not a loop), `process` `mos_ss_mismatch`, **n = 32 draws,
seed 20261211, `vary: mismatch`, `seed_scope: shared`** (draw *k* is the same die at every
lead), 13 source leads 240-300 ps in 5 ps steps (pin leads about 75-139 ps, 5.2-5.5 ps
apart), 416 units. Varied: the `sg13g2_lv_*_mm` MOS mismatch parameters of the
`mos_ss_mismatch` section. Not varied: resistors (the supervisor's rail ladder),
capacitors and the supply. `mc_tab.py` reduces the envelope.

Per draw, the lead brackets are monotonic (no draw passes at a smaller lead and fails at
a larger one) and every draw passes at the highest lead, so each has a bracket
(largest failing, smallest passing]. The grid is 5.3 ps wide, so the smallest passing
lead is known to within one step; the value below is the upper end.

| quantity (n = 32 draws) | min | median | max | mean | sigma |
|---|---|---|---|---|---|
| smallest passing grid lead (ps) | 93.9 | 103.1 | 108.9 | 102.8 | 3.7 |
| largest failing grid lead (ps) | 88.7 | 97.9 | 103.7 | | |

Compare nominal (99.9, 101.0]. **At the committed 100 ps lead, 8 of 32 draws are known
to fail** (largest failing lead >= 100 ps), **6 of 32 pass** (smallest passing lead <=
100 ps), and 18 of 32 have a bracket that contains 100 ps (undetermined at the 5.3 ps
grid). So between 25 % (8/32) and 81 % (26/32) of draws fail at 100 ps. With n = 32 the
mean and sigma are rough (sigma 3.7 ps, n = 32). This is MOS mismatch at one corner only; it
is not a yield figure.

## What this does not show

- The input of `tap_buffer` is an ideal 30 ps source, not the delay line's tap.
  The tap's own slew and its load from the next delay cell are not modelled, so
  the pin edge here is a best case. The real-line tap drive is part of #41.
- The rising-TAPH direction is step 5 (`../20261210T233700Z-tapbuf-rise-hold`).
- ss/tt/ff nominal devices for the brackets, a 5.3 ps grid for the MC,
  no resistor mismatch, no full PVT.
