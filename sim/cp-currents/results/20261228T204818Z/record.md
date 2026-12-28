# cp-currents record

Charge pump (`design/cp.sch`) with `cp_bias`, VOUT held by an ideal source at 0.6 V, mos_tt/1.2 V/27 C, mos_ss/1.08 V/125 C, mos_ff/1.32 V/-40 C, one `klt sim` request.
Simulated, never measured. Criteria K1-K6 are in `sim/cp-currents/summarize.py`.

Delay-sanity run for K_dl: `sim/delay-sanity/results/20261105T080322Z` (1GHz_{ss,tt,ff}.envelope.json; copies in `delay-sanity/`).

| corner | I_up uA | I_dn uA | mismatch | leak nA | I(Vdd) idle uA | both-on net uA | VDUMP-VOUT mV (0.3/0.6/0.9 V) | dump slope | K_dl ns/V | K_dl*I/C |
|---|---|---|---|---|---|---|---|---|---|---|
| mos_tt/1.2V/27C | 9.13 | 11.07 | 0.19 | -8.12 | 50.2 | -1.94 | 4/-8/-29 | 0.95 | 1.18 | 0.013 |
| mos_ss/1.08V/125C | 5.14 | 6.44 | 0.22 | -41.21 | 29.0 | -1.30 | 2/-14/-73 | 0.88 | 0.83 | 0.005 |
| mos_ff/1.32V/-40C | 16.63 | 18.55 | 0.11 | 2.70 | 87.8 | -1.92 | 8/-2/-14 | 0.96 | 4.91 | 0.091 |

K1–K6: PASS (pinned delay line).

## Pulse charge (decision 0025)

DUT with both legs connected.
Widths are at half supply. Q through +4 ns and Q_tail subtract 5 ns and 13 ns, respectively, of the midpoint idle current from 25–35 ns with both pins low. Tail charge and late current must meet their limits across the full idle range. Single-leg charges are positive in the intended direction. BOTH and the late extrema are signed into VOUT. K7 grades both window ends. K8 integrates complete 1 GHz periods.

### mos_tt/1.2V/27C

Before drive, idle current spans 0.004089 to 0.004093 nA. The reference is 0.004091 nA with ±2.22e-06 nA observed variation, equivalent to ±2.886e-08 fC over 13 ns.

| pins | width at VDD/2 (ps) | Q to +4 ns (fC) | I × width (fC) | Q_tail (fC) | worst-case tail magnitude (fC) | tail allowance (fC) | Q to +17 ns (fC) | late min / max (nA) | late current excursion |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| UP | 88 | 0.162 | 0.804 | -0.003 | 0.003 | 0.183 | 0.159 | -37.12 / 35.45 | no |
| DN | 88 | 0.485 | 0.974 | 0.006 | 0.006 | 0.221 | 0.491 | -12.08 / 8.85 | no |
| BOTH | 88 | -0.309 | — | -0.009 | 0.009 | 0.183 | -0.318 | -49.16 / 42.13 | no |
| UP | 131 | 0.633 | 1.197 | 0.003 | 0.003 | 0.183 | 0.637 | -34.14 / 38.59 | no |
| DN | 131 | 1.112 | 1.450 | 0.014 | 0.014 | 0.221 | 1.126 | -16.02 / 8.00 | no |
| BOTH | 131 | -0.480 | — | -0.011 | 0.011 | 0.183 | -0.491 | -48.94 / 40.72 | no |
| UP | 200 | 1.366 | 1.827 | 0.014 | 0.014 | 0.183 | 1.379 | -32.96 / 44.70 | no |
| DN | 200 | 1.912 | 2.214 | 0.025 | 0.025 | 0.221 | 1.936 | -22.02 / 7.81 | no |
| BOTH | 200 | -0.550 | — | -0.011 | 0.011 | 0.183 | -0.561 | -49.18 / 40.67 | no |
| UP | 208 | 1.447 | 1.900 | 0.015 | 0.015 | 0.183 | 1.462 | -32.91 / 45.39 | no |
| DN | 208 | 2.001 | 2.303 | 0.026 | 0.026 | 0.221 | 2.027 | -22.74 / 7.81 | no |
| BOTH | 208 | -0.559 | — | -0.011 | 0.011 | 0.183 | -0.570 | -49.22 / 40.67 | no |
| UP | 300 | 2.353 | 2.740 | 0.028 | 0.028 | 0.183 | 2.381 | -32.60 / 53.12 | no |
| DN | 300 | 3.016 | 3.322 | 0.040 | 0.040 | 0.221 | 3.057 | -30.88 / 7.85 | no |
| UP | 500 | 4.221 | 4.567 | 0.058 | 0.058 | 0.183 | 4.279 | -32.43 / 69.96 | no |
| DN | 500 | 5.203 | 5.536 | 0.074 | 0.074 | 0.221 | 5.276 | -49.50 / 8.05 | no |

| K7 leg | window end (ns) | G (µA) | extrapolated B (fC) | gain error over span (fC) | max residual (fC) | allowance (fC) | grade |
|---|---:|---:|---:|---:|---:|---:|---|
| UP | +4 | 9.850 | -0.704 | 0.295 | 0.102 | 0.183 | FAIL |
| DN | +4 | 11.452 | -0.523 | 0.157 | 0.144 | 0.221 | PASS |
| UP | +17 | 9.999 | -0.720 | 0.356 | 0.102 | 0.183 | FAIL |
| DN | +17 | 11.616 | -0.532 | 0.224 | 0.145 | 0.221 | FAIL |

K8 signed charge ranges over cycles 32 and 61–64, in fC. Offsets give UP width minus DN width.
The equal-width allowance is 0.197 fC. The settling limit at each offset is 0.00197 fC.

| overlap (ps) | −20 ps (min … max) | 0 ps (min … max) | +20 ps (min … max) | grade |
|---:|---:|---:|---:|---|
| 88 | -0.6197 … -0.6197 | -0.2977 … -0.2977 | -0.08941 … -0.0888 | FAIL |
| 131 | -0.6867 … -0.6867 | -0.4516 … -0.4516 | -0.2302 … -0.2302 | FAIL |
| 200 | -0.7222 … -0.7222 | -0.5046 … -0.5046 | -0.3003 … -0.3003 | FAIL |
| 208 | -0.7284 … -0.7284 | -0.5117 … -0.5117 | -0.3083 … -0.3083 | FAIL |

### mos_ss/1.08V/125C

Before drive, idle current spans 0.1425 to 0.1425 nA. The reference is 0.1425 nA with ±1.5e-06 nA observed variation, equivalent to ±1.95e-08 fC over 13 ns.

| pins | width at VDD/2 (ps) | Q to +4 ns (fC) | I × width (fC) | Q_tail (fC) | worst-case tail magnitude (fC) | tail allowance (fC) | Q to +17 ns (fC) | late min / max (nA) | late current excursion |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| UP | 88 | -0.001 | 0.453 | -0.003 | 0.003 | 0.103 | -0.004 | -8.13 / 7.59 | no |
| DN | 88 | 0.125 | 0.567 | 0.003 | 0.003 | 0.129 | 0.127 | -10.20 / 10.17 | no |
| BOTH | 88 | -0.120 | — | -0.006 | 0.006 | 0.103 | -0.125 | -18.39 / 16.74 | no |
| UP | 131 | -0.002 | 0.674 | -0.004 | 0.004 | 0.103 | -0.006 | -23.77 / 23.74 | no |
| DN | 131 | 0.521 | 0.844 | 0.013 | 0.013 | 0.129 | 0.533 | -8.67 / 6.41 | no |
| BOTH | 131 | -0.522 | — | -0.016 | 0.016 | 0.103 | -0.538 | -32.52 / 27.23 | no |
| UP | 200 | 0.365 | 1.028 | 0.006 | 0.006 | 0.103 | 0.371 | -26.47 / 30.55 | no |
| DN | 200 | 1.006 | 1.288 | 0.025 | 0.025 | 0.129 | 1.031 | -10.41 / 5.39 | no |
| BOTH | 200 | -0.642 | — | -0.019 | 0.019 | 0.103 | -0.662 | -36.86 / 30.42 | no |
| UP | 208 | 0.410 | 1.070 | 0.007 | 0.007 | 0.103 | 0.417 | -26.27 / 30.82 | no |
| DN | 208 | 1.059 | 1.339 | 0.027 | 0.027 | 0.129 | 1.085 | -10.66 / 5.34 | no |
| BOTH | 208 | -0.651 | — | -0.019 | 0.019 | 0.103 | -0.670 | -36.89 / 30.36 | no |
| UP | 300 | 0.913 | 1.543 | 0.020 | 0.020 | 0.103 | 0.933 | -24.15 / 33.64 | no |
| DN | 300 | 1.651 | 1.932 | 0.042 | 0.042 | 0.129 | 1.694 | -13.66 / 5.05 | no |
| UP | 500 | 1.954 | 2.571 | 0.049 | 0.049 | 0.103 | 2.003 | -23.78 / 39.31 | no |
| DN | 500 | 2.915 | 3.220 | 0.076 | 0.076 | 0.129 | 2.991 | -20.40 / 4.81 | no |

| K7 leg | window end (ns) | G (µA) | extrapolated B (fC) | gain error over span (fC) | max residual (fC) | allowance (fC) | grade |
|---|---:|---:|---:|---:|---:|---:|---|
| UP | +4 | 4.746 | -0.419 | 0.163 | 0.205 | 0.103 | FAIL |
| DN | +4 | 6.773 | -0.471 | 0.137 | 0.122 | 0.129 | FAIL |
| UP | +17 | 4.872 | -0.433 | 0.111 | 0.211 | 0.103 | FAIL |
| DN | +17 | 6.951 | -0.484 | 0.210 | 0.125 | 0.129 | FAIL |

K8 signed charge ranges over cycles 32 and 61–64, in fC. Offsets give UP width minus DN width.
The equal-width allowance is 0.09492 fC. The settling limit at each offset is 0.0009492 fC.

| overlap (ps) | −20 ps (min … max) | 0 ps (min … max) | +20 ps (min … max) | grade |
|---:|---:|---:|---:|---|
| 88 | -0.3263 … -0.3263 | -0.1242 … -0.1242 | -0.1427 … -0.1418 | FAIL |
| 131 | -0.6342 … -0.6342 | -0.49 … -0.49 | -0.3877 … -0.3877 | FAIL |
| 200 | -0.6981 … -0.6981 | -0.5747 … -0.5747 | -0.4622 … -0.4622 | FAIL |
| 208 | -0.7025 … -0.7025 | -0.5801 … -0.5801 | -0.4681 … -0.4681 | FAIL |

### mos_ff/1.32V/-40C

Before drive, idle current spans 0.01203 to 0.01203 nA. The reference is 0.01203 nA with ±2.7e-06 nA observed variation, equivalent to ±3.51e-08 fC over 13 ns.

| pins | width at VDD/2 (ps) | Q to +4 ns (fC) | I × width (fC) | Q_tail (fC) | worst-case tail magnitude (fC) | tail allowance (fC) | Q to +17 ns (fC) | late min / max (nA) | late current excursion |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| UP | 88 | 0.928 | 1.463 | -0.001 | 0.001 | 0.333 | 0.928 | -56.77 / 58.12 | no |
| DN | 88 | 1.111 | 1.632 | 0.002 | 0.002 | 0.371 | 1.113 | -11.19 / 8.07 | no |
| BOTH | 88 | -0.167 | — | -0.002 | 0.002 | 0.333 | -0.169 | -67.87 / 62.94 | no |
| UP | 131 | 1.871 | 2.178 | 0.000 | 0.000 | 0.333 | 1.871 | -55.40 / 61.11 | no |
| DN | 131 | 2.011 | 2.430 | 0.003 | 0.003 | 0.371 | 2.014 | -13.93 / 8.24 | no |
| BOTH | 131 | -0.149 | — | -0.003 | 0.003 | 0.333 | -0.151 | -67.53 / 63.09 | no |
| UP | 200 | 3.168 | 3.326 | 0.002 | 0.002 | 0.333 | 3.170 | -54.92 / 65.90 | no |
| DN | 200 | 3.311 | 3.710 | 0.005 | 0.005 | 0.371 | 3.316 | -18.28 / 8.56 | no |
| BOTH | 200 | -0.151 | — | -0.002 | 0.002 | 0.333 | -0.153 | -67.34 / 63.59 | no |
| UP | 208 | 3.312 | 3.459 | 0.003 | 0.003 | 0.333 | 3.315 | -54.90 / 66.48 | no |
| DN | 208 | 3.460 | 3.858 | 0.005 | 0.005 | 0.371 | 3.465 | -18.84 / 8.60 | no |
| BOTH | 208 | -0.156 | — | -0.002 | 0.002 | 0.333 | -0.158 | -67.34 / 63.64 | no |
| UP | 300 | 4.926 | 4.989 | 0.006 | 0.006 | 0.333 | 4.932 | -54.79 / 72.97 | no |
| DN | 300 | 5.168 | 5.565 | 0.008 | 0.008 | 0.371 | 5.176 | -25.30 / 9.09 | no |
| UP | 500 | 8.318 | 8.314 | 0.015 | 0.015 | 0.333 | 8.333 | -54.86 / 89.03 | no |
| DN | 500 | 8.877 | 9.274 | 0.017 | 0.017 | 0.371 | 8.893 | -42.24 / 10.13 | no |

| K7 leg | window end (ns) | G (µA) | extrapolated B (fC) | gain error over span (fC) | max residual (fC) | allowance (fC) | grade |
|---|---:|---:|---:|---:|---:|---:|---|
| UP | +4 | 17.935 | -0.650 | 0.538 | 0.231 | 0.333 | FAIL |
| DN | +4 | 18.848 | -0.547 | 0.123 | 0.089 | 0.371 | PASS |
| UP | +17 | 17.974 | -0.654 | 0.554 | 0.230 | 0.333 | FAIL |
| DN | +17 | 18.885 | -0.549 | 0.138 | 0.089 | 0.371 | PASS |

K8 signed charge ranges over cycles 32 and 61–64, in fC. Offsets give UP width minus DN width.
The equal-width allowance is 0.3587 fC. The settling limit at each offset is 0.003587 fC.

| overlap (ps) | −20 ps (min … max) | 0 ps (min … max) | +20 ps (min … max) | grade |
|---:|---:|---:|---:|---|
| 88 | -0.5913 … -0.5913 | -0.1561 … -0.1561 | 0.2731 … 0.2782 | FAIL |
| 131 | -0.5075 … -0.5075 | -0.135 … -0.135 | 0.2457 … 0.2457 | PASS |
| 200 | -0.4801 … -0.4801 | -0.1185 … -0.1185 | 0.2229 … 0.2229 | PASS |
| 208 | -0.4839 … -0.4839 | -0.1227 … -0.1227 | 0.2175 … 0.2175 | PASS |


K_dl is a secant between the two 1 GHz Vc points of the delay-sanity envelopes whose mid delay is nearest T; the ss line does not reach T at 1 GHz (decision 0010), so its K_dl is at the fastest-reachable end.

- ngspice (as run): ngspice 47; engine host: worker
- backend: batch
- batch jobs: {"cp": {"job_id": "klt-sim-e2899dcf51ce", "instance_type": "c7i.4xlarge", "ami_id": null, "lifecycle": "spot"}}

## Simulator notices

- cp mos_tt/1.200V/27C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)
- cp mos_ff/1.320V/-40C: [dc_homotopy_recovery] DC operating point recovered via dynamic gmin stepping (recovered via dynamic_gmin_stepping)

RESULT: FAIL
- mos_tt/1.2V/27C: K7 UP failed through +4 ns (G=9.850 µA, gain error=0.295 fC, residual=0.102 fC, allowance=0.183 fC, increasing=True)
- mos_tt/1.2V/27C: K7 UP failed through +17 ns (G=9.999 µA, gain error=0.356 fC, residual=0.102 fC, allowance=0.183 fC, increasing=True)
- mos_tt/1.2V/27C: K7 DN failed through +17 ns (G=11.616 µA, gain error=0.224 fC, residual=0.145 fC, allowance=0.221 fC, increasing=True)
- mos_tt/1.2V/27C: K8 88 ps: equal-width charge exceeds the allowance
- mos_tt/1.2V/27C: K8 88 ps: endpoints do not bracket zero in the correcting direction
- mos_tt/1.2V/27C: K8 131 ps: equal-width charge exceeds the allowance
- mos_tt/1.2V/27C: K8 131 ps: endpoints do not bracket zero in the correcting direction
- mos_tt/1.2V/27C: K8 200 ps: equal-width charge exceeds the allowance
- mos_tt/1.2V/27C: K8 200 ps: endpoints do not bracket zero in the correcting direction
- mos_tt/1.2V/27C: K8 208 ps: equal-width charge exceeds the allowance
- mos_tt/1.2V/27C: K8 208 ps: endpoints do not bracket zero in the correcting direction
- mos_ss/1.08V/125C: K7 UP failed through +4 ns (G=4.746 µA, gain error=0.163 fC, residual=0.205 fC, allowance=0.103 fC, increasing=False)
- mos_ss/1.08V/125C: K7 DN failed through +4 ns (G=6.773 µA, gain error=0.137 fC, residual=0.122 fC, allowance=0.129 fC, increasing=True)
- mos_ss/1.08V/125C: K7 UP failed through +17 ns (G=4.872 µA, gain error=0.111 fC, residual=0.211 fC, allowance=0.103 fC, increasing=False)
- mos_ss/1.08V/125C: K7 DN failed through +17 ns (G=6.951 µA, gain error=0.210 fC, residual=0.125 fC, allowance=0.129 fC, increasing=True)
- mos_ss/1.08V/125C: K8 88 ps: equal-width charge exceeds the allowance
- mos_ss/1.08V/125C: K8 88 ps: endpoints do not bracket zero in the correcting direction
- mos_ss/1.08V/125C: K8 131 ps: equal-width charge exceeds the allowance
- mos_ss/1.08V/125C: K8 131 ps: endpoints do not bracket zero in the correcting direction
- mos_ss/1.08V/125C: K8 200 ps: equal-width charge exceeds the allowance
- mos_ss/1.08V/125C: K8 200 ps: endpoints do not bracket zero in the correcting direction
- mos_ss/1.08V/125C: K8 208 ps: equal-width charge exceeds the allowance
- mos_ss/1.08V/125C: K8 208 ps: endpoints do not bracket zero in the correcting direction
- mos_ff/1.32V/-40C: K7 UP failed through +4 ns (G=17.935 µA, gain error=0.538 fC, residual=0.231 fC, allowance=0.333 fC, increasing=True)
- mos_ff/1.32V/-40C: K7 UP failed through +17 ns (G=17.974 µA, gain error=0.554 fC, residual=0.230 fC, allowance=0.333 fC, increasing=True)
- mos_ff/1.32V/-40C: K8 88 ps: unsettled cycle charge (spread 0.005147 fC)
