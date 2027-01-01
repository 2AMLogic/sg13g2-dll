# lock-detector-smoke record (±6 mV ramps at 0.895 V on the merged export, issue #542)

**PROBE, not a graded spec result.** This is the baseline #542 asks for before the circuit is
changed: the ±6 mV per 64-cycle ramps of the `…-ramp0895` record, rerun on the export `main` carried
at `657f9f1` (sha256 `b9f7fd4234f479f854fdd256ba98db6c6d7cdfce45bfb17e7419896e145f0caa`, the #539 sensor
plus the #545 start-up clear). Reduced corner set, typical devices and passives, no mismatch.
Simulated, never measured.

- 1 GHz REF, rail-level clocks, TAPN = REF delayed by one period, `LOCK` into 20 fF.
- VCTRL quiet at 0.895 V for 300 ns, a linear ramp of ±6 mV per 64 cycles to 600 ns, then flat to
  800 ns. The 64-cycle span is at least 5 mV from 353.515 to 610.515 ns; release is due by
  481.515 ns and re-assertion by 739.515 ns.
- `ramp_probe.py make DIR --vbase 0.895 --cases up6 dn6`, one `klt sim --batch-set`
  (`--wait-for-capacity 600`), client klt 0.10.19.dev32, runner 0.10.9, ngspice 47. Jobs: `up6`
  `klt-sim-15fcc4c0b7462a4b9fcd255f936b`, `dn6` `klt-sim-562f02395c1cc57f004c0552d6e3`. The set
  reports `fail` because the request's own release gate fails, which is the finding.
- `timings.json` is `ramp_probe.py evaluate DIR --vbase 0.895 --cases up6 dn6`; `verdicts.json` is
  `ramp_probe.py grade` with the same selection (times in ns below).

| bias (V) | case | corner | first true window | `LOCK` rise | rise deadline | first false window | release | release deadline | first recovered true window | recovery | recovery deadline | lookback gaps | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.895 | `up6` | mos_tt/1.200V/27C | 64.515 | 67.906 | 192.515 | 353.515 | none | 481.515 | 611.515 | none | 739.515 | 1 | **FAIL** (lookback, recovery, release, stays_low) |
| 0.895 | `up6` | mos_ss/1.080V/125C | 64.515 | 69.690 | 192.515 | 353.515 | 455.270 | 481.515 | 611.515 | 685.691 | 739.515 | 0 | pass |
| 0.895 | `up6` | mos_ff/1.320V/-40C | 64.515 | 67.440 | 192.515 | 353.515 | none | 481.515 | 611.515 | none | 739.515 | 1 | **FAIL** (lookback, recovery, release, stays_low) |
| 0.895 | `dn6` | mos_tt/1.200V/27C | 64.515 | 67.906 | 192.515 | 353.515 | none | 481.515 | 611.515 | none | 739.515 | 1 | **FAIL** (lookback, recovery, release, stays_low) |
| 0.895 | `dn6` | mos_ss/1.080V/125C | 64.515 | 69.690 | 192.515 | 353.515 | 442.785 | 481.515 | 611.515 | 688.691 | 739.515 | 0 | pass |
| 0.895 | `dn6` | mos_ff/1.320V/-40C | 64.515 | 67.440 | 192.515 | 353.515 | none | 481.515 | 611.515 | none | 739.515 | 1 | **FAIL** (lookback, recovery, release, stays_low) |

Four of six units miss, the same four as in the `…-ramp0895` record: at tt and ff `LOCK` has no
falling crossing after it rises, in either polarity. The ss release times equal that record's
(455.270 and 442.785 ns). The first rise is 1.0 ns later than there at every corner, and `LOCK` now
starts low at ff, as the #545 start-up record reports for its four ff replays (first rise at
67.440 ns). The filter lag (`lag_max_ramp`,
`lag_min_ramp`) reaches 3.72 mV at tt, 3.94 to 3.96 mV at ss and 3.61 mV at ff.

The changed sensor and its records are in
[`20270101T095717Z-biasflat`](../20270101T095717Z-biasflat/record.md).
