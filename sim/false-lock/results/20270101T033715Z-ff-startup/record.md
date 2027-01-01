# false-lock bench record

SIMULATED results, never measured.

**REDUCED SET.** The fast-iteration corners of `sim/corners.json` at f0, from the bench's `reduced_states`: never a recorded spec result (spec/decisions/0001), and no corner count here is the spec's.

- DUT: the item-1 netlist `design/netlist/dll_top.spice` behind its bench wrapper `sim/dut/dll_top_bench.spice`; `VBP` is generated inside `dll_top` by `vbp_gen` (decision 0021), so the wrapper drives no bias source

- spec rows: 1, 2, 8, 12; profile `predicate`; tolerance 0.02 of T; f0 1e+09 Hz; DUT `dll_top`
- run 2e-06 s (2 x the column lock-time limit); window: the 64 input cycles ending 2 cycles before the end of the run (edge indices, rising edges at Vdd/2 of each corner's own supply)
- corners per start state: 1; per-unit simulator bound 3000 s; transient max step 20 ps

- DUT netlist as run: `design/netlist/dll_top.spice` (`sha256:9d8997b6b43b5a0e9443ddc46acdfdd7431640f958521b72166dcb7d7aded37b`); `sim/dut/dll_top_bench.spice` (`sha256:1248b4fa7942de8d69cce69843f641b8189808de17dc2b8cd4e711863d0c4d36`)

| request | start state | corners | locked | exactly 1 T | row-8 pass | LOCK consistent at end | delay != 1 T | lock time max (s) | no lock time |
|---|---|---|---|---|---|---|---|---|---|
| f100 | s5a_power_up | 1 | 0 | 0 | 0 | 1 | 0 | - | 0 |

Per corner (SIMULATED; rising edges at VDD/2 of the corner's own supply; delay is tap N's against the input edge of the same index, at the last cycle of the window; errors are fractions of T):
| request | corner | start state | delay (ps) | delay / T | perr | vc min (V) | vc max (V) | vc pp (mV) | on a rail | LOCK at end |
|---|---|---|---|---|---|---|---|---|---|---|
| f100 | mos_ff / 1.32 V / -40 C | s5a_power_up | 514.3 | 0.51 | 48.62 % | 1.1968 | 1.2002 | 3.38 | no | low |

## f100.envelope.json (corners)
- status: fail; corners: 0/1 pass
- ngspice (as run): ngspice 47; engine host: local
- backend: local

## Verdict

- harness: PASS
- rows 1, 2, 8 on this DUT: NOT all corners pass (1 corner(s) failed row 8; a result, not a harness fault)
- row 12 end-of-run LOCK on this DUT: all corners pass
- row 12 whole-run LOCK history and 128-cycle assertion deadline on this DUT: all corners pass
