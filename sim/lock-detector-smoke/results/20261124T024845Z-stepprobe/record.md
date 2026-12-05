# lock-detector-smoke record (vmov_cmp VCTRL step probe, revised sensor, issue #196)

**PROBE, not a graded spec result** (`sim/corners.json`: the reduced set is never a recorded result).
Simulated, never measured.

## Question

The settled DC sweep (`../20261124T025009Z-dcprobe/`) cannot show the motion threshold: with the low-pass cap open both OTA
inputs are equal. Does the replica-referenced sensor of decision
[0019](../../../../spec/decisions/0019-vmov-cmp-replica-threshold.md) hold `STILL` for small VCTRL movement and drop it
near the 5 mV criterion at every reduced-set corner?

## Method

- `vmov_cmp` alone (`XDUT vctrl still vdd 0 vmov_cmp`, `STILL` loaded with 20 fF), driven by an ideal VCTRL
  source that is quiet at 0.600 V and then takes steps (200 ps edge) of +3, −3, −3, +3, +5, −5, −5, +5, +8, −8, −8, +8 mV,
  one step every 100 ns from 100 ns (the sequence returns to 0.600 V; the 10 ns low-pass recovers inside 100 ns,
  checked by `still_end_s*` below). `.tran 20p 1300n`. Each `still_min_s*` measures the minimum
  of `STILL` from 1 to 60 ns after the edge starts, a 59 ns interval. For the first step the
  edge runs from 100 to 100.2 ns and the minimum covers 101–160 ns. This excludes the edge
  and the first 0.8 ns after it ends. [Measurement request](requests/vmov_step.request.json)
  Deck: `decks/vmov_step.spice` = regenerated `design/netlist/lock_detector.spice` (commit `a1fe9a5`) + the step body; deck
  identity `sha256:6827e381e6c3486c3d309772bb260600a135a61a697100f016d431fefa6ecd62`.
- tt / ss / ff reduced-set corners with the bench's passive sections (as `../20261124T025009Z-dcprobe/`). Submitted
  `--backend batch --wait-for-capacity 600`; batch job `klt-sim-9a2a88a9b045`, ngspice 47, 22 s, all three units `pass`.
- The steps are in VCTRL; the quantity the OTAs see is `vsa − vsb` (follower copy minus low-passed copy), which is the
  step times the follower gain for as long as the low-pass has not caught up. The transient request
  measures only `STILL`. The separate tt DC sweep gives an average follower gain of 0.538 V/V
  between 0.600 and 0.850 V. [Decision 0019](../../../../spec/decisions/0019-vmov-cmp-replica-threshold.md#cost-and-what-is-not-shown)

## Minimum of `STILL` from 1 to 60 ns after edge onset (V)

| step | tt (1.20 V) | ss (1.08 V) | ff (1.32 V) |
|---|---|---|---|
| quiet, at 95 ns | 1.2 | 1.08 | 1.32 |
| +3 mV | 1.2 | 1.0799 | 1.32 |
| −3 mV | 1.2 | 1.0799 | 1.32 |
| −3 mV | 1.2 | 1.0799 | 1.32 |
| +3 mV | 1.2 | 1.0799 | 1.32 |
| **+5 mV** | **−0.0002** | **−0.0001** | **0.0014** |
| **−5 mV** | **−0.0001** | **−0.0001** | **0.0042** |
| **−5 mV** | **−0.0001** | **−0.0001** | **0.0085** |
| **+5 mV** | **−0.0002** | **−0.0001** | **0.0107** |
| +8 mV | −0.0002 | −0.0002 | −0.0001 |
| −8 mV | −0.0001 | −0.0001 | −0.0001 |
| −8 mV | −0.0001 | −0.0001 | −0.0001 |
| +8 mV | −0.0002 | −0.0002 | −0.0001 |

- Within this interval at all three corners and for both polarities, the 3 mV steps hold `STILL` within
  0.11 mV of the rail and the 5 mV steps pull it below 1 % of the rail. This gives
  a 3–5 mV bracket for the sampled response of typical devices at 0.600 V. The ff minima of
  1.4–10.7 mV describe the transient output swing at the applied 5 mV steps.
  Ranking input trip points within the bracket would require finer input steps
  and a defined receiving-logic threshold.
- `still_end_s01..s12` (the value 95 ns after each step) is the rail at all three corners and all twelve steps: the sensor recovers
  after every trip inside the 100 ns spacing, so no step's reading is contaminated by the previous one.
- Comparison with the previous topology: its tt step test (quoted in the pre-change `design/tools/cells.py`) held
  +4 mV / −5 mV and dropped at +5 mV / −8 mV, at one simulated corner. The revised sensor drops at 5 mV in both directions at each tested corner.

## What this does not show

The archived minima cannot exclude a short pulse during the first nanosecond of a step.
The step sequence tests excursions about a 0.600 V baseline with 200 ps edges. The
trip within the 3–5 mV interval, its variation with VCTRL (#276) and the shortest
detectable pulse remain open. #323 tracks other PVT points and local mismatch,
including the case where a threshold above 5 mV can leave `LOCK` asserted during
excess movement. The separate [two-unit probe](../20261124T023824Z-probe/record.md)
exercises 50 MHz ripple.
