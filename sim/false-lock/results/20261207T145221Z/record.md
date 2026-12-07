# false-lock bench record

SIMULATED results, never measured.

**REDUCED SET.** The fast-iteration corners of `sim/corners.json` at f0, from the bench's `reduced_states`: never a recorded spec result (spec/decisions/0001), and no corner count here is the spec's.

- DUT: the item-1 netlist `design/netlist/dll_top.spice` behind its bench wrapper `sim/dut/dll_top_bench.spice`; `VBP` comes from an ideal source at VDD - VCTRL because no cell of the design generates it (design/NOTES.md)

- spec rows: 1, 2, 8, 12; profile `predicate`; tolerance 0.02 of T; f0 1e+09 Hz; DUT `dll_top`
- run 2e-06 s (2 x the column lock-time limit); window: the 64 input cycles ending 2 cycles before the end of the run (edge indices, rising edges at Vdd/2 of each corner's own supply)
- corners per start state: 3; per-unit simulator bound 3000 s; transient max step 20 ps

- DUT netlist as run: `design/netlist/dll_top.spice` (`sha256:21b15ab7f263664ab04c35428793ce488d81fe5e1493c09af718219375845b43`); `sim/dut/dll_top_bench.spice` (`sha256:cac4d4e325090ebce93ab033e1f7b1ca48de32c995c84de4d65a6407c8d285e2`)

| request | start state | corners | locked | exactly 1 T | row-8 pass | LOCK consistent | delay != 1 T | lock time max (s) | no lock time |
|---|---|---|---|---|---|---|---|---|---|
| f100 | s5b_enable_while_running | 3 | 0 | 0 | 0 | 3 | 0 | - | 0 |

Per corner (SIMULATED; rising edges at VDD/2 of the corner's own supply; delay is tap N's against the input edge of the same index, at the last cycle of the window; errors are fractions of T):
| request | corner | start state | delay (ps) | delay / T | perr | vc min (V) | vc max (V) | vc pp (mV) | on a rail | LOCK at end |
|---|---|---|---|---|---|---|---|---|---|---|
| f100 | mos_tt / 1.2 V / 27 C | s5b_enable_while_running | 743.4 | 0.74 | 25.66 % | 1.1987 | 1.1988 | 0.10 | yes | low |
| f100 | mos_ss / 1.08 V / 125 C | s5b_enable_while_running | 1312.8 | 1.31 | 31.28 % | 0.7171 | 0.7185 | 1.39 | no | low |
| f100 | mos_ff / 1.32 V / -40 C | s5b_enable_while_running | 510.3 | 0.51 | 49.22 % | 0.6115 | 1.3278 | 716.28 | yes | low |

## f100.envelope.json (corners)
- status: fail; corners: 0/3 pass
- ngspice (as run): ngspice 47; engine host: worker
- backend: batch
- batch jobs: {"f100": {"job_ids": ["klt-sim-4246ae28365d", "klt-sim-f51d81eb4b8a", "klt-sim-63be9e5e5a44"], "instance_types": ["c7i.4xlarge"], "lifecycles": ["spot"]}}

Simulator notices the envelopes recorded (no error-severity diagnostic; graded anyway):

- f100.envelope.json mos_tt/Vdd=1.200_vic=-1.000_vtclk=-1.000_vtdis=100000.000_vton=200.000_vtre=100000.000V/27C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- f100.envelope.json mos_ss/Vdd=1.080_vic=-1.000_vtclk=-1.000_vtdis=100000.000_vton=200.000_vtre=100000.000V/125C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- f100.envelope.json mos_ff/Vdd=1.320_vic=-1.000_vtclk=-1.000_vtdis=100000.000_vton=200.000_vtre=100000.000V/-40C: [nonconvergence] Warning: Dynamic gmin stepping failed
- f100.envelope.json mos_ff/Vdd=1.320_vic=-1.000_vtclk=-1.000_vtdis=100000.000_vton=200.000_vtre=100000.000V/-40C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)

## Verdict

- harness: PASS
- rows 1, 2, 8 on this DUT: NOT all corners pass (a result, not a harness fault)
- row 12 end-of-run LOCK on this DUT: all corners pass
- row 12 128-cycle LOCK latency on this DUT: NOT GRADED -- this bench takes no ls_* samples; sim/lock-time grades it
