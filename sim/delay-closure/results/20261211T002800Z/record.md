# Option d · starting schematic and 0020 baseline

**Status: candidate range and lock unresolved.** Simulated, never measured. The
two-stage figures come from the archived three-corner fleet run. The one-stage
figures come from one local TT debug point. Both use 1 GHz REF with 100 ps
edges, a real `vbp_gen`, 20 fF on T0 through T8 and VDD/2 crossings.

## Two-stage baseline from main

Regenerating the 0022 deck from main at `0b344bd` with the archived
`candidates.json` reproduced all its bytes (SHA-256
`d04802854007008dcb12339d4ce33e539554ce64cc138965b54cead12f858a3b`).
These are the shortest present `d8_c0_v*` observations for the unedited 0020
cell in fleet job `klt-sim-6b35e54c2c42`. All three occur at VCTRL = VDD.
SS misses the 0.833 ns limit by 299 ps. A missing low-voltage crossing
does not invalidate a measured minimum at the rail. [Archived fleet envelope](../20261209T233924Z/closure.envelope.json)

| MOS | VDD (V) | Temperature (°C) | REF → T8 rise (ns) | < 0.833 ns |
| --- | ---: | ---: | ---: | --- |
| SS | 1.08 | 125 | 1.131920 | Fail |
| TT | 1.20 | 27 | 0.718491 | Pass |
| FF | 1.32 | −40 | 0.489656 | Pass |

## One-stage schematic

The exported `delay_cell` retains one PMOS head (6 µm), inverter (P 1 µm,
N 0.5 µm) and NMOS tail (3 µm), all at L = 0.13 µm. The line contains eight
such cells and the matching dummy. Each of the nine public tap buffers uses
P/N widths 0.5/0.25 µm then 3/1.5 µm. Four additional branch drivers use
that same non-inverting buffer. [Candidate export](dll_top.spice)

The sum of drawn MOS W×L for the line and its tap/branch buffers is
21.16 µm² (nine cells including the dummy and thirteen buffers). The same
sum for 0020 is 30.71 µm². Layout area requires a redraw.

| Public tap | Receiver | Route stand-in after its driver |
| --- | --- | ---: |
| T4 | Supervisor TAPH | 96 fF |
| T8 | PFD FB | 51 fF |
| T8 | Supervisor TAPN | 51 fF |
| T8 | Lock-detector TAPN | 51 fF |

The 96 and 153 fF totals come from #434, extraction of GDS `8e55164a`.
The equal split of the 153 fF across T8's three branches is a schematic
assumption. The open-loop probe terminates each branch in its route capacitor.
The staged smoke also connects the receiver gates. [Extraction record](../../../mc-spacing/results/20261210T125800Z/record.md)

### TT wiring and edge check

At TT, 1.20 V, 27 °C and VCTRL = 0.650 V, ngspice 47 returned all 26
requested delays. Odd public taps invert, so a REF rise is paired with an
odd-tap fall. T4, T8 and all four branch outputs preserve polarity. Delays
below are relative to REF edge 3. The resistor models in the bias generator
printed terminal-voltage `vmax` warnings during the solve. [Debug envelope](tt-debug.envelope.json) · [ngspice log](tt-debug.log)

| Node | REF rise (ps) | REF fall (ps) |
| --- | ---: | ---: |
| Public T4 | 385.255 | 387.489 |
| Supervisor T4 branch | 619.293 | 620.281 |
| Public T8 | 622.964 | 626.123 |
| Each T8 branch, open loop | 811.808 | 815.666 |

At this bias the PFD branch rise follows public T8 by 188.844 ps. The
supervisor's T4 branch rise follows public T4 by 234.038 ps. Decisions 0005
and 0008 still require the first REF mask, the correct pairing at PFD FB,
and the half-period window at the supervisor inputs. Their timing now
includes these drivers. The lock detector likewise samples its own delayed
T8 branch. A 1 ns crossing at public T8 alone cannot establish acquisition
or false-lock exclusion.

The reference for the spacing comparison is 0020's 120.2–130.4 ps at SS
and VCTRL = 0.8 V. The public odd taps reverse which edge represents the
phase of a rising REF. A comparison of rising edges alone would mix two
different launches. [Decision 0020](../../../../spec/decisions/0020-delay-tap-two-stage-widened-starving-devices.md)

## Remaining evidence

The [open-loop deck](open.spice) has SHA-256
`ac77cd485a9a08a2a53d0f255b28c3f63de9c65841a0d31235b6dcad4d00179b`,
the input hash in the debug envelope. The 67-point request covers SS, TT
and FF from 100 mV to VDD −
100 mV and includes the reset rail. It passed batch dry-run validation.
Live submission attempt `klt-sim-987c44fe5f66`, with
`--wait-for-capacity 600`, stopped at the first upload
because the submitter lacked the `batch-runner-submit` profile. The candidate
has no fleet result. The TT debug voltage was chosen to check the topology
and measurement cards. It is not a measured one-period bias.

The bracket refinement, one-period rise/fall step tables, FF bounded-step K4
and conditional three-corner closed-loop LOCK result remain open on #357.
The three-unit smoke request passed dry-run validation. The active schematic
and layout still implement 0020. Layout selection and the decision record
await the fleet evidence. [Reproduction](../../README.md#one-stage-investigation-option-d)
