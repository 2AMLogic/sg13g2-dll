# win_det REF-fall transparency probe (rising TAPH, `b_up` low)

**PROBE, not a graded spec result.** Three single-corner sweeps (the reduced
set of `sim/corners.json`, which "is never a recorded result"); the 45-corner
grade is #41's. Simulated, never measured.

**Result.** With a rising TAPH crossing the REF-fall master/slave overlap of
`win_det.XBUP` (`dffr_fast`), and with `a_up` and `a_dn_n` held high so that
`XNO` is not masked, `b_up` never leaves the millivolt level at ss, tt or ff,
and `over` never rises above 0.17 mV. No unit shows a feedthrough excursion.
This bounds the hazard at the offsets and corners below. It does not remove it.

## Question (PR #211, Judge F1 / EE F1-F2)

`dffr_fast` gates its master with `ckb` (one `inv_lv` from CK) and its slave
with `ckd` (two). At every REF fall the master re-opens before the slave
closes. The earlier evidence (`../20261203T171313Z-near-lock/record.md`)
measured the overlap at ss, d = T, where `b_up` was already high and the low
`a_up`/`a_dn_n` masked it, so it could not show a low-to-high feedthrough. This
probe supplies the missing direction: TAPH rising through the overlap, `b_up`
low, `XNO` unmasked, at tt and ff as well as ss.

## Method

- Deck `decks/refall.spice` = `design/netlist/supervisor.spice` (committed export,
  SHA-256 `567be887ad74152b5b9991f6b93573106e341e03bed6110ba552b5f68613a884`,
  verbatim) + a probe body that drives the committed `win_det` directly.
  REF is the smoke bench clock (1 ns period, 30 ps edges; 50 % falls at
  1.015 ns + k).
- TAPN is high across every REF rise and low across every REF fall, so
  `a_up` = 1 and `a_dn` = 0 (`a_dn_n` = 1) at every cycle: the over_n NAND is
  enabled by both of its other inputs. Measured minima over the scoring window:
  `a_up` ≥ 1.04 / 1.15 / 1.27 V and `a_dn_n` ≥ 1.04 / 1.15 / 1.26 V at
  ss / tt / ff.
- TAPH is a periodic pulse that rises DELTA after each REF fall (50 % points)
  and falls 300 ps later, so it is low at every REF rise (`b_up` samples low:
  the steady state) and rises through every REF-fall overlap. DELTA is swept by
  alter of `Vdelta`: -60, -40, -30, -20, -10, 0, 10, 20, 30, 40, 60, 80,
  100 ps (13 units per corner). Scoring window 3.0-6.0 ns (three REF falls,
  past start-up).
- Corners (one request each, `requests/refall_{ss,tt,ff}.request.json`): ss
  `mos_ss` 1.08 V 125 C; tt `mos_tt` 1.20 V 27 C; ff `mos_ff` 1.32 V -40 C. SG13G2
  v0.3.0 `cornerMOSlv.lib`, typical resistors, ngspice 47, `1p 6.2n`.
- Run through the batch fleet (`klt sim ... --backend batch --wait-for-capacity
  600`), jobs `klt-sim-04da968feec3` (ss), `klt-sim-9f2b93755a8e` (tt),
  `klt-sim-32507e10fe31` (ff); all 39 units `pass` (no grading limits are set,
  so `pass` means the run completed). One local single-unit run at ss DELTA = 0
  validated the deck before submission. Envelopes, requests, decks and the
  elaborated corner decks are archived here.
- The overlap column is `t(ckd fall) - t(ckb rise)` at the same REF fall,
  half-rail crossings of `xwin.xbup.ckb` / `ckd`.
  Alignment (to recover the table from the stored crossings): all three
  requests take the fourth `ckb` rise and the third `ckd` fall, so add the 1 ns
  period to the `ckd` fall before subtracting. At ss DELTA = 0 the stored times
  4.07738 ns (`ckb`) and 3.11832 ns (`ckd`) give (3.11832 + 1.0) - 4.07738 =
  0.04094 ns, i.e. the 40.94 ps overlap (`ckb` rises first).

## Result table

`bup_max` / `bup_min` are over the scoring window; half rail is 0.54 / 0.60 /
0.66 V. `qm_max` is the peak of the master's `qm` node over the scoring window (it shows
the master sees TAPH somewhere in the window; it does not locate a master
transition inside the overlap).

| corner | DELTA (ps) | overlap (ps) | `bup_max` (mV) | `bup_min` (mV) | `over_pk` (mV) | `qm_max` (V) |
|---|---|---|---|---|---|---|
| ss | -60 | 40.3 | 9.50 | -11.10 | 0.154 | 0.783 |
| ss | -20 | 40.3 | 9.55 | -10.87 | 0.163 | 1.018 |
| ss | 0 | 40.9 | 9.63 | -10.57 | 0.149 | 1.117 |
| ss | 10 | 40.8 | 9.64 | -10.28 | 0.149 | 1.130 |
| ss | 20 | 40.9 | 9.64 | -9.86 | 0.153 | 1.137 |
| ss | 40 | 43.9 | 9.60 | -8.66 | 0.156 | 1.142 |
| ss | 60 | 42.9 | 9.55 | -7.45 | 0.156 | 1.142 |
| ss | 80 | 40.1 | 9.42 | -10.99 | 0.156 | 1.147 |
| ss | 100 | 40.2 | 9.00 | -17.44 | 0.156 | 1.154 |
| tt | -60 | 24.0 | 11.54 | -13.60 | 0.129 | 1.273 |
| tt | -10 | 24.0 | 11.65 | -13.56 | 0.137 | 1.273 |
| tt | 0 | 24.1 | 11.60 | -13.46 | 0.125 | 1.273 |
| tt | 30 | 26.3 | 11.56 | -13.36 | 0.134 | 1.273 |
| tt | 60 | 23.8 | 11.05 | -12.89 | 0.128 | 1.273 |
| tt | 100 | 23.8 | 10.67 | -10.05 | 0.132 | 1.271 |
| ff | -60 | 16.1 | 14.77 | -16.77 | 0.153 | 1.396 |
| ff | -10 | 16.1 | 14.90 | -16.75 | 0.154 | 1.396 |
| ff | 0 | 16.1 | 14.78 | -16.57 | 0.154 | 1.396 |
| ff | 20 | 17.4 | 14.76 | -16.55 | 0.156 | 1.396 |
| ff | 60 | 16.1 | 13.89 | -16.52 | 0.155 | 1.396 |
| ff | 100 | 16.0 | 13.69 | -15.99 | 0.151 | 1.396 |

All 13 offsets per corner are in `refall_{ss,tt,ff}.envelope.json`; the rows above
are a selection that spans the sweep and includes each corner's maximizing offset
(+10 ps at ss, -10 ps at tt and ff). Worst over all 39
units: `bup_max` 9.64 mV (ss, DELTA 10 ps) / 11.65 mV (tt, -10 ps) / 14.90 mV
(ff, -10 ps), `over_pk` 0.166 / 0.137 / 0.156 mV.

## Reading

- **No feedthrough excursion at any swept offset.** The worst `b_up` peak is
  14.9 mV against a 0.66 V half rail at ff, and `over` peaks at 0.17 mV. The
  `b_up` peak does not grow with DELTA: DELTA = -60 ps (TAPH rises before the
  master re-opens, so no overlap interaction is possible) gives 9.50 / 11.54 /
  14.77 mV, within 0.15 mV of each corner's worst value. The few-millivolt
  level is the cell's steady-state ripple, not a feedthrough.
- **The probe does reach the master.** `qm_max` rises from 0.78 V at DELTA -60 ps
  to 1.15 V at +100 ps at ss as TAPH arrives later relative to the master's
  open window (the TAPH rise moves 160 ps later across the sweep), so TAPH is being passed into the master across the sweep;
  it does not reach the slave output.
- **The overlap shrinks with the corner:** about 41 ps at ss, 24 ps at tt,
  16 ps at ff (the ss value reproduces the committed 40.9 ps).

## What this does not show

- It does not remove the overlap. `ckb` still rises before `ckd` falls at every
  REF fall at every corner. The reorder the EE key describes (gate the slave
  enable with CK AND `ckd`) is not made, and DR 0018's wording that moving
  `ckb` off `ckd1` would remove it is withdrawn: `ckd1` and `ckb` are the same
  function of CK.
- Nominal devices only, no Monte Carlo; DELTA resolution is 10 ps below 40 ps and
  20 ps above, so a narrower sensitive window between steps would be missed.
  The overlap is 16-44 ps wide, so each corner has at least one unit inside it,
  but the in-overlap offset is not resolved finer than that.
- Ideal-source TAPH and REF (no `tap_buffer` load or slew), one stimulus shape
  (300 ps pulse, 1 GHz), reduced corner set (three corners of the 45).
- The closed-loop behaviour and the 0.9 T false reset (#321) are separate and
  unchanged.

## Erratum (−60 ps offset)

This supersedes the interaction-free interpretation of the −60 ps row.
Its TAPH pulse rises 60 ps before the REF fall and ends 240 ps after it,
so TAPH is still high when the master reopens and can enter the master
during the overlap. The table and the largest observed peaks still describe
the 39 archived waveforms. The clock order in those runs follows the loaded
paths at the three tested corners. A wider timing bound, including the
turn-off delay of the proposed `CK AND ckd` gate, remains open.
