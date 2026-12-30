# Follower sink sensitivity at the five #346 biases

At tt / 1.200 V / 27 °C the simulated sink-to-follower transconductance ratio
increases from 0.102 at 0.600 V to 0.205 at 1.000 V. At 0.600 V the sink
`XMSA` has its gate at 1.200 V and its drain at 0.120 V. The two devices carry
the same branch current at very different terminal biases.

This single-corner diagnostic replays the [#340 DC deck](../20261205T155120Z-dcprobe/decks/vmov_dc.spice)
byte for byte (SHA-256 `3f63dfd8b59dac81d8c1a8711868afbb336748422c0f08384f57ebf922bf829d`).
The request sweeps VCTRL from 0.590 to 1.010 V in 1 mV increments, with
`mos_tt`, `res_typ`, `cap_typ` and local mismatch disabled. The four PSP103
`gm` vectors come from the direct follower, its sink, the A-side OTA input
and its diode-connected mirror load. The remaining cards sample `vsa` at
each centre and at the ends of the five gain intervals in decision 0019.
The local run used the pinned SG13G2 v0.3.0 PDK, ngspice 47 and klt
`0.9.2.dev111+g978f7464fae1`. All 35 readings completed with zero diagnostics.
[Request](requests/gm.request.json) · [Envelope, tool and model hashes](gm.envelope.json) · [Generated corner deck](artifacts/gm/mos_tt_1p200V_27C/corner.cir)

| VCTRL (V) | Sink drain `vsa` (V) | Follower `XMFA` (µS) | Sink `XMSA` (µS) | OTA input `XMA1` (µS) | Mirror load `XMLA1` (µS) |
|---:|---:|---:|---:|---:|---:|
| 0.600 | 0.120132 | 143.74 | 14.64 | 91.01 | 126.76 |
| 0.783 | 0.215777 | 193.31 | 27.89 | 87.23 | 117.11 |
| 0.850 | 0.254653 | 208.32 | 33.65 | 84.73 | 112.64 |
| 0.895 | 0.281792 | 217.50 | 37.81 | 82.76 | 109.33 |
| 1.000 | 0.348183 | 236.23 | 48.41 | 77.30 | 100.61 |

[Decision 0019](../../../../spec/decisions/0019-vmov-cmp-replica-threshold.md#cost-and-what-is-not-shown)
uses these nominal derivatives to refer device threshold mismatch to the OTA
inputs. Quiet-state yield and the spread of the complete reader require the
seeded mismatch simulations in #323.

## Replay

From the repository root, with the pinned PDK and its four compiled OSDI models
installed, stage the single tt request in a fresh directory.

```bash
(
  set -e
  source sim/harness/preflight.sh
  sim_preflight
  probe=sim/lock-detector-smoke/results/20261230T014857Z-sink-gm-tt
  run=$(mktemp -d)/sink-gm
  sim_stage_inputs "$probe" "$run" requests
  sim_submit "$run" gm "$run/requests/gm.request.json" --backend local
)
```
