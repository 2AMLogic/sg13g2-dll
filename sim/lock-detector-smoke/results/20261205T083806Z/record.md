# lock-detector-smoke record

Run conditions, as the envelope recorded them: corner tt, Vdd 1.2 V, 27 C; engine ngspice 47; backend local.
Simulated, never measured. Limits are smoke gates, not spec numbers.

| measurement | value | unit | status |
|---|---|---|---|
| lock_max_before_220n | 4.126e-05 | V | pass |
| t_rise1 | 3.511e-07 | s | pass |
| t_fall1 | 5.211e-07 | s | pass |
| t_rise2 | 7.101e-07 | s | pass |
| t_edge_lock | 8.594e-11 | s | pass |

RESULT: PASS

## Provenance (issue #336)

Run against repo commit `9b2a267` (origin/main; branch `feature/issue-336`, on
which the bench body is the only change to a simulation input). This is the
first record on the body with the clocks scaled to the corner supply:
`decks/ld_body.spice` in this directory runs `Vck` / `Vt0` / `Vt1` at unit
amplitude behind `Bref` / `Btapn` (`v(vdd) * ...`), where `../20261115T184954Z/`
has the hard-coded `PULSE(0 1.2 ...)`. At tt that is the same 1.20 V stimulus,
and the five values above equal that record's to every printed digit and to the
envelopes' full precision. The design inputs are that record's: the same
`lock_detector.spice` export (three-stage device-level `edgedet`); deck
`netlist_identity` `sha256:e4e2eed8...`; `design/netlist.sh --check` passed
immediately before the run. Submitted through `klt sim --backend local` (the
single-unit policy in `sim/harness/smoke-run.sh`) with klt 0.9.2 and ngspice 47
(binary sha256 `39ca1adb...`, the fleet runner's build). The corner-scaled
stimulus is evidenced at ss / ff by the probe in
`../20261205T080832Z-probe/`.
