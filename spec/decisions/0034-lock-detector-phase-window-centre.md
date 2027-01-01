# 0034 — Move the lock detector's phase window onto ±20 ps for the 100 ps input edge

- **Status**: proposed — becomes ratified only by the operator's approval and merge of the PR that carries this record.
- **Date**: 2027-01-01
- **Decided by**: Builder agent, issue #556
- **Consumes**: [0031](0031-lock-detector-slow-ramp-release.md) (the committed detector); [0007](0007-rail-1p2v-thin-oxide.md) (row 12 accepted); `design/NOTES.md`, "Not met / not established"
- **Evidence**: [sim/lock-detector-smoke/results/20270101T082402Z-phasewindow](../../sim/lock-detector-smoke/results/20270101T082402Z-phasewindow/record.md). Schematic simulations of the standalone detector at 1 GHz and the three reduced corners, never measured.

## Decision

1. **Row 12 and the Locked predicate do not change.** No tolerance, count or lag is relaxed.
2. **The detector's phase window moves earlier by 24 to 55 ps at every corner**, so that a
   static error anywhere in −20 to +20 ps is accepted at tt, ss and ff with the spec's
   100 ps REF edge and with either a 30 ps or a 100 ps TAPN edge. The target is the middle
   of that range, about 40 ps.
3. **The shift is made on the TAPN side, ahead of both samplers.** The REF inverter pair
   stays and the four-inverter TAPN copy keeps its length.
4. **The circuit change is separate work and is accepted by this sweep.** Re-run
   `sim/lock-detector-smoke/window_probe.py` on the changed netlist at the same corners
   and edges. It passes when every tested offset from −20 to +20 ps is accepted in all six
   cases and each boundary, bracketed to 1 ps, lies at least 10 ps outside ±20 ps.
5. **The window is not narrowed here.** The clause "`LOCK` = 1 ⇒ the predicate held" stays
   not met, as `design/NOTES.md` already records.

## Why

With the 100 ps REF edge the accepted range starts too late. Early and late boundaries are
bracketed to 1 ps; ss = `mos_ss` / 1.08 V / 125 °C, tt = `mos_tt` / 1.20 V / 27 °C, ff =
`mos_ff` / 1.32 V / −40 °C.

| corner | TAPN edge (ps) | accepted e (ps) | not accepted inside ±20 (ps) | shift that puts ±20 inside (ps) |
|---|---:|---|---|---|
| tt | 30 | 0 to +129 | −20 to −1 | 20 to 109 |
| tt | 100 | −17 to +113 | −20 to −18 | 3 to 93 |
| ss | 30 | −15 to +186 | −20 to −16 | 5 to 166 |
| ss | 100 | −34 to +171 | none | −14 to 151 |
| ff | 30 | +4 to +89 | −20 to +3 | 24 to 69 |
| ff | 100 | −15 to +75 | −20 to −16 | 5 to 55 |

The last column is (lowest accepted e + 20) to (highest accepted e − 20): the amount by
which both boundaries must move earlier for −20 and +20 ps to be accepted. The six ranges
share 24 to 55 ps. At 40 ps the two tightest cases keep 16 ps (ff, 30 ps edge, early side)
and 15 ps (ff, 100 ps edge, late side).

With the 30 ps edge, ff rejects zero error and tt accepts it with 1 ps to spare. In both,
`s2_n` pulses on every cycle, `good` stays below 0.2 VDD and `LOCK` stays low through the
128-cycle deadline. So `LOCK` can stay low with the predicate holding, which row 12 does
not allow.

The cause is in the same archive. The two REF inverters, driven by the 100 ps edge and
loaded by both samplers, take 81 to 86 ps at ff, 112 to 116 ps at tt and 160 to 164 ps at
ss. The four TAPN inverters, driven by a 30 ps edge, take 79 to 84, 113 to 118 and 175 to
181 ps. The sampling clock therefore arrives with the delayed TAPN copy, not halfway
through it, and the early boundary lands within 3 ps of the difference of the two delays.

## Alternatives

| change | simulated basis | outcome |
|---|---|---|
| Remove the REF inverter pair | It adds 81 to 86 ps at ff | Moves the window earlier by more than the 55 to 69 ps ff allows; +20 ps would be rejected. Not proposed. |
| Lengthen the TAPN copy beyond four inverters | Accepted span is 85 to 205 ps against the predicate's 40 ps | Moves only the early boundary and widens the window. Not proposed. |
| Delay TAPN ahead of both samplers | Half the four-inverter delay at a 30 ps edge is 40 to 42 ps (ff), 57 to 59 ps (tt), 88 to 90 ps (ss) | Each lies inside its own corner's range for both edges. One `inv_lv` pair is the first candidate. |
| Shorten the REF path without removing it | Not simulated | Not ruled out. It raises the REF pin load. |
| Relax row 12 or the predicate to the window | — | Not proposed. The spec is not changed to fit the circuit. |

The shift ranges assume both boundaries move by the delay added. An inverter pair also
reshapes the TAPN edge the samplers see, and a 100 ps TAPN edge slows the pair itself, so
the table ranks candidates and does not predict the result. Point 4 is the test.

## Consequences

- The accepted range still reaches beyond ±20 ps after the move. Shifting each simulated
  range by 40 ps gives −40 to +89 ps at tt, −55 to +146 ps at ss and −36 to +49 ps at ff
  for the 30 ps edge. This is arithmetic on the table, not a simulation.
- **Re-centring cannot meet both row-12 clauses at every corner.** The accepted span at ss
  is 2.3 to 2.4 times the span at ff (201 against 85 ps, 205 against 90 ps). A window set
  by inverter delays that covers 40 ps at ff is therefore wider than 90 ps at ss. Meeting
  "asserted only when locked" needs a window whose width does not track gate delay. That
  is a separate decision.
- TAPN drives one gate input through the added delay in place of three (`XT1` and the two
  data gates of `XS1`). T8's extracted load changes and must be re-read.
- The detector layout is redrawn once more (#553 tracks the current redraw).

## What is not established

The change itself: no netlist with the added delay was simulated. Also the real T8 edge
from the tap buffer and its load; device mismatch, which can use up the 15 to 16 ps left at
ff (#323); the other 42 corners, the skewed MOS sections and the other four row-2
frequencies; a moving or jittered error and the closed loop; extracted parasitics; and the
release direction.
