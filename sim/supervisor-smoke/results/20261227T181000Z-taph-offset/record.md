# TAPH-offset sweep: where the tt and ff supervisor resets below one period when T4 carries the line's input offset (issue #477)

**A 72 ps TAPH offset moves the tt reset region's lower edge from between 0.90 and 0.95 T to between 0.75 and 0.80 T, with nothing else changed.** With ideal 30 ps taps at tt / 1.200 V / 27 °C and TAPH at d/2, RST stays low from 0.70 T through 0.90 T and first settles high at 0.95 T. With TAPH at d/2 + 72 ps, RST stays low at 0.70 and 0.75 T and settles high from 0.80 T through 0.95 T. At 1.00 T both sweeps release (`a_up` and `a_dn_n` low) and at 1.8 T both assert, so the offset moves the stale-`b_up` boundary and nothing else. At ff / 1.320 V / −40 °C the table is the same, at the resolution of these 25 ps steps in lead.

All values are schematic simulations of the committed `supervisor` (`design/netlist/supervisor.spice`, sha256 `567be887ad74152b5b9991f6b93573106e341e03bed6110ba552b5f68613a884`) with a 4 fF REFM load, nominal devices, typical resistors: tt / 1.200 V / 27 °C and ff / 1.320 V / −40 °C. REF has a 1 ns period, 50 % duty and 30 ps linear edges. The nominal delays from each launched edge are d for TAPN and d/2 + offset for TAPH, with the same pulse shape. Each offset is swept through 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.00 and 1.80 T, ten cycles per delay, in one transient per corner; the 0 ps block runs first. The 0.5 VDD source (0.60 V at tt, 0.66 V at ff) drives VCTRL through 20 kΩ with 0.05 pF at the node, and EN rises at 3 ns, as in #211 and the [ss near-lock sweep](../20261210T201000Z-near-lock/record.md). Simulated, never measured; a reduced-set diagnostic that grades no row.

## Why this sweep

The [closed-loop probe](../../../dll-top-smoke/results/20261227T180000Z-near-lock-probe-ttff/record.md) found T4 rising 69 ps after half the REF-to-T8 delay at tt, because T0 itself arrives 144 ps after REF. That probe carries the real 100 ps REF edge, the real T4 edge and the `tap_buffer` load as well. This sweep changes only the offset, so it separates the offset's share from the rest.

## Settled results

H means the minimum over the two-cycle window exceeds half the supply; L means the maximum is below it. Windows begin seven periods into each plateau. The table is [sweep_table.py](sweep_table.py) on the envelopes. [tt envelope](sweep-tt.envelope.json) · [ff envelope](sweep-ff.envelope.json)

| Corner | TAPH offset (ps) | d/T | b_up | a_up | a_dn_n | OVER | set | RST | RST min (V) | RST max (V) |
|---|---:|---:|:---:|:---:|:---:|:---:|:---:|:---:|---:|---:|
| tt / 1.2 V / 27 °C | 0 | 0.700 | L | H | H | L | L | L | -0.00051 | 0.00042 |
| tt / 1.2 V / 27 °C | 0 | 0.750 | L | H | H | L | L | L | -0.00052 | 0.00041 |
| tt / 1.2 V / 27 °C | 0 | 0.800 | L | H | H | L | L | L | -0.00052 | 0.00041 |
| tt / 1.2 V / 27 °C | 0 | 0.850 | L | H | H | L | L | L | -0.00052 | 0.00041 |
| tt / 1.2 V / 27 °C | 0 | 0.900 | L | H | H | L | L | L | -0.00052 | 0.00041 |
| tt / 1.2 V / 27 °C | 0 | 0.950 | H | H | H | H | H | H | 1.19979 | 1.20019 |
| tt / 1.2 V / 27 °C | 0 | 1.000 | H | L | L | L | L | L | -0.00051 | 0.00041 |
| tt / 1.2 V / 27 °C | 0 | 1.800 | H | H | H | H | H | H | 1.19979 | 1.20019 |
| tt / 1.2 V / 27 °C | 72 | 0.700 | L | H | H | L | L | L | -0.00051 | 0.00041 |
| tt / 1.2 V / 27 °C | 72 | 0.750 | L | H | H | L | L | L | -0.00052 | 0.00041 |
| tt / 1.2 V / 27 °C | 72 | 0.800 | H | H | H | H | H | H | 1.19979 | 1.20019 |
| tt / 1.2 V / 27 °C | 72 | 0.850 | H | H | H | H | H | H | 1.19979 | 1.20019 |
| tt / 1.2 V / 27 °C | 72 | 0.900 | H | H | H | H | H | H | 1.19979 | 1.20019 |
| tt / 1.2 V / 27 °C | 72 | 0.950 | H | H | H | H | H | H | 1.19979 | 1.20019 |
| tt / 1.2 V / 27 °C | 72 | 1.000 | H | L | L | L | L | L | -0.00051 | 0.00041 |
| tt / 1.2 V / 27 °C | 72 | 1.800 | H | H | H | H | H | H | 1.19979 | 1.20019 |

ff / 1.320 V / −40 °C, same stimulus:

| Corner | TAPH offset (ps) | d/T | b_up | a_up | a_dn_n | OVER | set | RST | RST min (V) | RST max (V) |
|---|---:|---:|:---:|:---:|:---:|:---:|:---:|:---:|---:|---:|
| ff / 1.32 V / -40 °C | 0 | 0.700 | L | H | H | L | L | L | -0.00063 | 0.00051 |
| ff / 1.32 V / -40 °C | 0 | 0.750 | L | H | H | L | L | L | -0.00064 | 0.00050 |
| ff / 1.32 V / -40 °C | 0 | 0.800 | L | H | H | L | L | L | -0.00064 | 0.00050 |
| ff / 1.32 V / -40 °C | 0 | 0.850 | L | H | H | L | L | L | -0.00064 | 0.00050 |
| ff / 1.32 V / -40 °C | 0 | 0.900 | L | H | H | L | L | L | -0.00064 | 0.00050 |
| ff / 1.32 V / -40 °C | 0 | 0.950 | H | H | H | H | H | H | 1.31976 | 1.32022 |
| ff / 1.32 V / -40 °C | 0 | 1.000 | H | L | L | L | L | L | -0.00063 | 0.00051 |
| ff / 1.32 V / -40 °C | 0 | 1.800 | H | H | H | H | H | H | 1.31976 | 1.32022 |
| ff / 1.32 V / -40 °C | 72 | 0.700 | L | H | H | L | L | L | -0.00063 | 0.00051 |
| ff / 1.32 V / -40 °C | 72 | 0.750 | L | H | H | L | L | L | -0.00064 | 0.00050 |
| ff / 1.32 V / -40 °C | 72 | 0.800 | H | H | H | H | H | H | 1.31976 | 1.32022 |
| ff / 1.32 V / -40 °C | 72 | 0.850 | H | H | H | H | H | H | 1.31976 | 1.32022 |
| ff / 1.32 V / -40 °C | 72 | 0.900 | H | H | H | H | H | H | 1.31976 | 1.32022 |
| ff / 1.32 V / -40 °C | 72 | 0.950 | H | H | H | H | H | H | 1.31976 | 1.32022 |
| ff / 1.32 V / -40 °C | 72 | 1.000 | H | L | L | L | L | L | -0.00063 | 0.00051 |
| ff / 1.32 V / -40 °C | 72 | 1.800 | H | H | H | H | H | H | 1.31976 | 1.32022 |

## Reading

At tt the lower edge is set by the T4 fall lead alone. With no offset the lead is (T − d)/2: 50 ps at 0.90 T passes and 25 ps at 0.95 T fails. With 72 ps added, the lead is (T − d)/2 − 72 ps: 53 ps at 0.75 T passes and 28 ps at 0.80 T fails. The same aperture, between 25 and 50 ps on these ideal edges, sits behind both edges of the region, and the offset moves the region by exactly the offset in lead, which is twice the offset in delay. At ff the settled table is identical, so the ideal-edge aperture lies in the same (25, 50] ps at both corners at this resolution; the closed loop resolves it further, to 54 ps at tt and 27.6 to 35.9 ps at ff.

The closed loop at tt needs a lead of 54.0 to 54.5 ps for the same capture, against at most 50 ps here: the real edges and the `tap_buffer` load widen the aperture by at least 4 ps and at most about 29 ps, at the resolution of these two benches. The offset removes 69 ps of the 124 ps the ideal analysis assumes at the tt minimum delay. The offset is the cause; the edge rate and load decide on which side of the boundary the line's minimum delay falls, and at tt it falls on the resetting side by under a picosecond.

This record does not locate the `a_up` mask boundary, which lies between 0.95 T and 1.00 T at both offsets and is not resolved by the 50 ps steps. It uses ideal edges and the unloaded supervisor inputs, so it is not the real-tap region; that is in the probe.

## Provenance

Staged by [taph_offset.py](../../taph_offset.py) from the [ss sweep's request](../20261210T201000Z-near-lock/requests/sweep.json); decks and requests in [decks/](decks/) and [requests/](requests/), [manifest](manifest.json). Submitted 2026-12-27 18:06–18:19 UTC from `main` at `1cb98a1` through the klt batch backend (client klt 0.10.14.dev1239, ngspice 47 on the worker) with `--submit-only --wait-for-capacity 600`: tt job `klt-sim-600350333101`, launched 18:11:01 UTC, 481 s; ff job `klt-sim-b4a1f04b4459`, launched 18:19:05 UTC, 478 s. The fleet was over its shared vCPU budget for part of the window; [submit-attempts.txt](artifacts/submit-attempts.txt) has klt's receipt per attempt. Both units recovered the DC operating point by source stepping after dynamic gmin stepping failed; see the envelope diagnostics.

The waveforms are not committed. Their SHA-256 sums are in [waveform.sha256](artifacts/waveform.sha256).
