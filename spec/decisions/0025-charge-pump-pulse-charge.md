# 0025 — Charge delivered by the pump near lock

**Proposed, 2026-12-26.** This is a reduced-corner fit gate for the pump of
decision 0006. The limits below precede the simulation. K1–K6 keep their
existing definitions and pinned 1x delay-sanity input. Decision 0020 gives
the separate K4 result for the selected 4x cell.

At 1 GHz the row 5 static phase error budget is 0.02 T = 20 ps. A phase
correction of 20 ps gives the pump about `I × 20 ps` of charge. K7 uses that
allowance for gain error over the width span and for departures from the
fitted line. The extrapolated intercept is report-only. Assigning the whole
budget to the pump assumes unity PFD width gain. Row 5 itself
requires the 64-cycle locked-loop test over 45 corners.

Hold VOUT at 0.6 V. Apply ideal pulses of each corner's own supply, with
80 ps linear rise and fall times. Width is the time between the two half-
supply crossings. Use 88, 131, 200, 208, 300 and 500 ps. The first four are
representative of the 87.1–208 ps reset overlaps in the [1 GHz PFD fit
run](../../sim/pfd-fit/results/20261123T001411Z/record.md). The longer
pulses extend the baseline for estimating gain. The common 80 ps edges allow
even the 88 ps pulse to reach the rail. These are ideal pump-pin stimuli.

For isolated events, integrate signed output current from 1 ns before the
rising edge starts to 4 ns after it starts. At each corner the transient
starts from the DC operating point with both pins low and VOUT at 0.6 V.
Take the midpoint of the minimum and maximum output current over 25–35 ns,
before the first drive at 40 ns, as the pulse idle reference. Use half that
range as the observed reference uncertainty. K3 continues to use its
historical 105–115 ns post-DN leakage window.

Subtract 5 ns of the pulse idle reference to obtain Q. Integrate the adjacent
+4 to +17 ns window separately and subtract 13 ns of the same reference to
obtain Q_tail. Q + Q_tail is the excess charge through +17 ns. Positive
signed charge flows into VOUT.

- **K7, isolated UP and DN.** Orient Q and steady current I positive in the
  leg's intended direction. Take the secant G between the shortest and
  longest pulses and report the intercept B in `Q = G × width + B`. B is the
  endpoint secant's extrapolation to zero width. Switching charge and curvature
  can both contribute to this intercept. Require G in 5–40 µA, the same
  usable pump-current range as K1. For the 412 ps span require
  `abs(G − I) × 412 ps ≤ I × 20 ps`. At each width require
  `abs(Q − G × width − B) ≤ I × 20 ps` and a strictly increasing Q between
  adjacent widths. Fit the same six widths again using Q + Q_tail. Both
  windows must independently meet all K7 criteria. This checks whether
  including a width-dependent tail changes the grade, even when each tail is
  individually within its allowance. Report I × width alongside the charges.
- **K8, periodic UP and DN.** For each representative near-lock overlap, drive
  both pins at 1 GHz for 64 periods at each of three relative offsets. Align
  the falling edges. At −20 ps start DN 20 ps earlier, at zero use equal
  widths, and at +20 ps start UP 20 ps earlier. The shorter width always
  equals the stated overlap. Integrate signed output current directly over
  complete periods (including leakage and tails from earlier pulses).
  - Compare cycle 32 with cycles 61–64 to check settling across the latter
    half of each train and between consecutive cycles. At each offset require
    the maximum minus minimum of these five charges to be at most 1% of
    the charge allowance `min(G_up, G_dn) × 20 ps`, using the gains from
    the +4 ns fits and requiring both to be positive.
    This limits observed variation to 0.2 ps of equivalent weaker-leg charge.
  - At zero offset require every sampled charge magnitude to stay within
    that allowance. At −20 ps require every sampled charge to be nonpositive,
    and at +20 ps require every sampled charge to be nonnegative. The
    largest DN-extended charge must be below the smallest UP-extended charge
    to demonstrate a correcting response. This tests cancellation within the
    phase budget with both legs switching into their shared dump node.
- **Late charge and current.** For every isolated event require
  `abs(Q_tail) + 13 ns × idle uncertainty ≤ abs(I) × 20 ps`, so the tail
  must fit the allowance over the full observed idle range. Use the driven
  leg's steady current for UP or DN and the smaller steady-current magnitude
  for simultaneous pulses. Record the idle range, its charge uncertainty,
  and the signed minimum and maximum current in the tail window.
  At 500 ps width this window starts over 3 ns after the falling edge ends
  and extends beyond the original 16 ns charge window. Fail the pulse gate
  if the tail charge exceeds its allowance at either end of the idle range
  or if either extremum differs from either idle endpoint by more than 2%
  of the weaker steady leg current. K8 uses its own full-period integrals.

Repeat the same requests on a scratch deck with the sourcing leg disconnected.
A valid negative control must yield a complete run and fail **K7 on UP**.
A simulator or missing-data error cannot establish this control. Retain the
ordinary pump's failures as results. The selected 4x cell's K4 failure keeps
`cp` at `adopting`. This bench changes no target-spec row.
