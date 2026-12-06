# dll_top smoke record

Simulated, never measured. The DUT is the item-1 netlist `design/netlist/dll_top.spice`, closed loop, 1 GHz, from the minimum-delay start (EN low for the first 5 ns). The gates are smoke gates fixed in `sim/dll-top-smoke/summarize.py` before this run, not spec numbers; the reduced corner set is never a recorded spec result (spec/decisions/0001). `VBP` is driven at VDD - VCTRL by an ideal source in the deck, because no cell of the design generates the delay line's PMOS-head bias.

- sg13g2-dll commit: `ec16e838f19948931efa0970293be277c6e210d0` (working tree dirty under sim/)
- PDK pin: IHP-Open-PDK `v0.3.0` (`sim/pdk.json`)
- OSDI models (sha256 of the binaries the run loaded): `psp103.osdi` 2e4299c4683997e2…; `psp103_nqs.osdi` 839b164483205601…; `r3_cmc.osdi` 4fead17bc2e9cbfe…; `mosvar.osdi` 25e64a374ab523db…
- OSDI build: `sim/harness/common/build-osdi.sh` (OpenVAF-Reloaded v24.0.1mob), see `reuse.lock.json`
- ngspice (as run): ngspice 47; engine host: worker
- backend: batch
- batch jobs: {"dll": {"job_id": "klt-sim-b8ac75bcc19e", "instance_type": "c7i.4xlarge", "ami_id": "ami-09c14f55df4958cbd", "lifecycle": "spot"}}
- klt: klt 0.9.2

Simulator notices the envelope recorded (no error: the gates below were still graded):

    - mos_tt/1.200V/27C: [nonconvergence] Warning: Dynamic gmin stepping failed
    - mos_ss/1.080V/125C: [nonconvergence] Warning: Dynamic gmin stepping failed

- DUT netlist `design/netlist/dll_top.spice`: `sha256:21b15ab7f263664ab04c35428793ce488d81fe5e1493c09af718219375845b43`
- deck `decks/dll_1GHz.spice`: `sha256:d80b72ee044ddc73a6ae5ee992ef4de9ac88f559e11fc8dc8551d7c38f6867cf`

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
| a_dn_max_early | 0.007662 |
| over_max_late | 1.001 |
| refm_min_late | -0.00102 |
| refm_max_late | 0.001036 |
| t8_max_late | 1.041 |
| t8_min_late | -0.01247 |
| vc_max_late | 1.199 |
| vc_min_late | 1.199 |
| vcn_min_late | 0.9989 |
| vcn_max_late | 0.999 |
| lock_min_late | 2.893e-08 |
| lock_max_all | 7.343e-06 |
| i_vdd_late (mean supply current drawn) | 1.519 mA |
| d8_c5 | 0.7404 ns |
| d8_c10 | 0.7404 ns |
| d8_c20 | 0.7404 ns |
| d8_c40 | 0.7404 ns |
| d8_c60 | 0.7404 ns |
| d8_c80 | 0.7404 ns |
| d8_c90 | 0.7404 ns |
| d8_c100 | 0.7404 ns |
| d8_c150 | 0.7404 ns |
| d8_c200 | 0.7404 ns |
| d8_c250 | 0.7404 ns |
| d8_c297 | 0.7404 ns |

Verdict: **FAIL**

First failing stage: `supervisor.win_det`. OVER is asserted before EN rises, with the delay line at its minimum delay: the power-up samples are b_up=1, a_up=1, a_dn=0 (1, 0 in fractions of VDD; ? is neither), so OVER = b_up & a_up & ~a_dn holds, `set` is held and RST cannot release. Tap N sits 0.740 ns after REF at cycle 5.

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
| rst_min_a | 0.002255 |
| rst_min_b | -0.000388 |
| rst_min_c | -0.0003916 |
| rst_min_late | -0.0004058 |
| rst_max_late | 0.01268 |
| rst_max_20_60 | 0.01268 |
| rst_max_60_120 | 0.0003197 |
| rst_max_120_300 | 0.00032 |
| over_max_early | 0.000212 |
| b_up_max_early | 1.028 |
| a_up_max_early | 0.009242 |
| a_dn_max_early | 1.026 |
| over_max_late | 0.000228 |
| refm_min_late | -0.04678 |
| refm_max_late | 1.066 |
| t8_max_late | 1.033 |
| t8_min_late | -0.01339 |
| vc_max_late | 0.7827 |
| vc_min_late | 0.7587 |
| vcn_min_late | 0.7025 |
| vcn_max_late | 0.7247 |
| lock_min_late | 7.499e-07 |
| lock_max_all | 1.668e-06 |
| i_vdd_late (mean supply current drawn) | 1.546 mA |
| d8_c5 | 1.152 ns |
| d8_c10 | 1.154 ns |
| d8_c20 | 1.161 ns |
| d8_c40 | 1.172 ns |
| d8_c60 | 1.182 ns |
| d8_c80 | 1.192 ns |
| d8_c90 | 1.196 ns |
| d8_c100 | 1.2 ns |
| d8_c150 | 1.22 ns |
| d8_c200 | 1.238 ns |
| d8_c250 | 1.254 ns |
| d8_c297 | 1.267 ns |

Verdict: **FAIL**

First failing stage: `delay_line`. RST stays low but tap N lags REF by 1.267 ns at cycle 297, more than one period: the line's minimum delay already exceeds one period at this corner (1.152 ns at cycle 5). VCTRL is 0.759 to 0.783 V in the last 64 cycles.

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
| rst_min_a | -0.0003077 |
| rst_min_b | -0.0004257 |
| rst_min_c | -0.0004797 |
| rst_min_late | -0.02096 |
| rst_max_late | 1.025 |
| rst_max_20_60 | 0.0003932 |
| rst_max_60_120 | 1.025 |
| rst_max_120_300 | 1.025 |
| over_max_early | 0.0006198 |
| b_up_max_early | 0.009228 |
| a_up_max_early | 1.029 |
| a_dn_max_early | 1.017 |
| over_max_late | 1.039 |
| refm_min_late | -0.01584 |
| refm_max_late | 1.054 |
| t8_max_late | 1.037 |
| t8_min_late | -0.01497 |
| vc_max_late | 1.328 |
| vc_min_late | 0.6096 |
| vcn_min_late | 0.4618 |
| vcn_max_late | 1.006 |
| lock_min_late | -2.86e-07 |
| lock_max_all | 3.225e-07 |
| i_vdd_late (mean supply current drawn) | 2.462 mA |
| d8_c5 | 0.506 ns |
| d8_c10 | 0.5085 ns |
| d8_c20 | 0.5135 ns |
| d8_c40 | 0.5268 ns |
| d8_c60 | 0.557 ns |
| d8_c80 | 0.6541 ns |
| d8_c90 | 0.7693 ns |
| d8_c100 | 0.5093 ns |
| d8_c150 | 0.5618 ns |
| d8_c200 | 0.5153 ns |
| d8_c250 | 0.612 ns |
| d8_c297 | 0.52 ns |

Verdict: **FAIL**

First failing stage: `supervisor.win_det`. RST is released between 5 and 6 ns and re-asserted between 60 and 120 ns, with OVER high: the over-delay window detector fired while the loop was still acquiring, and the reset returned the delay line to its minimum delay. Tap N after REF: 0.506 ns at cycle 5, 0.508 ns at cycle 10, 0.514 ns at cycle 20, 0.527 ns at cycle 40, 0.557 ns at cycle 60, 0.654 ns at cycle 80, 0.769 ns at cycle 90, 0.509 ns at cycle 100, 0.562 ns at cycle 150, 0.515 ns at cycle 200, 0.612 ns at cycle 250, 0.520 ns at cycle 297.

RESULT: FAIL
