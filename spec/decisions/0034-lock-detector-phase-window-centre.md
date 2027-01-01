# 0034 — Move the lock detector's phase window onto ±20 ps for the 100 ps input edge

- **Status**: proposed — becomes ratified only by the operator's approval and merge of the PR that carries this record.
- **Date**: 2027-01-01
- **Decided by**: Builder agent, issue #556
- **Consumes**: [0031](0031-lock-detector-slow-ramp-release.md) (the committed detector); [0007](0007-rail-1p2v-thin-oxide.md) (row 12 accepted); `design/NOTES.md`, "Not met / not established"
- **Evidence**: [sim/lock-detector-smoke/results/20270101T082402Z-phasewindow](../../sim/lock-detector-smoke/results/20270101T082402Z-phasewindow/record.md). Schematic simulations of the standalone detector at 1 GHz and the three reduced corners, never measured.

## Decision

1. **Row 12 and the Locked predicate do not change.** No tolerance, count or lag is relaxed.
2. **Move the window earlier at each corner to cover ±20 ps with 10 ps of margin on
   each side.** This proposal covers the 1 GHz target only, with the spec's 100 ps REF
   edge and both 30 ps and 100 ps TAPN edges. The required shift can vary with the
   corner. Use the last column of the shift table below to size the first candidate.
3. **The shift is made on the TAPN side, ahead of both samplers.** The REF inverter pair
   stays and the four-inverter TAPN copy keeps its length.
4. **Test the changed netlist in a separate sweep.** Re-run
   `sim/lock-detector-smoke/window_probe.py` at tt, ss and ff with both TAPN edges.
   Refine the new boundaries to 1 ps. In all six cases the detector must accept every
   tested offset from −20 to +20 ps, including both endpoints and zero. The first
   accepted offset must be at or below −30 ps and the last at or above +30 ps in the
   same contiguous window.
5. **The window is not narrowed here.** The clause "`LOCK` = 1 ⇒ the predicate held" stays
   not met, as `design/NOTES.md` already records.

## Why

With the 100 ps REF edge, the detector rejects −20 ps in five of the six corner and
TAPN-edge combinations. The reduced corners are tt (`mos_tt`, 1.20 V, 27 °C),
ss (`mos_ss`, 1.08 V, 125 °C) and ff (`mos_ff`, 1.32 V, −40 °C).

### Zero error with a 30 ps TAPN edge

At tt, the early boundary lies between −1 ps (rejected) and 0 ps (accepted), leaving
less than 1 ps of early margin at zero. At ff, even zero error fails. The table
shows the simulated response over the 128 graded cycles.

| corner | e (ps) | `s2_n` crossings | `good` | `LOCK` rise (ns) | verdict |
|---|---:|---:|---|---:|---|
| tt | −1 | 256 | low | none | reject |
| tt | 0 | 0 | high | 67.957 | accept |
| ff | 0 | 256 | low | none | reject |

At tt with −1 ps error and ff with zero error, `s2_n` pulses every cycle, `good` stays
below 0.2 VDD and `LOCK` stays low through the 192.55 ns deadline despite the Locked
predicate holding. This violates row 12.

### Shift needed at each corner

The first two ranges are the simulated accepted offsets, with each boundary bracketed
to 1 ps. The last two are calculated shifts assuming both boundaries move together.

| corner | accepted e, 30 ps TAPN (ps) | accepted e, 100 ps TAPN (ps) | shift without margin (ps) | shift with 10 ps margin (ps) |
|---|---|---|---|---|
| tt | 0 to +129 | −17 to +113 | 20 to 93 | 30 to 83 |
| ss | −15 to +186 | −34 to +171 | 5 to 151 | 15 to 141 |
| ff | +4 to +89 | −15 to +75 | 24 to 55 | 34 to 45 |

At each corner, intersect the two accepted ranges to get [L, H]. Moving that interval
earlier by d gives [L − d, H − d]. To cover ±20 ps, d must lie between L + 20 and
H − 20 ps. With the 10 ps margin, the bounds become L + 30 and H − 30 ps.

If the delay were identical at all corners, the common range would be 24 to 55 ps
for ±20 ps alone and 34 to 45 ps with the margin. For example, a uniform 40 ps shift
would leave 16 ps on the early side at ff with the 30 ps edge and 15 ps on the late
side at ff with the 100 ps edge.

### Why the window starts late

The cause is in the same archive. The two REF inverters, driven by the 100 ps edge and
loaded by both samplers, take 81 to 86 ps at ff, 112 to 116 ps at tt and 160 to 164 ps at
ss. The four TAPN inverters, driven by a 30 ps edge, take 79 to 84, 113 to 118 and 175 to
181 ps. The sampling clock therefore arrives with the delayed TAPN copy, not halfway
through it, and the early boundary lands within 3 ps of the difference of the two delays.

## Alternatives

| change | simulated basis | outcome |
|---|---|---|
| Remove the REF inverter pair | It adds 81 to 86 ps at ff | Exceeds the 45 ps upper bound at ff with margin. Even +20 ps would be rejected under a rigid shift. |
| Lengthen the TAPN copy beyond four inverters | Accepted span is 85 to 205 ps against the predicate's 40 ps | Moves only the early boundary and widens the window. Not proposed. |
| Delay TAPN ahead of both samplers | Half the four-inverter delay at a 30 ps edge is about 57 to 59 ps (tt), 88 to 90 ps (ss), 40 to 42 ps (ff) | Each estimate fits its corner's range with 10 ps margin for both edges. One `inv_lv` pair is the first candidate. |
| Shorten the REF path without removing it | Not simulated | Not ruled out. It raises the REF pin load. |
| Relax row 12 or the predicate to the window | — | Not proposed. The spec is not changed to fit the circuit. |

An inverter pair also reshapes the edge the samplers see, and its own delay can vary
with the TAPN edge. The estimates guide candidate selection. The sweep in point 4
determines acceptance.

## Consequences

- A uniform 40 ps shift would still allow errors beyond ±20 ps. For the 30 ps edge,
  subtracting 40 ps from the simulated ranges gives −40 to +89 ps at tt, −55 to +146 ps
  at ss and −36 to +49 ps at ff.
- **Re-centring cannot meet both row-12 clauses at every corner.** The accepted span at ss
  is 2.3 to 2.4 times the span at ff (201 against 85 ps, 205 against 90 ps). A window set
  by inverter delays that covers 40 ps at ff is therefore wider than 90 ps at ss. Meeting
  "asserted only when locked" needs a window whose width does not track gate delay. That
  is a separate decision.
- TAPN drives one gate input through the added delay in place of three (`XT1` and the two
  data gates of `XS1`). T8's extracted load changes and must be re-read.
- The detector layout is redrawn once more (#553 tracks the current redraw).

## What is not established

No netlist with the added delay was simulated. The sweep also leaves open the real T8
edge and load, mismatch (#323), the other 42 corners, moving or jittered errors, the
closed loop, extracted parasitics and release.

The other four row-2 frequencies were not simulated. At 0.8 GHz the target tolerance
is ±25 ps. At the 500 MHz fallback, 5 % of T is ±100 ps. If the simulated spans held
there, no shift could cover the required 200 ps at tt or ff.
