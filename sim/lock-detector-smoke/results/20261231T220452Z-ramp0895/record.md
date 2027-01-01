# lock-detector-smoke record (±6 mV ramps at 0.895 V, issue #539)

**PROBE, not a graded spec result**, and **a measured limitation of the revised detector in
simulation**. Same DUT (sha256 `ee52940f94e8feb354e7eea1c3a0ed71774072d9d9c6d7b6c736e0016b792540`), bench and corners as the `-rampfix` record, with the VCTRL
baseline moved from 0.600 to 0.895 V. Simulated, never measured.

The 64-cycle span exceeds 5 mV from 353.515 to 610.515 ns; release is due by 481.515 ns.

| case | corner | baseline rise (ns) | release (ns) | release | recovery |
|---|---|---|---|---|---|
| `up6` | mos_tt/1.200V/27C | 66.906 | none | absent | not-released |
| `up6` | mos_ss/1.080V/125C | 68.689 | 455.270 | on-time | on-time |
| `up6` | mos_ff/1.320V/-40C | 66.440 | none | absent | not-released |
| `dn6` | mos_tt/1.200V/27C | 66.906 | none | absent | not-released |
| `dn6` | mos_ss/1.080V/125C | 68.689 | 442.785 | on-time | on-time |
| `dn6` | mos_ff/1.320V/-40C | 66.440 | none | absent | not-released |

The sensor releases at ss only. At tt and ff `LOCK` stays high through the violation, so row 12 is
**not met** for these slopes at this bias. The release behaviour depends on bias: at tt, `up6` reaches
3.72 mV of internal lag (`lag_max_ramp`) both here and at 0.600 V (`-rampfix`), and `STILL` falls only at
0.600 V. A threshold that rises with VCTRL is the inferred cause; the probe does not isolate it from OTA
offset or reader trip point.

**Start-up.** In both ff units (`up6` and `dn6`), `LOCK` starts high and falls at 0.915 ns, before the
rise at 66.440 ns and before any qualifying window exists. This is separate from the later release
misses. The ramp grader does not grade start-up; it belongs to row 12's start-state grading in the row 8
runs.

Jobs: `dn6` `klt-sim-489ed9f637a4ab0569fa1fec47f4`, `up6` `klt-sim-ede35c9b2d7723b33913e19382c2`. The decks carry the stimulus (`Vctrl` cards and comments
at 0.895 V). The equivalent commands are
`ramp_probe.py make NEW_DIR --vbase 0.895 --cases up6 dn6` and
`ramp_probe.py evaluate DIR --vbase 0.895 --cases up6 dn6`.
