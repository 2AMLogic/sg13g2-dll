# 0025 — Charge delivered by the pump near lock

**Proposed, 2026-12-26.** This is a reduced-corner fit gate for the pump of
decision 0006. The limits below precede the simulation. K1–K6 keep their
existing definitions and pinned 1x delay-sanity input. Decision 0020 gives
the separate K4 result for the selected 4x cell.

At 1 GHz the row 5 static phase error budget is 0.02 T = 20 ps. A phase
correction of 20 ps gives the pump about `I × 20 ps` of charge. Use that as
the largest discrepancy this isolated bench may tolerate. It spends the
whole budget on the pump and assumes unity PFD width gain. Row 5 itself
requires the 64-cycle locked-loop test over 45 corners.

Hold VOUT at 0.6 V. Apply ideal pulses of each corner's own supply, with
80 ps linear rise and fall times. Width is the time between the two half-
supply crossings. Use 88, 131, 200, 208, 300 and 500 ps. The first four span
the 87–208 ps reset overlap seen in the [1 GHz PFD fit
run](../../sim/pfd-fit/results/20261123T001411Z/record.md). The longer
pulses extend the baseline for estimating gain. The common 80 ps edges allow
even the 88 ps pulse to reach the rail. These are ideal pump-pin stimuli.

Integrate signed output current from 1 ns before each rising edge starts
to 4 ns after it starts. Subtract the separately simulated idle current
times those 5 ns. Call this excess charge Q, positive into VOUT.

- **K7, isolated UP and DN.** Orient Q and steady current I positive in the
  leg's intended direction. Take the secant G between the shortest and
  longest pulses and report the intercept B in `Q = G × width + B`. B is the
  fitted width-independent switching charge. Require G in 5–40 µA, the same
  usable pump-current range as K1. For the 412 ps span require
  `abs(G − I) × 412 ps ≤ I × 20 ps`. At each width require
  `abs(Q − G × width − B) ≤ I × 20 ps` and a strictly increasing Q between
  adjacent widths. This checks both the gain assumed by the bounded-step
  model in 0005/0008 and departures from linear correction. Report I × width
  separately so that a fixed offset is visible.
- **K8, simultaneous UP and DN.** Pulse the inputs together for each of the
  four near-lock widths. Use the actual combined charge, including switching
  interactions. Add one period of idle leakage to the excess charge to obtain
  the net charge per 1 GHz cycle. Require its magnitude to be at most
  `min(G_up, G_dn) × 20 ps`, with both gains positive. Even the weaker leg must
  be able to cancel the imbalance within the row 5 phase budget.
- **Late current.** Report signed minimum and maximum output current from 4 to
  17 ns after each pulse starts. At 500 ps width this starts over 3 ns after
  the falling edge ends. It extends beyond the original DN window ending at
  195 ns for a pulse starting at 180 ns. Flag a late excursion when either
  extremum differs from the idle current by more than K3's idle allowance,
  2% of the weaker steady leg current. A flagged tail calls the finite
  charge integral into question and fails the pulse gate.

Repeat the same requests on a scratch deck with the sourcing leg disconnected.
A valid negative control must yield a complete run and fail **K7 on UP**.
A simulator or missing-data error cannot establish this control. Retain the
ordinary pump's failures as results. The selected 4x cell's K4 failure keeps
`cp` at `adopting`. This bench changes no target-spec row.
