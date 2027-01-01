# lock-detector-smoke record (slow-ramp repair, issue #539)

**PROBE, not a graded spec result.** Reduced corner set (`sim/corners.json`): tt / 1.20 V / 27 °C,
ss / 1.08 V / 125 °C, ff / 1.32 V / −40 °C, typical devices and passives, no mismatch. #323 owns PVT and
mismatch; the formal row 12 grade is part of the full row 8 runs. Simulated, never measured.

## DUT and method

- DUT: `design/netlist/lock_detector.spice`, sha256 `ee52940f94e8feb354e7eea1c3a0ed71774072d9d9c6d7b6c736e0016b792540`
  (decision [0031](../../../../spec/decisions/0031-lock-detector-slow-ramp-release.md));
  `design/netlist.sh --check` clean.
- 1 GHz REF, rail-level clocks, TAPN = REF delayed by one period, `LOCK` into 20 fF.
- Ramp cases: `ramp_probe.py make|evaluate` (the five #320 stimuli; `timings.json`).
- Step cases: `hold_probe.py make|evaluate` (`hold-timings.json`). +-3 mV at 30 ns (during
  qualification) and back at 250 ns (after acquisition).
- Predicate at measured REF rising edges over 64 complete cycles; crossings at half the corner supply.
- `klt sim --batch-set`, `--backend batch`, client klt 0.10.18.dev, runner 0.10.9, ngspice 47.
- The first set lost `up4`, `up6`, `up_1000` and `dn_0850` to `batch_no_capacity`
  (`set-first.stderr`). Those four pending jobs were cancelled and resubmitted unchanged
  (`set-retry.stderr`, `artifacts-retry/`). Jobs of record: `dn4` `klt-sim-5640bbecedb64a66e0d92feb5c42`, `dn6` `klt-sim-e7773370b369977bb5761c524ac8`, `dn_0850` `klt-sim-98ec9b1c955699c5f4e8b9ba07ae`, `dn_0895` `klt-sim-beac9098e263325ca8059d17edaa`, `dn_1000` `klt-sim-1d299dccf85872bbb8e40b5a3322`, `flat` `klt-sim-ce87e965e1331ec5e0a89d71ceeb`, `up4` `klt-sim-dffb397132ae9794cf87e6b29b6d`, `up6` `klt-sim-88203f9a189795ac696e959206f7`, `up_0850` `klt-sim-b89ec57772d0892d7bd752cfd31f`, `up_0895` `klt-sim-7387b9d9487c68d8ab3fc6dd27dd`, `up_1000` `klt-sim-050d524634c0037db9a245260aa1`.

## Ramp cases (times in ns)

All 15 units pass. Release is the first `LOCK` fall after the first false window; recovery is the first
rise after the last false window. No unit reasserts during the violation or breaks the lookback clause.
The predicate is true again from edge 611 (611.515 ns) on the ±6 mV runs.

| case | corner | baseline rise / deadline | first false | release | release deadline | first true after | recovery | recovery deadline | verdict |
|---|---|---|---|---|---|---|---|---|---|
| `flat` | mos_tt/1.200V/27C | 66.906 / 192.515 | none | none | none | n/a | none | none | pass |
| `flat` | mos_ss/1.080V/125C | 68.689 / 192.515 | none | none | none | n/a | none | none | pass |
| `flat` | mos_ff/1.320V/-40C | 66.440 / 192.515 | none | none | none | n/a | none | none | pass |
| `up4` | mos_tt/1.200V/27C | 66.906 / 192.515 | none | none | none | n/a | none | none | pass |
| `up4` | mos_ss/1.080V/125C | 68.689 / 192.515 | none | none | none | n/a | none | none | pass |
| `up4` | mos_ff/1.320V/-40C | 66.440 / 192.515 | none | none | none | n/a | none | none | pass |
| `dn4` | mos_tt/1.200V/27C | 66.906 / 192.515 | none | none | none | n/a | none | none | pass |
| `dn4` | mos_ss/1.080V/125C | 68.689 / 192.515 | none | none | none | n/a | none | none | pass |
| `dn4` | mos_ff/1.320V/-40C | 66.440 / 192.515 | none | none | none | n/a | none | none | pass |
| `up6` | mos_tt/1.200V/27C | 66.906 / 192.515 | 353.515 | 401.644 | 481.515 | 611.515 | 680.907 | 739.515 | pass |
| `up6` | mos_ss/1.080V/125C | 68.689 / 192.515 | 353.515 | 378.848 | 481.515 | 611.515 | 697.691 | 739.515 | pass |
| `up6` | mos_ff/1.320V/-40C | 66.440 / 192.515 | 353.515 | 432.843 | 481.515 | 611.515 | 672.441 | 739.515 | pass |
| `dn6` | mos_tt/1.200V/27C | 66.906 / 192.515 | 353.515 | 397.485 | 481.515 | 611.515 | 683.907 | 739.515 | pass |
| `dn6` | mos_ss/1.080V/125C | 68.689 / 192.515 | 353.515 | 377.247 | 481.515 | 611.515 | 700.691 | 739.515 | pass |
| `dn6` | mos_ff/1.320V/-40C | 66.440 / 192.515 | 353.515 | 420.840 | 481.515 | 611.515 | 675.441 | 739.515 | pass |

## In-span step cases (times in ns)

Post-acquisition hold: 18 of 18 units pass. Acquisition (first rise between edge 64 at 64.515 ns and the
deadline): 18 of 18. Start-up: **16 of 18**. `up_0895` and `dn_0895` at ff start with `LOCK` high, which
no qualifying window supports, so both units **fail** overall.

| case | corner | largest span (mV) | `LOCK` rise | deadline | falls after rise | falls before rise | start-up | acquisition | hold | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| `up_0850` | mos_tt/1.200V/27C | 3.000 | 66.906 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_0850` | mos_ss/1.080V/125C | 3.000 | 68.689 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_0850` | mos_ff/1.320V/-40C | 3.000 | 66.440 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_0850` | mos_tt/1.200V/27C | 3.000 | 66.906 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_0850` | mos_ss/1.080V/125C | 3.000 | 68.689 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_0850` | mos_ff/1.320V/-40C | 3.000 | 66.440 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_0895` | mos_tt/1.200V/27C | 3.000 | 66.906 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_0895` | mos_ss/1.080V/125C | 3.000 | 68.689 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_0895` | mos_ff/1.320V/-40C | 3.000 | 66.440 | 192.515 | 0 | 0.915 | **FAIL** | pass | pass | **FAIL** |
| `dn_0895` | mos_tt/1.200V/27C | 3.000 | 66.906 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_0895` | mos_ss/1.080V/125C | 3.000 | 68.689 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_0895` | mos_ff/1.320V/-40C | 3.000 | 66.440 | 192.515 | 0 | 0.915 | **FAIL** | pass | pass | **FAIL** |
| `up_1000` | mos_tt/1.200V/27C | 3.000 | 66.906 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_1000` | mos_ss/1.080V/125C | 3.000 | 68.689 | 192.515 | 0 | none | pass | pass | pass | pass |
| `up_1000` | mos_ff/1.320V/-40C | 3.000 | 66.440 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_1000` | mos_tt/1.200V/27C | 3.000 | 66.906 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_1000` | mos_ss/1.080V/125C | 3.000 | 68.689 | 192.515 | 0 | none | pass | pass | pass | pass |
| `dn_1000` | mos_ff/1.320V/-40C | 3.000 | 66.440 | 192.515 | 0 | none | pass | pass | pass | pass |

In the two failing traces `LOCK` is above half-supply at the first measured REF edge and falls at
0.915 ns; the request gate `t_lock_fall_any` also reports their envelopes as `fail`. This record does not
establish why the latch starts high. Start-state behaviour belongs to row 12's grading in the row 8 runs.

`hold-timings-regrade.json` (`hold_probe.py evaluate <dir> --output hold-timings-regrade.json`) is the
grading of record. It regrades the same envelopes and supersedes `hold-timings.json`, kept as written,
whose grader ignored an early-high `LOCK` and did not check evidence identity or completeness.

## What this does not show

- Ramps at a higher VCTRL: see the `-ramp0895` record, where four of six units still miss.
- Mismatch, passive corners, other frequencies, extraction.
