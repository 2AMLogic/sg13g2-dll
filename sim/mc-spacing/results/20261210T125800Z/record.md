# mc-spacing delay-range record

**Simulated, post-layout extracted.** Open loop: REF-to-tap delay against VCTRL. Reports delay only: nothing is graded and no limit is proposed. Simulated, never measured.

- Method: one DUT per unit, VCTRL an ideal source at a fraction of the corner's VDD (1, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4), the loop's own control overridden; VBP generated inside the DUT; REF 1e+09 Hz, 50 % duty, 100 ps edges; EN high from power-up; 20 fF to VSS on every tap and on LOCK; REF-to-tap at VDD/2 on REF's edge 4, edge 6 as the settling check; run 1.2e-08 s; reduced corner set, never a recorded spec result (decision 0001).
- Extraction: `layout/dll_top/dll_top.gds` sha256 `8e55164aef4d275807f4b3a4f8d6f66fb0f35636252406cf8bf9f9c643aae244`; klt extract --deck sg13g2 --top dll_top --parasitics, klt 0.10.1.dev1554+g28e293d6a7a0 (lumped RC); run record `layout/dll_top/extract/README.md`
- Scope: ports T0..T8 of the extracted `dll_top`, the tap buffers, their top-level routes and whatever the netlist connects to them included. Capacitance to AC ground in the staged netlist is T0 8.8, T1 8.9, T2 9.1, T3 9.3, T4 96.0, T5 9.6, T6 9.8, T7 9.9, T8 153.5 fF: T4 and T8 carry 10.4x and 16.6x the median of the other seven. `klt extract` models no lateral coupling on the sg13g2 deck (2AMLogic/klayout-tools#9653).

## delay_range (extracted DUT)

- netlists: `layout/dll_top/extract/dll_top.pex.spice` sha256 `4e4a09b01517629e`, `sim/dut/dll_top_bench.spice` sha256 `1248b4fa7942de8d`
- ngspice (as run): ngspice 47; engine host: worker
- backend: batch
- batch jobs: {"delay_range": {"job_ids": ["klt-sim-03264cc66254", "klt-sim-0eadabd6117b", "klt-sim-bbd24711d71f", "klt-sim-b7f581c9c3e7", "klt-sim-b2aadd006f8e", "klt-sim-cabcfefa58ad", "klt-sim-94eaed67c34d"], "instance_types": ["c7i.4xlarge", "m7i.4xlarge"], "lifecycles": ["spot"]}}
- corners: mos_tt/1.2 V/27 C, mos_ss/1.08 V/125 C, mos_ff/1.32 V/-40 C

### tt/1.2V/27C

| VCTRL (V) | VCTRL / VDD | T0 (ps) | T4 (ps) | T8 (ps) | T8 / T | T8 at edge 6 (ps) |
|---|---|---|---|---|---|---|
| 1.200 | 1.0 | 175.4 | 933.1 | 1635.1 | 1.64 | 1634.3 |
| 1.080 | 0.9 | 175.4 | 937.0 | 1641.6 | 1.64 | 1642.7 |
| 0.960 | 0.8 | 175.6 | 952.5 | 1673.0 | 1.67 | 1673.6 |
| 0.840 | 0.7 | 175.6 | 987.5 | 1753.3 | 1.75 | 1753.5 |
| 0.720 | 0.6 | 175.6 | 1087.9 | 1951.3 | 1.95 | 1952.8 |
| 0.600 | 0.5 | - | - | no edge in the run | - | - |
| 0.480 | 0.4 | - | - | no edge in the run | - | - |

- tt: no measured control voltage makes one period; the shortest measured delay is 1635 ps = 1.64 T, at VCTRL 1.2 V; 2 lower control voltages (0.6 V down to 0.48 V) gave no T8 edge inside the run

### ss/1.08V/125C

| VCTRL (V) | VCTRL / VDD | T0 (ps) | T4 (ps) | T8 (ps) | T8 / T | T8 at edge 6 (ps) |
|---|---|---|---|---|---|---|
| 1.080 | 1.0 | 272.9 | 1432.1 | 3564.7 | 3.56 | 3561.1 |
| 0.972 | 0.9 | 272.9 | 1437.5 | 3560.7 | 3.56 | 3554.3 |
| 0.864 | 0.8 | 272.9 | 1461.9 | 3592.1 | 3.59 | 3579.9 |
| 0.756 | 0.7 | 272.9 | 1549.7 | 3761.7 | 3.76 | 3753.2 |
| 0.648 | 0.6 | - | - | no edge in the run | - | - |
| 0.540 | 0.5 | - | - | no edge in the run | - | - |
| 0.432 | 0.4 | - | - | no edge in the run | - | - |

- ss: no measured control voltage makes one period; the shortest measured delay is 3561 ps = 3.56 T, at VCTRL 0.972 V; 3 lower control voltages (0.648 V down to 0.432 V) gave no T8 edge inside the run

### ff/1.32V/-40C

| VCTRL (V) | VCTRL / VDD | T0 (ps) | T4 (ps) | T8 (ps) | T8 / T | T8 at edge 6 (ps) |
|---|---|---|---|---|---|---|
| 1.320 | 1.0 | 122.9 | 613.3 | 1072.2 | 1.07 | 1069.8 |
| 1.188 | 0.9 | 122.9 | 615.4 | 1076.1 | 1.08 | 1076.6 |
| 1.056 | 0.8 | 122.9 | 626.4 | 1094.6 | 1.09 | 1094.4 |
| 0.924 | 0.7 | 122.9 | 645.9 | 1133.8 | 1.13 | 1133.3 |
| 0.792 | 0.6 | 122.9 | 690.2 | 1220.7 | 1.22 | 1219.3 |
| 0.660 | 0.5 | 122.9 | 849.5 | 1535.4 | 1.54 | 1529.4 |
| 0.528 | 0.4 | - | - | no edge in the run | - | - |

- ff: no measured control voltage makes one period; the shortest measured delay is 1072 ps = 1.07 T, at VCTRL 1.32 V; 1 lower control voltage (0.528 V) gave no T8 edge inside the run


## delay_range_ctl (schematic control: not a post-layout result)

- netlists: `design/netlist/dll_top.spice` sha256 `bdfdacbc81482f61`, `sim/dut/dll_top_bench.spice` sha256 `1248b4fa7942de8d`
- ngspice (as run): ngspice 47; engine host: worker
- backend: batch
- batch jobs: {"delay_range_ctl": {"job_ids": ["klt-sim-2c2f325e1d29", "klt-sim-3822d4171850", "klt-sim-1183a7c1eb2f", "klt-sim-071e5d75e1a4", "klt-sim-29e01f5c9703", "klt-sim-d1f24d0bc841", "klt-sim-41f80b9ee931"], "instance_types": ["c7i.4xlarge", "m7i.4xlarge"], "lifecycles": ["spot"]}}
- corners: mos_tt/1.2 V/27 C, mos_ss/1.08 V/125 C, mos_ff/1.32 V/-40 C

### tt/1.2V/27C

| VCTRL (V) | VCTRL / VDD | T0 (ps) | T4 (ps) | T8 (ps) | T8 / T | T8 at edge 6 (ps) |
|---|---|---|---|---|---|---|
| 1.200 | 1.0 | 143.1 | 440.0 | 749.1 | 0.75 | 749.1 |
| 1.080 | 0.9 | 143.1 | 442.7 | 754.6 | 0.75 | 754.6 |
| 0.960 | 0.8 | 143.1 | 449.5 | 769.5 | 0.77 | 769.5 |
| 0.840 | 0.7 | 143.1 | 466.9 | 801.9 | 0.80 | 801.9 |
| 0.720 | 0.6 | 143.1 | 507.8 | 883.4 | 0.88 | 883.5 |
| 0.600 | 0.5 | 143.1 | 680.3 | 1217.3 | 1.22 | 1218.7 |
| 0.480 | 0.4 | - | - | no edge in the run | - | - |

- tt: one period lies between VCTRL 0.72 V and 0.60 V, at about 0.68 V by secant; the shortest measured delay is 749 ps = 0.75 T, at VCTRL 1.2 V; 1 lower control voltage (0.48 V) gave no T8 edge inside the run

### ss/1.08V/125C

| VCTRL (V) | VCTRL / VDD | T0 (ps) | T4 (ps) | T8 (ps) | T8 / T | T8 at edge 6 (ps) |
|---|---|---|---|---|---|---|
| 1.080 | 1.0 | 219.1 | 690.8 | 1174.0 | 1.17 | 1174.0 |
| 0.972 | 0.9 | 219.1 | 695.8 | 1183.9 | 1.18 | 1183.9 |
| 0.864 | 0.8 | 219.1 | 707.9 | 1208.6 | 1.21 | 1208.7 |
| 0.756 | 0.7 | 219.1 | 739.8 | 1272.6 | 1.27 | 1272.8 |
| 0.648 | 0.6 | 219.1 | 829.2 | 1445.3 | 1.45 | 1446.0 |
| 0.540 | 0.5 | 219.1 | 1189.4 | 2129.8 | 2.13 | 2135.6 |
| 0.432 | 0.4 | - | - | no edge in the run | - | - |

- ss: no measured control voltage makes one period; the shortest measured delay is 1174 ps = 1.17 T, at VCTRL 1.08 V; 1 lower control voltage (0.432 V) gave no T8 edge inside the run

### ff/1.32V/-40C

| VCTRL (V) | VCTRL / VDD | T0 (ps) | T4 (ps) | T8 (ps) | T8 / T | T8 at edge 6 (ps) |
|---|---|---|---|---|---|---|
| 1.320 | 1.0 | 102.0 | 301.7 | 510.4 | 0.51 | 510.4 |
| 1.188 | 0.9 | 102.0 | 302.9 | 513.7 | 0.51 | 513.7 |
| 1.056 | 0.8 | 102.0 | 306.4 | 520.6 | 0.52 | 520.6 |
| 0.924 | 0.7 | 102.0 | 314.1 | 537.3 | 0.54 | 537.3 |
| 0.792 | 0.6 | 102.0 | 332.2 | 572.5 | 0.57 | 572.5 |
| 0.660 | 0.5 | 102.0 | 394.9 | 695.4 | 0.70 | 695.5 |
| 0.528 | 0.4 | 102.0 | 759.2 | 1406.2 | 1.41 | 1409.6 |

- ff: one period lies between VCTRL 0.66 V and 0.53 V, at about 0.60 V by secant; the shortest measured delay is 510 ps = 0.51 T, at VCTRL 1.32 V


## Simulator notices

- delay_range.envelope.json mos_tt/Vdd=1.200_vc=1.200V/27C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_tt/Vdd=1.200_vc=1.080V/27C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_tt/Vdd=1.200_vc=0.960V/27C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_tt/Vdd=1.200_vc=0.840V/27C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_tt/Vdd=1.200_vc=0.720V/27C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_tt/Vdd=1.200_vc=0.600V/27C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_tt/Vdd=1.200_vc=0.480V/27C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_ss/Vdd=1.080_vc=1.080V/125C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_ss/Vdd=1.080_vc=0.972V/125C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_ss/Vdd=1.080_vc=0.864V/125C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_ss/Vdd=1.080_vc=0.756V/125C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_ss/Vdd=1.080_vc=0.648V/125C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_ss/Vdd=1.080_vc=0.540V/125C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_ss/Vdd=1.080_vc=0.432V/125C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_ff/Vdd=1.320_vc=1.320V/-40C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_ff/Vdd=1.320_vc=1.188V/-40C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_ff/Vdd=1.320_vc=1.056V/-40C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range.envelope.json mos_ff/Vdd=1.320_vc=1.056V/-40C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range.envelope.json mos_ff/Vdd=1.320_vc=0.924V/-40C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_ff/Vdd=1.320_vc=0.792V/-40C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json mos_ff/Vdd=1.320_vc=0.660V/-40C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range.envelope.json mos_ff/Vdd=1.320_vc=0.660V/-40C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range.envelope.json mos_ff/Vdd=1.320_vc=0.528V/-40C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range.envelope.json: optional measurements absent in 6 unit(s), T8 and the taps after it giving no edge inside the run at the lowest control voltages (the tables mark them)
- delay_range_ctl.envelope.json mos_tt/Vdd=1.200_vc=1.200V/27C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_tt/Vdd=1.200_vc=1.200V/27C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_tt/Vdd=1.200_vc=1.080V/27C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_tt/Vdd=1.200_vc=1.080V/27C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_tt/Vdd=1.200_vc=0.960V/27C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_tt/Vdd=1.200_vc=0.960V/27C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_tt/Vdd=1.200_vc=0.840V/27C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_tt/Vdd=1.200_vc=0.840V/27C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_tt/Vdd=1.200_vc=0.720V/27C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_tt/Vdd=1.200_vc=0.720V/27C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_tt/Vdd=1.200_vc=0.600V/27C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_tt/Vdd=1.200_vc=0.600V/27C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_tt/Vdd=1.200_vc=0.480V/27C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_tt/Vdd=1.200_vc=0.480V/27C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_ss/Vdd=1.080_vc=1.080V/125C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_ss/Vdd=1.080_vc=1.080V/125C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_ss/Vdd=1.080_vc=0.972V/125C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_ss/Vdd=1.080_vc=0.972V/125C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_ss/Vdd=1.080_vc=0.864V/125C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_ss/Vdd=1.080_vc=0.864V/125C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_ss/Vdd=1.080_vc=0.756V/125C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range_ctl.envelope.json mos_ss/Vdd=1.080_vc=0.648V/125C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_ss/Vdd=1.080_vc=0.648V/125C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_ss/Vdd=1.080_vc=0.540V/125C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_ss/Vdd=1.080_vc=0.540V/125C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_ss/Vdd=1.080_vc=0.432V/125C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_ss/Vdd=1.080_vc=0.432V/125C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_ff/Vdd=1.320_vc=1.320V/-40C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_ff/Vdd=1.320_vc=1.320V/-40C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_ff/Vdd=1.320_vc=1.188V/-40C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_ff/Vdd=1.320_vc=1.188V/-40C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_ff/Vdd=1.320_vc=1.056V/-40C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_ff/Vdd=1.320_vc=1.056V/-40C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_ff/Vdd=1.320_vc=0.924V/-40C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range_ctl.envelope.json mos_ff/Vdd=1.320_vc=0.792V/-40C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_ff/Vdd=1.320_vc=0.792V/-40C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_ff/Vdd=1.320_vc=0.660V/-40C: [nonconvergence] Warning: Dynamic gmin stepping failed
- delay_range_ctl.envelope.json mos_ff/Vdd=1.320_vc=0.660V/-40C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
- delay_range_ctl.envelope.json mos_ff/Vdd=1.320_vc=0.528V/-40C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- delay_range_ctl.envelope.json: optional measurements absent in 2 unit(s), T8 and the taps after it giving no edge inside the run at the lowest control voltages (the tables mark them)

