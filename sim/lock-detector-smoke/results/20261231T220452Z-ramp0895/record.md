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

The sensor releases at ss only. At tt and ff `LOCK` stays high through the violation: its threshold rises
with VCTRL (decision 0031, "Costs and limits"). Row 12 is therefore **not met** for these slopes at this
bias.

Jobs: `dn6` `klt-sim-489ed9f637a4ab0569fa1fec47f4`, `up6` `klt-sim-ede35c9b2d7723b33913e19382c2`. Built with `ramp_probe.make` / `evaluate` with `VBASE = 0.895` and only the `up6` and
`dn6` cases; the decks carry the stimulus.
