# dll_top smoke record

Simulated, never measured. The DUT is the item-1 netlist `design/netlist/dll_top.spice`, closed loop, 1 GHz, from the minimum-delay start (EN low for the first 5 ns). The gates are smoke gates fixed in `sim/dll-top-smoke/summarize.py` before this run, not spec numbers; the reduced corner set is never a recorded spec result (spec/decisions/0001). The delay line's PMOS-head bias `VBP` is generated inside `dll_top` by `vbp_gen` (issue #356); the deck drives no bias.

- sg13g2-dll commit: `4093c22f1b2d190e7581882ee1ef2f0627c05887` (working tree dirty under sim/)
- PDK pin: IHP-Open-PDK `v0.3.0` (`sim/pdk.json`)
- OSDI models (sha256 of the binaries the run loaded): `psp103.osdi` 2e4299c4683997e2…; `psp103_nqs.osdi` 839b164483205601…; `r3_cmc.osdi` 4fead17bc2e9cbfe…; `mosvar.osdi` 25e64a374ab523db…
- OSDI build: `sim/harness/common/build-osdi.sh` (OpenVAF-Reloaded v24.0.1mob), see `reuse.lock.json`
- ngspice (as run): ngspice 47; engine host: worker
- backend: batch
- batch jobs: {"dll": {"job_id": "klt-sim-ff6092e71660", "instance_type": "c7i.4xlarge", "ami_id": null, "lifecycle": "spot"}}
- klt: klt 0.10.1.dev1496+gb42f53c274d3

Simulator notices the envelope recorded (no error: the gates below were still graded):

    - mos_tt/1.200V/27C: [nonconvergence] Warning: Dynamic gmin stepping failed
    - mos_tt/1.200V/27C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
    - mos_ss/1.080V/125C: [nonconvergence] Warning: Dynamic gmin stepping failed
    - mos_ss/1.080V/125C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)
    - mos_ff/1.320V/-40C: [nonconvergence] Warning: Dynamic gmin stepping failed
    - mos_ff/1.320V/-40C: [dc_homotopy_recovery] DC operating point recovered via source stepping after dynamic gmin stepping failed, true gmin stepping failed (recovered via source_stepping)

- DUT netlist `design/netlist/dll_top.spice`: `sha256:bdfdacbc81482f618bb76fdf2cd98cf3b6077eb76c589e02d6094cc492f10d3c`
- deck `decks/dll_1GHz.spice`: `sha256:7d90f1de842ce919e43d6bb84f3a6aae59bdad820d43496a79f02c4830d86b20`

## mos_tt/1.200V/27C (mos_tt, Vdd 1.2 V, 27 C)

| gate | check | result |
|---|---|---|
| S1 | RST falls within 20 ns of EN rising | FAIL |
| S2 | RST stays low from 20 ns to the end | FAIL |
| S3 | OVER is not asserted at power-up | FAIL |
| S4 | REFM toggles after the release | FAIL |
| S5 | tap N lags REF by one period at cycle 297 (within 2 % of T) | FAIL |
| S6 | VCTRL is at least 0.1 VDD from both rails in the last 64 cycles | FAIL |
| S7 | VCTRL moves less than 5 mV peak to peak in the last 64 cycles | pass |
| S8 | tap N toggles through the last 64 cycles | pass |
| S9 | LOCK is high through the last 64 cycles | FAIL |

Normalized nodes (`*n`) are fractions of this corner's VDD. `d8_c<N>` is tap N's N-th rising edge after REF's, at VDD/2.

| measurement | value |
|---|---|
| rst_min_a | 0.9998 |
| rst_min_b | 0.9999 |
| rst_min_c | 0.9999 |
| rst_min_late | 0.9999 |
| rst_max_late | 1 |
| rst_max_20_60 | 1 |
| rst_max_60_120 | 1 |
| rst_max_120_300 | 1 |
| over_max_early | 1.001 |
| b_up_max_early | 1.028 |
| a_up_max_early | 1.028 |
| a_dn_max_early | 0.007661 |
| over_max_late | 1.001 |
| refm_min_late | -0.00102 |
| refm_max_late | 0.001036 |
| t8_max_late | 1.039 |
| t8_min_late | -0.01307 |
| vc_max_late | 1.199 |
| vc_min_late | 1.199 |
| vcn_min_late | 0.9989 |
| vcn_max_late | 0.999 |
| lock_min_late | 2.883e-08 |
| lock_max_all | 7.212e-06 |
| i_vdd_late (mean supply current drawn) | 1.67 mA |
| d8_c5 | 0.7491 ns |
| d8_c10 | 0.7491 ns |
| d8_c20 | 0.7491 ns |
| d8_c40 | 0.7491 ns |
| d8_c60 | 0.7491 ns |
| d8_c80 | 0.7491 ns |
| d8_c90 | 0.7491 ns |
| d8_c100 | 0.7491 ns |
| d8_c150 | 0.7491 ns |
| d8_c200 | 0.7491 ns |
| d8_c250 | 0.7491 ns |
| d8_c297 | 0.7491 ns |

Verdict: **FAIL**

First failing stage: `supervisor.win_det`. OVER is asserted before EN rises, with the delay line at its minimum delay: the power-up samples are b_up=1, a_up=1, a_dn=0 (1, 0 in fractions of VDD; ? is neither), so OVER = b_up & a_up & ~a_dn holds, `set` is held and RST cannot release. Tap N sits 0.749 ns after REF at cycle 5.

## mos_ss/1.080V/125C (mos_ss, Vdd 1.08 V, 125 C)

| gate | check | result |
|---|---|---|
| S1 | RST falls within 20 ns of EN rising | pass |
| S2 | RST stays low from 20 ns to the end | pass |
| S3 | OVER is not asserted at power-up | pass |
| S4 | REFM toggles after the release | pass |
| S5 | tap N lags REF by one period at cycle 297 (within 2 % of T) | FAIL |
| S6 | VCTRL is at least 0.1 VDD from both rails in the last 64 cycles | pass |
| S7 | VCTRL moves less than 5 mV peak to peak in the last 64 cycles | FAIL |
| S8 | tap N toggles through the last 64 cycles | pass |
| S9 | LOCK is high through the last 64 cycles | FAIL |

Normalized nodes (`*n`) are fractions of this corner's VDD. `d8_c<N>` is tap N's N-th rising edge after REF's, at VDD/2.

| measurement | value |
|---|---|
| rst_min_a | 0.002256 |
| rst_min_b | -0.0003876 |
| rst_min_c | -0.0003912 |
| rst_min_late | -0.0007001 |
| rst_max_late | 0.01176 |
| rst_max_20_60 | 0.01176 |
| rst_max_60_120 | 0.0003197 |
| rst_max_120_300 | 0.00032 |
| over_max_early | 0.0002119 |
| b_up_max_early | 1.028 |
| a_up_max_early | 0.009242 |
| a_dn_max_early | 1.026 |
| over_max_late | 0.0002206 |
| refm_min_late | -0.04678 |
| refm_max_late | 1.066 |
| t8_max_late | 1.034 |
| t8_min_late | -0.01338 |
| vc_max_late | 0.7872 |
| vc_min_late | 0.7623 |
| vcn_min_late | 0.7058 |
| vcn_max_late | 0.7289 |
| lock_min_late | 7.499e-07 |
| lock_max_all | 1.668e-06 |
| i_vdd_late (mean supply current drawn) | 1.665 mA |
| d8_c5 | 1.174 ns |
| d8_c10 | 1.175 ns |
| d8_c20 | 1.177 ns |
| d8_c40 | 1.183 ns |
| d8_c60 | 1.189 ns |
| d8_c80 | 1.195 ns |
| d8_c90 | 1.199 ns |
| d8_c100 | 1.202 ns |
| d8_c150 | 1.219 ns |
| d8_c200 | 1.236 ns |
| d8_c250 | 1.252 ns |
| d8_c297 | 1.265 ns |

Verdict: **FAIL**

First failing stage: `delay_line`. RST stays low but tap N lags REF by 1.265 ns at cycle 297, more than one period: the line's minimum delay already exceeds one period at this corner (1.174 ns at cycle 5). VCTRL is 0.762 to 0.787 V in the last 64 cycles.

## mos_ff/1.320V/-40C (mos_ff, Vdd 1.32 V, -40 C)

| gate | check | result |
|---|---|---|
| S1 | RST falls within 20 ns of EN rising | pass |
| S2 | RST stays low from 20 ns to the end | FAIL |
| S3 | OVER is not asserted at power-up | pass |
| S4 | REFM toggles after the release | pass |
| S5 | tap N lags REF by one period at cycle 297 (within 2 % of T) | FAIL |
| S6 | VCTRL is at least 0.1 VDD from both rails in the last 64 cycles | FAIL |
| S7 | VCTRL moves less than 5 mV peak to peak in the last 64 cycles | FAIL |
| S8 | tap N toggles through the last 64 cycles | pass |
| S9 | LOCK is high through the last 64 cycles | FAIL |

Normalized nodes (`*n`) are fractions of this corner's VDD. `d8_c<N>` is tap N's N-th rising edge after REF's, at VDD/2.

| measurement | value |
|---|---|
| rst_min_a | -0.0003078 |
| rst_min_b | -0.0004256 |
| rst_min_c | -0.0005722 |
| rst_min_late | -0.04063 |
| rst_max_late | 1.034 |
| rst_max_20_60 | 0.0003931 |
| rst_max_60_120 | 1.03 |
| rst_max_120_300 | 1.034 |
| over_max_early | 0.0007836 |
| b_up_max_early | 0.009375 |
| a_up_max_early | 1.029 |
| a_dn_max_early | 1.015 |
| over_max_late | 1.045 |
| refm_min_late | -0.01584 |
| refm_max_late | 1.054 |
| t8_max_late | 1.037 |
| t8_min_late | -0.01487 |
| vc_max_late | 1.327 |
| vc_min_late | 0.6079 |
| vcn_min_late | 0.4605 |
| vcn_max_late | 1.005 |
| lock_min_late | -1.938e-07 |
| lock_max_all | 1.4e-06 |
| i_vdd_late (mean supply current drawn) | 2.613 mA |
| d8_c5 | 0.5103 ns |
| d8_c10 | 0.511 ns |
| d8_c20 | 0.5132 ns |
| d8_c40 | 0.5239 ns |
| d8_c60 | 0.5496 ns |
| d8_c80 | 0.6292 ns |
| d8_c90 | 0.729 ns |
| d8_c100 | 0.5581 ns |
| d8_c150 | 0.5544 ns |
| d8_c200 | 0.5089 ns |
| d8_c250 | 0.5714 ns |
| d8_c297 | 0.5123 ns |

Verdict: **FAIL**

First failing stage: `supervisor.win_det`. RST is released between 5 and 6 ns and re-asserted between 60 and 120 ns, with OVER high: the over-delay window detector fired while the loop was still acquiring, and the reset returned the delay line to its minimum delay. Tap N after REF: 0.510 ns at cycle 5, 0.511 ns at cycle 10, 0.513 ns at cycle 20, 0.524 ns at cycle 40, 0.550 ns at cycle 60, 0.629 ns at cycle 80, 0.729 ns at cycle 90, 0.558 ns at cycle 100, 0.554 ns at cycle 150, 0.509 ns at cycle 200, 0.571 ns at cycle 250, 0.512 ns at cycle 297.

RESULT: FAIL
