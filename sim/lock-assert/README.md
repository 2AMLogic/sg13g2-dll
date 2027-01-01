# sim/lock-assert

Diagnostic for row 12's assertion deadline (issue #554): does the committed transistor-level lock
detector raise the loaded `LOCK` pin within 128 input cycles of the Locked predicate first holding,
after VCTRL has travelled from a rail to its lock value?

**A probe on a mixed model at the reduced corner set. Not a graded spec result, and it does not
satisfy T1 item 9.** Simulated, never measured.

## What runs

| part | DUT | stimulus | request |
|---|---|---|---|
| `loop/` | `dut.json`: the behavioural loop `dll_mixed_loop.spice` around the committed `design/netlist/lock_detector.spice`, which alone drives `LOCK` into 20 fF | `s5c_reenable`: enabled from power-up, disabled at 800 ns, re-enabled at 900 ns; 1 GHz, 2 µs | a `dllbench.py build --reduced-set` of this directory (`samples` profile, rows 7 and 12) plus history cards |
| `sensor/` | `vmov_cmp` alone, five copies, each loaded with the detector's `nand3_lv` and `inv_lv` | VCTRL held at a rail for 300 ns, slewed linearly to 0.6235 × VDD, held to 1.8 µs | one deck, the three reduced-set corners |

The loop is derived from `sim/standin/dll_standin.spice`; the header of `dll_mixed_loop.spice` lists
every difference. Its control voltage has `dll_top`'s polarity (VCTRL high is the short-delay end), and
each enable rising edge ties VCTRL to VDD, so the re-enable is a rail-to-lock excursion. The line
reaches one period at 0.6236 × VDD: 0.823 V at 1.32 V, which is the excursion end reported on PR #550,
0.748 V at 1.20 V and 0.673 V at 1.08 V. That fraction is the loop model's, not `dll_top`'s lock bias
at each corner. The loop uses no PDK device, so process and temperature move the detector only.

The sensor cases are `fast`, `w64` and `w256` (VDD rail to the lock bias in 1, 64 and 256 ns), `low`
(VSS rail to the lock bias in 1 ns) and `hold` (no slew, the control).

## Grading

`assert_probe.py evaluate` uses the same window rule as `sim/harness/lock_history.py`. The probe
pairs REF and T8 rises by index and uses the VCTRL extrema recorded for each input cycle. It has
no intermediate tap waveforms to trace an edge through the line. A window needs 64 consecutive
cycles with EN high throughout, each delay within 2 % of one period, and less than 5 mV peak to
peak across the window. Window j qualifies at the later of REF rise j+1 and T8 rise j. A delay error
of exactly 20 ps passes. A movement of exactly 5 mV fails. Row 8 also requires more than 50 mV
clearance from both rails in the final window. The comparisons allow only floating-point
rounding (at most 2e-9 ps and 1e-15 V).

The probe checks VCTRL over two intervals of 64 periods each. The last 64 complete input
cycles cover 1935.050–1999.050 ns. `vcmin_stop` and `vcmax_stop` cover 1936–2000 ns,
including the final partial cycle. The table reports the larger of the two ripples and the
smallest clearance from each rail across both intervals. The JSON also gives each ripple
separately. A T8 arrival observed in the last partial input cycle still counts in the final delay statistics
and can disprove sustained lock. An arrival still in flight at the stop supplies no such evidence.
The probe checks the direction of each `LOCK` crossing against the sampled levels. It also checks
the first REF time, each sampled REF time and T8 delay, and the bench's final 64 delay cards
and their maximum errors against the crossings of the same index. These checks accept the
six significant digits printed by ngspice. The exact predicate uses the full crossing times.

**If row 8 fails**, row 12 requires `LOCK` low for the entire capture, including power-up and
the disable. The corner's `row12` object reports `stayed low` or `violated` and lists every
high interval in `row12_faults`. Neither acquisition owes an assertion.

**If row 8 passes**, the assertion table shows the deadline 128 periods after the first
qualifying window that holds through the end of each acquisition.

| verdict | when |
|---|---|
| on time | high at the deadline on a rise that answers a completed qualifying window, with no other row 12 violation in that acquisition |
| violated | the same rise, but row 12 is broken elsewhere in the acquisition; its margin is still printed |
| late, absent | low at the deadline; rises later, or never |
| premature | a rise with no qualifying window in the preceding 128 cycles, which row 12 forbids, even if `LOCK` is high at the deadline |
| not demonstrated | already high when the window began, or raised on history from before the loss |
| inconclusive | the deadline lies past the end of the run |

For these passing row-8 runs, the probe also applies the interval rules of
`lock_history.check_trace` over the whole capture. Even an inconclusive deadline retains
observed premature rises in `premature_rises_ns`. Other violations appear in `row12_faults`.

- `LOCK` high with no qualifying window in the preceding 128 cycles, at any point of a high interval;
- `LOCK` low at the deadline of an earlier run of windows that held that long, or falling while the
  predicate still holds after the deadline;
- `LOCK` not fallen 128 cycles after a loss it was high for, even if the predicate holds again by then.

This includes violations before disable even when no qualifying window persists until then.
The count table gives the last rises up to `LOCK` (or capture end if absent). The phase
settling table looks through capture end, so a later dropout moves the settling time.

"First false window launched after it" gives the T8 arrival for the first REF launch after
re-enable. Its history includes disabled cycles. `excursion_reference_ns` adds 128 cycles to that
arrival and is not a deadline. `release_deadline_ns` is: 128 cycles after the last loss of the
predicate before the re-enable. The sensor probe checks the `STILL` samples at
299 and 1799 ns against the crossings and follows the crossings through the 1800 ns stop.

`evaluate` exits with code 2 and writes no result in these cases.

- The capture lacks a REF or enable edge, a complete cycle's VCTRL extremes, or a T8 arrival
  that a line within tolerance owes by the stop.
- The run or a corner is inconclusive, a diagnostic reports a fault, the simulator exited with an
  error or on a signal, or a measurement is missing, duplicated or unusable. A completed measurement that misses a declared limit remains a result.
- A recorded crossing count disagrees with the time or direction list, or a crossing
  lies outside the capture, uses a threshold other than the corner's VDD/2 or
  contradicts a sampled level, including `lock_end` at its card's own time. Rise and fall directions must alternate for each pin checked.
- A timing card disagrees with its REF or T8 crossings, or a sampled REF time with the staged clock.
- A request does not run from 0 to the stop that is graded (the loop's 2 µs, the sensor's 1.8 µs), or
  `capture_end`, the last time the simulator reached, is missing or is not that stop. ngspice clips a
  `max` or `min` interval to the samples it has without an error, so a shortened run would otherwise
  hide an excursion.
- Either stop-window card is missing or covers the wrong interval. Per-cycle extrema must
  fit the bench and stop-window bounds wherever the cycle lies entirely inside the interval.
  The bench's ripple and rail clearances must agree with its extrema within print precision.
- The envelopes disagree with the archived decks or staged DUT, the manifest's `dut_netlists`
  disagree with that DUT, a corner is missing or repeated, or its ID disagrees with the
  recorded process, supply sources or temperature.

Those checks read the run directory alone, so an archived run replays after the design has moved on.
Absolute paths and batch identifiers in the fleet reports document the original run. Regrading
requires neither the original filesystem nor access to the fleet.

`dllbench.py grade` grades the same envelope with the bench's own cards: the predicate on the final
64 cycles, the sampled lock time (16-cycle resolution, delay condition only) and `LOCK` at the first
sample at or after the sampled deadline, where a sample equal to the deadline within roundoff is due.
`evaluate` prints both side by side and takes the sample from the bench's own rule.
Both commands verify the REF samples against the staged clock start, period and edge indices.
Once verified, the unrounded clock times keep six-digit printing from moving a deadline, so both
grade the same sample. The exact predicate keeps the recorded crossings.
`grade` exits 1
without a row verdict for a failed simulation, a gap in a sample series, a missing rail clearance
or an unusable measurement. A null is valid only for a card declared optional in the request
and explicitly reported as `absent`, such as a tap delay when no edge arrived. Edges are counted from
the start of the run, so an absent delay before a later recorded one is a gap, not a silent tap.

## Running it

No simulator runs on the submitting host. From the repository root, with the pinned PDK and OSDI
models installed (`sim/README.md`) and a fleet-enabled `klt`:

```bash
source sim/harness/env.sh
out=sim/lock-assert/results/$(date -u +%Y%m%dT%H%M%SZ)
python3 -I sim/lock-assert/assert_probe.py make "$out" --osdi-dir "$SG13G2_OSDI_DIR"
python3 -I sim/harness/dllbench.py check "$out/loop"
klt sim "$out/sensor/requests/slew.request.json" --wait-for-capacity 600 --format json \
    -o "$out/sensor/artifacts/slew" --report-out "$out/sensor/slew.envelope.json" 2> "$out/sensor/slew.stderr"
klt sim "$out/loop/requests/f100.request.json" --wait-for-capacity 600 --format json \
    -o "$out/loop/artifacts/f100" --report-out "$out/loop/f100.envelope.json" 2> "$out/loop/f100.stderr"
python3 -I sim/harness/dllbench.py grade sim/lock-assert "$out/loop"    # writes loop/record.md
python3 -I sim/lock-assert/assert_probe.py evaluate "$out"              # writes timings.json, prints the tables
```

Both requests are multi-unit, so `klt sim` sends them to the batch fleet. The loop request carries a
3300 s per-unit bound and is split into one fleet job per corner; one unit ran 1535 to 1606 s.
`dllbench.py grade` exits 6 when a row has no pass verdict, which is a result, not a fault.

To regrade an archived run, pass a new `--output NAME`; `evaluate` never replaces a file.

## What it does not show

- **The block.** The loop's slew rate and settling are the behavioural model's (70 µA into 1 pF). How
  fast `dll_top` approaches lock decides how much lag the sensor has left when VCTRL goes quiet, and
  `dll_top` does not lock at any reduced corner yet (`ROADMAP.md`).
- **Other corners, mismatch or extraction.** Typical passives, the three reduced-set corners, no
  Monte Carlo (#323).
- **Other biases or frequencies.** One nominal lock bias per corner, 1 GHz only.
- **The latest sensor's assertion time.** The archive predates both the #545 start-up clear
  and the cascoded sensor of [0035](../../spec/decisions/0035-vmov-cmp-bias-flat-threshold.md).
  `make` stages the checked-out detector. Keep the sensor revision and start-up circuit the
  same on both sides of a bypass comparison.

## Results

Simulated, mixed model, reduced set; see the record for tables, limits and replay.

- [`results/20270101T071638Z/record.md`](results/20270101T071638Z/record.md) used the detector
  at `becb418c`, before the #545 startup clear. Row 8 passed on completed launches at all three corners.
  The original envelope lacks VCTRL coverage for the last 950 ps. Its byte-identical replay
  preserves the historical timings and warns about that gap. Neither original envelope records
  its capture end. All new captures require the stop-window cards and `capture_end`. The historical grade assumes lock persisted through the gap.
  After re-enable `LOCK` rises 4.4 ns (tt) and 16.2 ns (ss) after the exact 128-cycle
  deadline, because `STILL` returns 129 and 141 ns after VCTRL is within 5 mV of final. At ff
  `LOCK` never rises: `STILL` is back, but the phase flag `s2_n` never settles at the loop's 1004.25 ps
  delay. Alone, the sensor needs 223 to 262 ns to return `STILL` after a 1 ns rail-to-lock slew.
  The record's sensor stimulus ends at the **nominal** lock bias. At ss that is 0.6734 V,
  while the simulated loop settles at 0.6643 V.
  Decision [0033](../../spec/decisions/0033-vmov-cmp-track-until-phase-flags-pass.md) proposes
  testing a bypass against the #545 baseline (#557). The copy's limited discharge current on
  that sensor makes a miss likely at ss even with the bypass. The ff phase flag is covered separately in
  [0034](../../spec/decisions/0034-lock-detector-phase-window-centre.md) (#556).
