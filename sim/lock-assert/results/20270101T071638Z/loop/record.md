# lock-assert bench record

SIMULATED results, never measured.

**DUT is the behavioural STAND-IN, not the item-1 netlist.** These numbers describe the model in `sim/standin/`; they do not grade the block and do not satisfy T1 item 9.

**REDUCED SET.** The fast-iteration corners of `sim/corners.json` at f0, from the bench's `reduced_states`: never a recorded spec result (spec/decisions/0001), and no corner count here is the spec's.

- DUT: MIXED MODEL, diagnostic only (issue #554): the behavioural loop `sim/lock-assert/dll_mixed_loop.spice` with the committed transistor-level `design/netlist/lock_detector.spice` as the only driver of `LOCK`; the loop is not the block's and its slew and settling are the model's

- spec rows: 7, 12; profile `samples`; tolerance 0.02 of T; f0 1e+09 Hz; DUT `mixed_lock`
- run 2e-06 s (2 x the column lock-time limit); window: the 64 input cycles ending 2 cycles before the end of the run (edge indices, rising edges at Vdd/2 of each corner's own supply)
- corners per start state: 3; per-unit simulator bound 3300 s; transient max step 10 ps

- DUT netlist as run: `design/netlist/lock_detector.spice` (`sha256:ee52940f94e8feb354e7eea1c3a0ed71774072d9d9c6d7b6c736e0016b792540`); `sim/lock-assert/dll_mixed_loop.spice` (`sha256:367ff4c8f7ebbecb1671fabbaf112a65d95bb630f944e8d37296a9d0aca02c2a`)

| request | start state | corners | locked | exactly 1 T | row-8 pass | LOCK consistent | delay != 1 T | lock time max (s) | no lock time |
|---|---|---|---|---|---|---|---|---|---|
| f100 | s5c_reenable | 3 | 3 | 3 | 3 | 2 | 0 | 4.305e-08 | 0 |

Per corner (SIMULATED; rising edges at VDD/2 of the corner's own supply; delay is tap N's against the input edge of the same index, at the last cycle of the window; errors are fractions of T):
| request | corner | start state | delay (ps) | lock time (ns) | delay / T | perr | vc min (V) | vc max (V) | vc pp (mV) | on a rail | LOCK at end |
|---|---|---|---|---|---|---|---|---|---|---|---|
| f100 | mos_tt / 1.2 V / 27 C | s5c_reenable | 1009.0 | 43.0 | 1.01 | 0.92 % | 0.7438 | 0.7441 | 0.30 | no | high |
| f100 | mos_ss / 1.08 V / 125 C | s5c_reenable | 1014.1 | 43.0 | 1.01 | 1.42 % | 0.6643 | 0.6650 | 0.73 | no | high |
| f100 | mos_ff / 1.32 V / -40 C | s5c_reenable | 1004.2 | 43.0 | 1.00 | 0.43 % | 0.8244 | 0.8244 | 0.03 | no | low |

## f100.envelope.json (corners)
- status: pass; corners: 3/3 pass
- ngspice (as run): ngspice 47; engine host: worker
- backend: batch
- batch jobs: {"f100": {"job_ids": ["klt-sim-d7eb61bca1f4bda9111ec94f81f4", "klt-sim-d7eb61bca1f4bda9bbfe2ed68309", "klt-sim-d7eb61bca1f4bda94e0c4e78315a"], "instance_types": ["c6i.4xlarge", "c7i.4xlarge"], "lifecycles": ["spot"]}}

Simulator notices the envelopes recorded (no error-severity diagnostic; graded anyway):

- f100.envelope.json mos_tt/Vdd=1.200_vic=-1.000_vtclk=-1.000_vtdis=800.000_vton=-1.000_vtre=900.000V/27C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- f100.envelope.json mos_ss/Vdd=1.080_vic=-1.000_vtclk=-1.000_vtdis=800.000_vton=-1.000_vtre=900.000V/125C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- f100.envelope.json mos_ff/Vdd=1.320_vic=-1.000_vtclk=-1.000_vtdis=800.000_vton=-1.000_vtre=900.000V/-40C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)

## Verdict

- harness: PASS
- row 7 on this DUT (lock time <= 1e-06 s at f0 1e+09 Hz, 16-cycle resolution): all corners pass
- row 12 end-of-run LOCK on this DUT: NOT all corners pass (1 corner(s) with LOCK inconsistent with the row-8 result at the end of the run; a result, not a harness fault)
- row 12 128-cycle LOCK latency on this DUT (16-cycle sample resolution; LOCK low at every sample of a run failing row 8, high at the first sample at or after lock time + 128 cycles of a passing run): NOT all corners pass (3 corner(s) with the wrong LOCK timing; a result, not a harness fault)
