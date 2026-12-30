# cp-currents record

Charge pump (`design/cp.sch`) with `cp_bias`, VOUT held by an ideal source at 0.6 V, mos_tt/1.2 V/27 C, mos_ss/1.08 V/125 C, mos_ff/1.32 V/-40 C, one `klt sim` request.
Simulated, never measured. Criteria K1-K6 are in `sim/cp-currents/summarize.py`.

Delay-sanity run for K_dl: `sim/delay-sanity/results/20261105T080322Z` (1GHz_{ss,tt,ff}.envelope.json; copies in `delay-sanity/`).

| corner | I_up uA | I_dn uA | mismatch | leak nA | I(Vdd) idle uA | both-on net uA | VDUMP-VOUT mV (0.3/0.6/0.9 V) | dump slope | K_dl ns/V | K_dl*I/C |
|---|---|---|---|---|---|---|---|---|---|---|
| mos_tt/1.2V/27C | 0.00 | 11.07 | 2.00 | -11.90 | 46.1 | -11.07 | -57/-55/-98 | 0.93 | 1.18 | 0.013 |
| mos_ss/1.08V/125C | -0.00 | 6.45 | 2.00 | -41.71 | 26.8 | -6.45 | -57/-66/-219 | 0.73 | 0.83 | 0.005 |
| mos_ff/1.32V/-40C | 0.00 | 18.55 | 2.00 | 0.98 | 80.0 | -18.55 | -56/-48/-62 | 0.99 | 4.91 | 0.091 |

K1–K6: FAIL (pinned delay line).

## Pulse charge (decision 0025)

Negative control (UP leg disconnected).
Widths are at half supply. Q through +4 ns and Q_tail subtract 5 ns and 13 ns, respectively, of the midpoint idle current from 25–35 ns with both pins low. Tail charge and late current must meet their limits across the full idle range. Single-leg charges are positive in the intended direction. BOTH and the late extrema are signed into VOUT. K7 grades both window ends. K8 integrates complete 1 GHz periods.

### mos_tt/1.2V/27C

Before drive, idle current spans 0.001867 to 0.001872 nA. The reference is 0.001869 nA with ±2.705e-06 nA observed variation, equivalent to ±3.517e-08 fC over 13 ns.

| pins | width at VDD/2 (ps) | Q to +4 ns (fC) | I × width (fC) | Q_tail (fC) | worst-case tail magnitude (fC) | tail allowance (fC) | Q to +17 ns (fC) | late min / max (nA) | late current excursion |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| UP | 88 | -0.005 | 0.000 | 0.000 | 0.000 | 0.000 | -0.005 | 0.00 / 0.00 | yes |
| DN | 88 | 0.583 | 0.974 | 0.011 | 0.011 | 0.221 | 0.595 | -12.02 / 7.24 | yes |
| BOTH | 88 | -0.582 | — | -0.011 | 0.011 | 0.000 | -0.594 | -12.02 / 7.24 | yes |
| UP | 131 | -0.000 | 0.000 | 0.000 | 0.000 | 0.000 | -0.000 | 0.00 / 0.00 | yes |
| DN | 131 | 1.257 | 1.450 | 0.025 | 0.025 | 0.221 | 1.282 | -16.86 / 6.18 | yes |
| BOTH | 131 | -1.257 | — | -0.025 | 0.025 | 0.000 | -1.282 | -16.86 / 6.18 | yes |
| UP | 200 | -0.000 | 0.000 | 0.000 | 0.000 | 0.000 | -0.000 | 0.00 / 0.00 | yes |
| DN | 200 | 2.083 | 2.214 | 0.042 | 0.042 | 0.221 | 2.124 | -23.89 / 5.85 | yes |
| BOTH | 200 | -2.083 | — | -0.042 | 0.042 | 0.000 | -2.124 | -23.89 / 5.85 | yes |
| UP | 208 | -0.000 | 0.000 | 0.000 | 0.000 | 0.000 | -0.000 | 0.00 / 0.00 | yes |
| DN | 208 | 2.174 | 2.303 | 0.043 | 0.043 | 0.221 | 2.217 | -24.71 / 5.84 | yes |
| BOTH | 208 | -2.174 | — | -0.043 | 0.043 | 0.000 | -2.217 | -24.71 / 5.84 | yes |
| UP | 300 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.00 / 0.00 | yes |
| DN | 300 | 3.197 | 3.322 | 0.065 | 0.065 | 0.221 | 3.262 | -34.09 / 5.87 | yes |
| UP | 500 | -0.000 | 0.000 | 0.000 | 0.000 | 0.000 | -0.000 | 0.00 / 0.00 | yes |
| DN | 500 | 5.388 | 5.536 | 0.111 | 0.111 | 0.221 | 5.499 | -55.22 / 6.11 | yes |

| K7 leg | window end (ns) | G (µA) | extrapolated B (fC) | gain error over span (fC) | max residual (fC) | allowance (fC) | grade |
|---|---:|---:|---:|---:|---:|---:|---|
| UP | +4 | 0.013 | -0.007 | 0.005 | 0.005 | 0.000 | FAIL |
| DN | +4 | 11.663 | -0.443 | 0.243 | 0.193 | 0.221 | FAIL |
| UP | +17 | 0.013 | -0.007 | 0.005 | 0.005 | 0.000 | FAIL |
| DN | +17 | 11.905 | -0.453 | 0.343 | 0.196 | 0.221 | FAIL |

K8 signed charge ranges over cycles 32 and 61–64, in fC. Offsets give UP width minus DN width.
The equal-width allowance is 0.0002599 fC. The settling limit at each offset is 2.599e-06 fC.

| overlap (ps) | −20 ps (min … max) | 0 ps (min … max) | +20 ps (min … max) | grade |
|---:|---:|---:|---:|---|
| 88 | -0.9385 … -0.9385 | -0.5868 … -0.5868 | -0.5865 … -0.5858 | FAIL |
| 131 | -1.508 … -1.508 | -1.26 … -1.26 | -1.26 … -1.26 | FAIL |
| 200 | -2.306 … -2.306 | -2.082 … -2.082 | -2.082 … -2.082 | FAIL |
| 208 | -2.395 … -2.395 | -2.173 … -2.173 | -2.173 … -2.173 | FAIL |

### mos_ss/1.08V/125C

Before drive, idle current spans -0.0002275 to -0.000223 nA. The reference is -0.0002253 nA with ±2.262e-06 nA observed variation, equivalent to ±2.941e-08 fC over 13 ns.

| pins | width at VDD/2 (ps) | Q to +4 ns (fC) | I × width (fC) | Q_tail (fC) | worst-case tail magnitude (fC) | tail allowance (fC) | Q to +17 ns (fC) | late min / max (nA) | late current excursion |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| UP | 88 | -0.007 | -0.000 | -0.001 | 0.001 | 0.000 | -0.008 | -0.24 / -0.00 | yes |
| DN | 88 | 0.167 | 0.567 | 0.005 | 0.005 | 0.129 | 0.173 | -11.56 / 10.98 | yes |
| BOTH | 88 | -0.167 | — | -0.005 | 0.005 | 0.000 | -0.172 | -11.56 / 10.98 | yes |
| UP | 131 | -0.000 | -0.000 | -0.000 | 0.000 | 0.000 | -0.000 | -0.01 / -0.00 | yes |
| DN | 131 | 0.606 | 0.844 | 0.019 | 0.019 | 0.129 | 0.625 | -9.31 / 6.25 | yes |
| BOTH | 131 | -0.606 | — | -0.019 | 0.019 | 0.000 | -0.625 | -9.33 / 6.25 | yes |
| UP | 200 | -0.000 | -0.000 | -0.000 | 0.000 | 0.000 | -0.000 | -0.02 / -0.00 | yes |
| DN | 200 | 1.114 | 1.289 | 0.034 | 0.034 | 0.129 | 1.148 | -10.52 / 4.66 | yes |
| BOTH | 200 | -1.115 | — | -0.034 | 0.034 | 0.000 | -1.149 | -10.56 / 4.66 | yes |
| UP | 208 | -0.001 | -0.000 | -0.000 | 0.000 | 0.000 | -0.001 | -0.04 / -0.00 | yes |
| DN | 208 | 1.169 | 1.341 | 0.036 | 0.036 | 0.129 | 1.205 | -10.73 / 4.57 | yes |
| BOTH | 208 | -1.169 | — | -0.036 | 0.036 | 0.000 | -1.205 | -10.77 / 4.57 | yes |
| UP | 300 | -0.001 | -0.000 | -0.000 | 0.000 | 0.000 | -0.001 | -0.05 / -0.00 | yes |
| DN | 300 | 1.773 | 1.934 | 0.055 | 0.055 | 0.129 | 1.827 | -13.41 / 3.94 | yes |
| UP | 500 | -0.001 | -0.000 | -0.000 | 0.000 | 0.000 | -0.001 | -0.07 / -0.00 | yes |
| DN | 500 | 3.042 | 3.223 | 0.095 | 0.095 | 0.129 | 3.136 | -19.85 / 3.35 | yes |

| K7 leg | window end (ns) | G (µA) | extrapolated B (fC) | gain error over span (fC) | max residual (fC) | allowance (fC) | grade |
|---|---:|---:|---:|---:|---:|---:|---|
| UP | +4 | 0.015 | -0.008 | 0.006 | 0.006 | -0.000 | FAIL |
| DN | +4 | 6.977 | -0.447 | 0.219 | 0.166 | 0.129 | FAIL |
| UP | +17 | 0.016 | -0.009 | 0.007 | 0.007 | -0.000 | FAIL |
| DN | +17 | 7.194 | -0.460 | 0.308 | 0.170 | 0.129 | FAIL |

K8 signed charge ranges over cycles 32 and 61–64, in fC. Offsets give UP width minus DN width.
The equal-width allowance is 0.000299 fC. The settling limit at each offset is 2.99e-06 fC.

| overlap (ps) | −20 ps (min … max) | 0 ps (min … max) | +20 ps (min … max) | grade |
|---:|---:|---:|---:|---|
| 88 | -0.3969 … -0.3969 | -0.1702 … -0.1702 | -0.1699 … -0.1693 | FAIL |
| 131 | -0.7706 … -0.7706 | -0.6125 … -0.6125 | -0.6126 … -0.6126 | FAIL |
| 200 | -1.254 … -1.254 | -1.12 … -1.12 | -1.12 … -1.12 | FAIL |
| 208 | -1.307 … -1.307 | -1.175 … -1.175 | -1.175 … -1.175 | FAIL |

### mos_ff/1.32V/-40C

Before drive, idle current spans 0.006213 to 0.006217 nA. The reference is 0.006215 nA with ±1.89e-06 nA observed variation, equivalent to ±2.457e-08 fC over 13 ns.

| pins | width at VDD/2 (ps) | Q to +4 ns (fC) | I × width (fC) | Q_tail (fC) | worst-case tail magnitude (fC) | tail allowance (fC) | Q to +17 ns (fC) | late min / max (nA) | late current excursion |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| UP | 88 | -0.010 | 0.000 | -0.000 | 0.000 | 0.000 | -0.010 | 0.01 / 0.01 | no |
| DN | 88 | 1.256 | 1.632 | 0.005 | 0.005 | 0.371 | 1.262 | -11.49 / 5.31 | yes |
| BOTH | 88 | -1.255 | — | -0.005 | 0.005 | 0.000 | -1.260 | -11.50 / 5.31 | yes |
| UP | 131 | -0.000 | 0.000 | -0.000 | 0.000 | 0.000 | -0.000 | 0.01 / 0.01 | no |
| DN | 131 | 2.204 | 2.430 | 0.010 | 0.010 | 0.371 | 2.214 | -16.30 / 5.25 | yes |
| BOTH | 131 | -2.204 | — | -0.010 | 0.010 | 0.000 | -2.214 | -16.30 / 5.25 | yes |
| UP | 200 | -0.000 | 0.000 | -0.000 | 0.000 | 0.000 | -0.000 | 0.01 / 0.01 | no |
| DN | 200 | 3.527 | 3.710 | 0.016 | 0.016 | 0.371 | 3.543 | -23.32 / 5.36 | yes |
| BOTH | 200 | -3.527 | — | -0.016 | 0.016 | 0.000 | -3.543 | -23.32 / 5.36 | yes |
| UP | 208 | -0.000 | 0.000 | -0.000 | 0.000 | 0.000 | -0.000 | 0.01 / 0.01 | no |
| DN | 208 | 3.677 | 3.858 | 0.017 | 0.017 | 0.371 | 3.694 | -24.18 / 5.38 | yes |
| BOTH | 208 | -3.677 | — | -0.017 | 0.017 | 0.000 | -3.694 | -24.18 / 5.38 | yes |
| UP | 300 | -0.000 | 0.000 | -0.000 | 0.000 | 0.000 | -0.000 | 0.01 / 0.01 | no |
| DN | 300 | 5.399 | 5.565 | 0.025 | 0.025 | 0.371 | 5.424 | -33.84 / 5.67 | yes |
| UP | 500 | -0.000 | 0.000 | 0.000 | 0.000 | 0.000 | -0.000 | 0.01 / 0.01 | no |
| DN | 500 | 9.127 | 9.274 | 0.044 | 0.044 | 0.371 | 9.171 | -56.62 / 6.26 | yes |

| K7 leg | window end (ns) | G (µA) | extrapolated B (fC) | gain error over span (fC) | max residual (fC) | allowance (fC) | grade |
|---|---:|---:|---:|---:|---:|---:|---|
| UP | +4 | 0.025 | -0.012 | 0.010 | 0.009 | 0.000 | FAIL |
| DN | +4 | 19.103 | -0.425 | 0.228 | 0.131 | 0.371 | PASS |
| UP | +17 | 0.025 | -0.012 | 0.010 | 0.009 | 0.000 | FAIL |
| DN | +17 | 19.197 | -0.428 | 0.267 | 0.131 | 0.371 | PASS |

K8 signed charge ranges over cycles 32 and 61–64, in fC. Offsets give UP width minus DN width.
The equal-width allowance is 0.0004932 fC. The settling limit at each offset is 4.932e-06 fC.

| overlap (ps) | −20 ps (min … max) | 0 ps (min … max) | +20 ps (min … max) | grade |
|---:|---:|---:|---:|---|
| 88 | -1.726 … -1.726 | -1.257 … -1.257 | -1.265 … -1.263 | FAIL |
| 131 | -2.585 … -2.585 | -2.197 … -2.197 | -2.2 … -2.2 | FAIL |
| 200 | -3.871 … -3.871 | -3.5 … -3.5 | -3.509 … -3.509 | FAIL |
| 208 | -4.019 … -4.019 | -3.649 … -3.649 | -3.658 … -3.658 | FAIL |


K_dl is a secant between the two 1 GHz Vc points of the delay-sanity envelopes whose mid delay is nearest T; the ss line does not reach T at 1 GHz (decision 0010), so its K_dl is at the fastest-reachable end.

- ngspice (as run): ngspice 47; engine host: worker
- backend: batch
- batch jobs: {"cp": {"job_id": "klt-sim-d0b199d888dc", "instance_type": "c7i.4xlarge", "ami_id": null, "lifecycle": "spot"}}

RESULT: FAIL
- mos_tt/1.2V/27C: K1 current 0.0/11.1 uA outside 5..40 uA
- mos_tt/1.2V/27C: K2 mismatch 2.00 > 0.25
- mos_tt/1.2V/27C: K3 leakage -11.9 nA
- mos_ss/1.08V/125C: K1 current -0.0/6.4 uA outside 5..40 uA
- mos_ss/1.08V/125C: K2 mismatch 2.00 > 0.25
- mos_ss/1.08V/125C: K3 leakage -41.7 nA
- mos_ss/1.08V/125C: K5 dump slope 0.73
- mos_ff/1.32V/-40C: K1 current 0.0/18.5 uA outside 5..40 uA
- mos_ff/1.32V/-40C: K2 mismatch 2.00 > 0.25
- mos_ff/1.32V/-40C: K3 leakage 1.0 nA
- mos_tt/1.2V/27C: up_88 tail charge 1.444e-06 fC with ±3.517e-08 fC idle uncertainty exceeds ±3.736e-08 fC
- mos_tt/1.2V/27C: up_88 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: dn_88 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: both_88 tail charge -0.01144 fC with ±3.517e-08 fC idle uncertainty exceeds ±3.736e-08 fC
- mos_tt/1.2V/27C: both_88 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: up_131 tail charge 1.343e-07 fC with ±3.517e-08 fC idle uncertainty exceeds ±3.736e-08 fC
- mos_tt/1.2V/27C: up_131 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: dn_131 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: both_131 tail charge -0.02494 fC with ±3.517e-08 fC idle uncertainty exceeds ±3.736e-08 fC
- mos_tt/1.2V/27C: both_131 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: up_200 tail charge 3.054e-07 fC with ±3.517e-08 fC idle uncertainty exceeds ±3.736e-08 fC
- mos_tt/1.2V/27C: up_200 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: dn_200 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: both_200 tail charge -0.04159 fC with ±3.517e-08 fC idle uncertainty exceeds ±3.736e-08 fC
- mos_tt/1.2V/27C: both_200 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: up_208 tail charge 5.156e-07 fC with ±3.517e-08 fC idle uncertainty exceeds ±3.736e-08 fC
- mos_tt/1.2V/27C: up_208 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: dn_208 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: both_208 tail charge -0.04342 fC with ±3.517e-08 fC idle uncertainty exceeds ±3.736e-08 fC
- mos_tt/1.2V/27C: both_208 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: up_300 tail charge 5.407e-07 fC with ±3.517e-08 fC idle uncertainty exceeds ±3.736e-08 fC
- mos_tt/1.2V/27C: up_300 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: dn_300 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: up_500 tail charge 8.038e-07 fC with ±3.517e-08 fC idle uncertainty exceeds ±3.736e-08 fC
- mos_tt/1.2V/27C: up_500 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: dn_500 late excursion beyond idle ± 0.00 nA
- mos_tt/1.2V/27C: K7 UP failed through +4 ns (G=0.013 µA, gain error=0.005 fC, residual=0.005 fC, allowance=0.000 fC, increasing=False)
- mos_tt/1.2V/27C: K7 DN failed through +4 ns (G=11.663 µA, gain error=0.243 fC, residual=0.193 fC, allowance=0.221 fC, increasing=True)
- mos_tt/1.2V/27C: K7 UP failed through +17 ns (G=0.013 µA, gain error=0.005 fC, residual=0.005 fC, allowance=0.000 fC, increasing=False)
- mos_tt/1.2V/27C: K7 DN failed through +17 ns (G=11.905 µA, gain error=0.343 fC, residual=0.196 fC, allowance=0.221 fC, increasing=True)
- mos_tt/1.2V/27C: K8 88 ps: unsettled cycle charge (spread 0.000613 fC)
- mos_tt/1.2V/27C: K8 88 ps: equal-width charge exceeds the allowance
- mos_tt/1.2V/27C: K8 88 ps: endpoints do not bracket zero in the correcting direction
- mos_tt/1.2V/27C: K8 131 ps: equal-width charge exceeds the allowance
- mos_tt/1.2V/27C: K8 131 ps: endpoints do not bracket zero in the correcting direction
- mos_tt/1.2V/27C: K8 200 ps: equal-width charge exceeds the allowance
- mos_tt/1.2V/27C: K8 200 ps: endpoints do not bracket zero in the correcting direction
- mos_tt/1.2V/27C: K8 208 ps: equal-width charge exceeds the allowance
- mos_tt/1.2V/27C: K8 208 ps: endpoints do not bracket zero in the correcting direction
- mos_ss/1.08V/125C: up_88 tail charge -0.0006377 fC with ±2.941e-08 fC idle uncertainty exceeds ±4.511e-09 fC
- mos_ss/1.08V/125C: up_88 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: dn_88 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: both_88 tail charge -0.005236 fC with ±2.941e-08 fC idle uncertainty exceeds ±4.511e-09 fC
- mos_ss/1.08V/125C: both_88 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: up_131 tail charge -1.991e-05 fC with ±2.941e-08 fC idle uncertainty exceeds ±4.511e-09 fC
- mos_ss/1.08V/125C: up_131 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: dn_131 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: both_131 tail charge -0.0186 fC with ±2.941e-08 fC idle uncertainty exceeds ±4.511e-09 fC
- mos_ss/1.08V/125C: both_131 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: up_200 tail charge -7.024e-05 fC with ±2.941e-08 fC idle uncertainty exceeds ±4.511e-09 fC
- mos_ss/1.08V/125C: up_200 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: dn_200 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: both_200 tail charge -0.03422 fC with ±2.941e-08 fC idle uncertainty exceeds ±4.511e-09 fC
- mos_ss/1.08V/125C: both_200 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: up_208 tail charge -0.0001285 fC with ±2.941e-08 fC idle uncertainty exceeds ±4.511e-09 fC
- mos_ss/1.08V/125C: up_208 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: dn_208 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: both_208 tail charge -0.03588 fC with ±2.941e-08 fC idle uncertainty exceeds ±4.511e-09 fC
- mos_ss/1.08V/125C: both_208 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: up_300 tail charge -0.0001347 fC with ±2.941e-08 fC idle uncertainty exceeds ±4.511e-09 fC
- mos_ss/1.08V/125C: up_300 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: dn_300 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: up_500 tail charge -0.0002036 fC with ±2.941e-08 fC idle uncertainty exceeds ±4.511e-09 fC
- mos_ss/1.08V/125C: up_500 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: dn_500 late excursion beyond idle ± 0.00 nA
- mos_ss/1.08V/125C: K7 UP failed through +4 ns (G=0.015 µA, gain error=0.006 fC, residual=0.006 fC, allowance=-0.000 fC, increasing=False)
- mos_ss/1.08V/125C: K7 DN failed through +4 ns (G=6.977 µA, gain error=0.219 fC, residual=0.166 fC, allowance=0.129 fC, increasing=True)
- mos_ss/1.08V/125C: K7 UP failed through +17 ns (G=0.016 µA, gain error=0.007 fC, residual=0.007 fC, allowance=-0.000 fC, increasing=False)
- mos_ss/1.08V/125C: K7 DN failed through +17 ns (G=7.194 µA, gain error=0.308 fC, residual=0.170 fC, allowance=0.129 fC, increasing=True)
- mos_ss/1.08V/125C: K8 88 ps: unsettled cycle charge (spread 0.000608 fC)
- mos_ss/1.08V/125C: K8 88 ps: equal-width charge exceeds the allowance
- mos_ss/1.08V/125C: K8 88 ps: endpoints do not bracket zero in the correcting direction
- mos_ss/1.08V/125C: K8 131 ps: equal-width charge exceeds the allowance
- mos_ss/1.08V/125C: K8 131 ps: endpoints do not bracket zero in the correcting direction
- mos_ss/1.08V/125C: K8 200 ps: equal-width charge exceeds the allowance
- mos_ss/1.08V/125C: K8 200 ps: endpoints do not bracket zero in the correcting direction
- mos_ss/1.08V/125C: K8 208 ps: unsettled cycle charge (spread 1e-05 fC)
- mos_ss/1.08V/125C: K8 208 ps: equal-width charge exceeds the allowance
- mos_ss/1.08V/125C: K8 208 ps: endpoints do not bracket zero in the correcting direction
- mos_ff/1.32V/-40C: dn_88 late excursion beyond idle ± 0.00 nA
- mos_ff/1.32V/-40C: both_88 tail charge -0.005492 fC with ±2.457e-08 fC idle uncertainty exceeds ±1.243e-07 fC
- mos_ff/1.32V/-40C: both_88 late excursion beyond idle ± 0.00 nA
- mos_ff/1.32V/-40C: dn_131 late excursion beyond idle ± 0.00 nA
- mos_ff/1.32V/-40C: both_131 tail charge -0.009818 fC with ±2.457e-08 fC idle uncertainty exceeds ±1.243e-07 fC
- mos_ff/1.32V/-40C: both_131 late excursion beyond idle ± 0.00 nA
- mos_ff/1.32V/-40C: dn_200 late excursion beyond idle ± 0.00 nA
- mos_ff/1.32V/-40C: both_200 tail charge -0.0159 fC with ±2.457e-08 fC idle uncertainty exceeds ±1.243e-07 fC
- mos_ff/1.32V/-40C: both_200 late excursion beyond idle ± 0.00 nA
- mos_ff/1.32V/-40C: dn_208 late excursion beyond idle ± 0.00 nA
- mos_ff/1.32V/-40C: both_208 tail charge -0.01659 fC with ±2.457e-08 fC idle uncertainty exceeds ±1.243e-07 fC
- mos_ff/1.32V/-40C: both_208 late excursion beyond idle ± 0.00 nA
- mos_ff/1.32V/-40C: dn_300 late excursion beyond idle ± 0.00 nA
- mos_ff/1.32V/-40C: dn_500 late excursion beyond idle ± 0.00 nA
- mos_ff/1.32V/-40C: K7 UP failed through +4 ns (G=0.025 µA, gain error=0.010 fC, residual=0.009 fC, allowance=0.000 fC, increasing=False)
- mos_ff/1.32V/-40C: K7 UP failed through +17 ns (G=0.025 µA, gain error=0.010 fC, residual=0.009 fC, allowance=0.000 fC, increasing=False)
- mos_ff/1.32V/-40C: K8 88 ps: unsettled cycle charge (spread 0.00166 fC)
- mos_ff/1.32V/-40C: K8 88 ps: equal-width charge exceeds the allowance
- mos_ff/1.32V/-40C: K8 88 ps: endpoints do not bracket zero in the correcting direction
- mos_ff/1.32V/-40C: K8 131 ps: equal-width charge exceeds the allowance
- mos_ff/1.32V/-40C: K8 131 ps: endpoints do not bracket zero in the correcting direction
- mos_ff/1.32V/-40C: K8 200 ps: equal-width charge exceeds the allowance
- mos_ff/1.32V/-40C: K8 200 ps: endpoints do not bracket zero in the correcting direction
- mos_ff/1.32V/-40C: K8 208 ps: equal-width charge exceeds the allowance
- mos_ff/1.32V/-40C: K8 208 ps: endpoints do not bracket zero in the correcting direction

UP-open negative control: DETECTED (requires K7 UP failure at every reduced corner).
