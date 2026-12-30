# Option d, one-stage candidate record

Simulated, never measured. Reduced corner set: ss 1.08 V 125 C, tt 1.20 V 27 C, ff 1.32 V -40 C, so not a graded spec result. Written by `sim/delay-closure/report_one_stage.py`. Decision: `spec/decisions/0028-one-stage-candidate-not-selected.md`.

- sg13g2-dll commit: `76dc6f8f1cd9a52789f9a04143b753ba92fefea6` (working tree dirty under sim/)
- PDK pin: IHP-Open-PDK `v0.3.0` (`sim/pdk.json`)
- OSDI models (sha256 of the binaries the run loaded): `psp103.osdi` 2e4299c4683997e2…; `psp103_nqs.osdi` 839b164483205601…; `r3_cmc.osdi` 4fead17bc2e9cbfe…; `mosvar.osdi` 25e64a374ab523db…
- OSDI build: `sim/harness/common/build-osdi.sh` (OpenVAF-Reloaded v24.0.1mob), see `reuse.lock.json`
- ngspice (as run): ngspice 47; engine host: worker
- backend: batch
- batch jobs: {"dll": {"job_id": "klt-sim-d702553c6f88", "instance_type": "c7i.4xlarge", "ami_id": null, "lifecycle": "spot"}, "fine": {"job_id": "klt-sim-bcc94c3feaba", "instance_type": "c7i.4xlarge", "ami_id": null, "lifecycle": "spot"}, "open": {"job_id": "klt-sim-520f7283813b", "instance_type": "c7i.4xlarge", "ami_id": null, "lifecycle": "spot"}, "verify": {"job_id": "klt-sim-0268dcbb8fc2", "instance_type": "c6i.4xlarge", "ami_id": null, "lifecycle": "spot"}}
- klt: klt 0.10.15.dev961+ged0128f4ade4
- dll.envelope.json: batch job `klt-sim-d702553c6f88`
- fine.envelope.json: batch job `klt-sim-bcc94c3feaba`
- open.envelope.json: batch job `klt-sim-520f7283813b`
- verify.envelope.json: batch job `klt-sim-0268dcbb8fc2`

## Open-loop #357 checks (public T8, REF rise, edge 3)

The 1 ns check requires a simulated sample within 2 % of 1 ns at least 100 mV from each rail, and adjacent sampled biases there with delays on both sides of 1 ns (or a sample exactly at 1 ns).

| corner | shortest (ns) | at VCTRL (V) | < 0.833 ns | 1 ns sample: VCTRL (V), delay (ns) | 1 ns bracket (V) | #357 verdict |
|---|---:|---:|---|---|---|---|
| mos_ss | 0.7346 | 1.080 | yes | 0.602, 0.9980 | 0.600, 0.602 | pass |
| mos_tt | 0.4686 | 1.200 | yes | 0.550, 1.0031 | 0.550, 0.551 | pass |
| mos_ff | 0.3210 | 1.320 | yes | 0.512, 1.0016 | 0.512, 0.513 | pass |

OPEN-LOOP #357 CHECKS: PASS

## Decision 0004 slow endpoint (public T8, REF rise, edge 3)

The slow endpoint requires more than 1.25 ns with VCTRL at least 100 mV from each rail. The bracket lists adjacent sampled biases without and with a third T8 rise, in that order. UNRESOLVED: no sample exceeds 1.25 ns, but the bias window inside that bracket was not sampled, so the endpoint is neither met nor shown to be missed.

| corner | longest in-margin (ns) | at VCTRL (V) | lower VCTRL bracket (V) | > 1.25 ns in margin |
|---|---:|---:|---:|---|
| mos_ss | 1.2443 | 0.550 | 0.500 → 0.550 | UNRESOLVED |
| mos_tt | 1.0031 | 0.550 | 0.500 → 0.550 | UNRESOLVED |
| mos_ff | 1.1240 | 0.500 | 0.450 → 0.500 | UNRESOLVED |

## PFD branch `t8_pfd` timed against input REF

This is not the loop's lock point. The PFD compares `t8_pfd` with `refm` (REF through `refmask`), and no run here records the REF to `refm` delay.

| corner | in-margin VCTRL near 1 ns (V) | REF to `t8_pfd` (ns) | REF to public T8 there (ns) |
|---|---:|---:|---:|
| mos_ss | no in-margin crossing observed (minimum valid sample 1.0444 ns) | - | - |
| mos_tt | 0.585 | 0.9958 | 0.8070 |
| mos_ff | 0.525 | 1.0155 | 0.8902 |

## Open-loop T4 at the minimum delay (VCTRL = VDD)

Lead of the T4 fall over the next REF rise, 500 ps minus the REF-fall to T4-fall delay. Negative means the node is still high at that REF edge in the open-loop deck.

| corner | public T4 lead (ps) | `t4_sup` lead (ps) |
|---|---:|---:|
| mos_ss | 26.3 | -295.2 |
| mos_tt | 190.4 | -42.5 |
| mos_ff | 287.8 | 131.8 |

## Tap steps at the public 1 ns bias (ps)

Odd taps invert, so each step pairs a launch with the opposite edge there.

| corner | REF edge | T0>T1 | T1>T2 | T2>T3 | T3>T4 | T4>T5 | T5>T6 | T6>T7 | T7>T8 | max-min | T8-T0 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| mos_ss | rise | 107.2 | 98.4 | 89.9 | 100.3 | 87.8 | 97.4 | 89.8 | 108.1 | 20.3 | 779.0 |
| mos_ss | fall | 111.9 | 90.7 | 97.3 | 91.7 | 97.0 | 89.6 | 97.3 | 101.9 | 22.2 | 777.5 |
| mos_tt | rise | 150.5 | 79.6 | 124.2 | 83.9 | 122.0 | 78.6 | 124.3 | 97.0 | 71.9 | 860.0 |
| mos_tt | fall | 111.9 | 123.0 | 80.4 | 125.1 | 83.5 | 121.9 | 80.8 | 143.4 | 62.9 | 869.9 |
| mos_ff | rise | 168.3 | 67.8 | 147.8 | 71.1 | 146.9 | 64.7 | 147.9 | 85.1 | 103.6 | 899.6 |
| mos_ff | fall | 105.6 | 143.6 | 69.3 | 145.1 | 70.3 | 143.9 | 68.4 | 173.1 | 104.8 | 919.5 |

- mos_ss: rise minus fall T8-T0 delay 1.5 ps
- mos_tt: rise minus fall T8-T0 delay -9.9 ps
- mos_ff: rise minus fall T8-T0 delay -19.9 ps

## Bounded step K4 at FF (limit 0.1)

| grid | VCTRL pair (V) | K_dl (ns/V) | K_dl x 18.55 uA / 1 pF | verdict |
|---|---|---:|---:|---|
| 50 mV | 0.500-0.550 | 7.938 | 0.1473 | FAIL |
| 5 mV | 0.500-0.505 | 10.580 | 0.1963 | FAIL |

## Closed loop (staged candidate, real `vbp_gen`, 1 GHz, from the minimum-delay start)

- `dll_top.spice`: `sha256:3a440350da18bdf4d1ff7aa32e75a20a17aef4b5ef9442126266ff61d4473424`
- `smoke.spice`: `sha256:44e0c04c770980e42f179e579f1363969075c8e5926956170c7bb18635826df2`
- Gates S1-S9: `sim/dll-top-smoke/summarize.py`. `design/` is not the DUT of this run.
- The run is 300 ns; rows 7 and 8 allow 1 us to lock over a 2 us run. A corner whose VCTRL is still moving with RST low is INCONCLUSIVE.
- A LOCK failure alone does not separate this candidate from `design/`, which also fails its 1 GHz smoke (decisions 0020, 0026).

| corner | verdict | failed gates | `lock_max_all` | REF to T8 at cycle 5 / 297 (ns) | VCTRL, last 64 cycles (V) |
|---|---|---|---:|---|---|
| mos_tt | FAIL | S1, S2, S3, S4, S5, S6, S9 | 0.000 | 0.469 / 0.469 | 1.199-1.199 |
| mos_ss | INCONCLUSIVE | S5, S7, S9 | 0.000 | 0.735 / 0.833 | 0.691-0.728 |
| mos_ff | FAIL | S2, S5, S6, S7, S9 | 0.000 | 0.321 / 0.398 | 0.669-1.282 |

- mos_tt, `supervisor.win_det`: OVER is asserted before EN rises, with the delay line at its minimum delay: the power-up samples are b_up=1, a_up=1, a_dn=0 (1, 0 in fractions of VDD; ? is neither), so OVER = b_up & a_up & ~a_dn holds, `set` is held and RST cannot release. Tap N sits 0.469 ns after REF at cycle 5.
- mos_ss: RST stays low and VCTRL is still moving when the run ends (0.691 to 0.728 V in the last 64 cycles, REF to T8 0.833 ns at cycle 297). This run does not show whether the loop locks.
- mos_ff, `supervisor.win_det`: RST is released between 5 and 6 ns and re-asserted between 60 and 120 ns, with OVER high: the over-delay window detector fired while the loop was still acquiring, and the reset returned the delay line to its minimum delay. Tap N after REF: 0.321 ns at cycle 5, 0.321 ns at cycle 10, 0.323 ns at cycle 20, 0.331 ns at cycle 40, 0.356 ns at cycle 60, 0.493 ns at cycle 80, 0.321 ns at cycle 90, 0.325 ns at cycle 100, 0.425 ns at cycle 150, 0.338 ns at cycle 200, 0.324 ns at cycle 250, 0.398 ns at cycle 297.
