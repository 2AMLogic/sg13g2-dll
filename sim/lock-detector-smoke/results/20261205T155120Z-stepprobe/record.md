# lock-detector-smoke record (vmov_cmp VCTRL step probe, revised interface, issue #340)

**PROBE, not a graded spec result** (`sim/corners.json`: the reduced set is never a recorded result).
Simulated, never measured.

## Question

Does raising the `sa`/`sb` quiet margin in issue #340 (`MQPxR`/`MQPxS` 4 µm / 1 µm, `MQNxS` 1.73 µm / 0.5 µm, per-flag
`inv_lv` buffers + 2-input CMOS NOR) preserve the 3–5 mV fast-step motion bracket of the #196 step probe
(`../20261124T024845Z-stepprobe/`) at tt, ss and ff?

## Method

- Identical stimulus, load, analysis and measurement set as `../20261124T024845Z-stepprobe/`: `XDUT vctrl still vdd 0 vmov_cmp`
  alone with 20 fF on `STILL`, VCTRL quiet at 0.600 V then stepping (200 ps edge) by +3, −3, −3, +3, +5, −5, −5, +5, +8,
  −8, −8, +8 mV every 100 ns from 100 ns; `.tran 20p 1300n`; `still_min_s*` over `[t_edge + 1 ns, t_edge + 60 ns]` and
  `still_end_s*` at `t_edge + 95 ns`.
- Deck `decks/vmov_step.spice` = regenerated `design/netlist/lock_detector.spice`
  (`sha256:1ee0e3e6da1f4f9f94c22eff667975d307bca933349aa9bc46d785347508de36`) + the #196 step body; deck identity
  `sha256:b266c6bf94a102b88fd53964cfd8ad36b7f0e1941b0606471e9e7ebac0064809`.
- Reduced-set corners tt (`mos_tt` / 1.200 V / 27 °C), ss (`mos_ss` / 1.080 V / 125 °C) and ff (`mos_ff` / 1.320 V / −40 °C)
  with `cornerRES res_typ` and `cornerCAP cap_typ` beside each MOS section; typical devices, local mismatch disabled.
- Submitted `--backend batch --wait-for-capacity 600` from client klt 0.9.2 (`uvx`) to fleet runner klt 0.9.0; batch job
  `klt-sim-a1bde95a1698` (`m6i.4xlarge` spot, 43 s), **ngspice 47**, all three units `pass`, zero diagnostics.

## Minimum of `STILL` from 1 to 60 ns after edge onset (V; simulated, typical devices, no mismatch, ngspice 47)

| step | tt (`mos_tt`, 1.200 V, 27 °C) | ss (`mos_ss`, 1.080 V, 125 °C) | ff (`mos_ff`, 1.320 V, −40 °C) |
|---|---|---|---|
| quiet, at 95 ns | 1.2000 | 1.0800 | 1.3200 |
| +3 mV (`s01`) | 1.1999 | 1.0797 | 1.3200 |
| −3 mV (`s02`) | 1.1999 | 1.0798 | 1.3200 |
| −3 mV (`s03`) | 1.2000 | 1.0798 | 1.3200 |
| +3 mV (`s04`) | 1.1999 | 1.0797 | 1.3200 |
| **+5 mV (`s05`)** | **−0.0001** | **−0.0001** | **0.0002** |
| **−5 mV (`s06`)** | **−0.0001** | **−0.0001** | **0.0002** |
| **−5 mV (`s07`)** | **−0.0001** | **−0.0001** | **0.0006** |
| **+5 mV (`s08`)** | **−0.0001** | **−0.0001** | **0.0015** |
| +8 mV (`s09`) | −0.0002 | −0.0001 | −0.0001 |
| −8 mV (`s10`) | −0.0002 | −0.0002 | −0.0001 |
| −8 mV (`s11`) | −0.0002 | −0.0002 | −0.0001 |
| +8 mV (`s12`) | −0.0002 | −0.0001 | −0.0001 |

- **No regression against the #196 step probe (`20261124T024845Z-stepprobe`).** Across all three corners and both polarities,
  every ±3 mV step holds `STILL` within 0.30 mV of the rail (1.1999 / 1.0797 / 1.3200 V) and every ±5 mV step pulls `STILL`
  to the low rail (≤ 1.45 mV = 0.11 % of rail at ff, sharper than #196's 1.4–10.7 mV = 0.81 % at ff).
- **Full recovery inside 95 ns.** Every `still_end_s01..s12` measurement equals the corner rail (1.2000 / 1.0800 / 1.3200 V).
- Companion tt lock-detector smoke run [`../20261205T155120Z-smoke/record.md`](../20261205T155120Z-smoke/record.md) (batch job
  `klt-sim-7b6493f23147`, ngspice 47) passes all five gates with identical crossing times (`t_rise1` 353.1 ns, `t_fall1`
  521.1 ns, `t_rise2` 710.1 ns, `lock_max_before_220n` 41.3 µV, `t_edge_lock` 85.9 ps).

## What this does not show

Pulses shorter than the `[1 ns, 60 ns]` window, step thresholds at biases other than 0.600 V (#276), slow ramps (#320), and
other PVT points or local mismatch (#323).
