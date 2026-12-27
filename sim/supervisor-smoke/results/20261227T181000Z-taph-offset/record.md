# TAPH-offset sweep: where the tt and ff supervisor resets below one period when T4 carries the line's input offset (issue #477)

> **Historical stimulus.** At the offset-block boundary these decks contain
> nonmonotonic PWL times (TAPN 81,830 → 81,200 ps and TAPH 80,930 → 80,922 ps).
> The envelopes and table below record the outputs of those decks. The
> [corrected batch run](../20261227T201600Z-taph-offset/record.md) gives the
> same 32 settled classifications. The
> [replay instructions](../../README.md#taph-offset-sweep-issue-477) use the
> corrected generator with a one-cycle tap-launch gap.

In the archived tt and ff results, the 0 ps block settles RST high at 0.95 T and the 72 ps block first settles RST high at 0.80 T. Both blocks show RST low at 1.00 T and high at the 1.8 T control.

All values are schematic simulations of the committed `supervisor` (`design/netlist/supervisor.spice`, sha256 `567be887ad74152b5b9991f6b93573106e341e03bed6110ba552b5f68613a884`) with a 4 fF REFM load, nominal devices, typical resistors: tt / 1.200 V / 27 °C and ff / 1.320 V / −40 °C. REF has a 1 ns period, 50 % duty and 30 ps linear edges. The nominal delays from each launched edge are d for TAPN and d/2 + offset for TAPH, with the same pulse shape. Each offset is swept through 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.00 and 1.80 T, ten cycles per delay, in one transient per corner; the 0 ps block runs first. The 0.5 VDD source (0.60 V at tt, 0.66 V at ff) drives VCTRL through 20 kΩ with 0.05 pF at the node, and EN rises at 3 ns, as in #211 and the [ss near-lock sweep](../20261210T201000Z-near-lock/record.md). Simulated, never measured; a reduced-set diagnostic that grades no row.

## Why this sweep

The [closed-loop probe](../../../dll-top-smoke/results/20261227T180000Z-near-lock-probe-ttff/record.md) found T4 rising 69 ps after half the REF-to-T8 delay at tt, because T0 itself arrives 144 ps after REF. That probe carries the real 100 ps REF edge, the real T4 edge and the `tap_buffer` load as well. The intended comparison varies the offset with a common ideal edge shape.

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

The ideal stimulus gives a T4 fall lead of (T − d)/2 minus the offset. The 0 ps plateau values at 0.90 T and 0.95 T correspond to 50 and 25 ps of lead. The 72 ps plateau values at 0.75 T and 0.80 T correspond to 53 and 28 ps. The [corrected replay](../20261227T201600Z-taph-offset/record.md) gives the same settled classifications with chronological pulses. The [real-tap probe](../../../dll-top-smoke/results/20261227T180000Z-near-lock-probe-ttff/record.md) reports the sampled pulse width, rise offset, and entry lead separately.

## Provenance

Staged by the original `taph_offset.py` at PR head `a4169f3` from the [ss sweep's request](../20261210T201000Z-near-lock/requests/sweep.json); decks and requests in [decks/](decks/) and [requests/](requests/), [manifest](manifest.json). Submitted 2026-12-27 18:06–18:19 UTC from `main` at `1cb98a1` through the klt batch backend (client klt 0.10.14.dev1239, ngspice 47 on the worker) with `--submit-only --wait-for-capacity 600`: tt job `klt-sim-600350333101`, launched 18:11:01 UTC, 481 s; ff job `klt-sim-b4a1f04b4459`, launched 18:19:05 UTC, 478 s. The fleet was over its shared vCPU budget for part of the window; [submit-attempts.txt](artifacts/submit-attempts.txt) has klt's receipt per attempt. Both units recovered the DC operating point by source stepping after dynamic gmin stepping failed; see the envelope diagnostics.

The waveforms are not committed. Their SHA-256 sums are in [waveform.sha256](artifacts/waveform.sha256).
