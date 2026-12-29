# 0026 — Real-tap reset region below one period at tt and ff: T4's input offset and the TAPH sampler aperture

- **Status**: proposed — issue #477. **This record relaxes no `spec/` row and changes no `design/` cell.** It answers the question 0023 left open (why the merged supervisor holds RST at tt on the real line) and records the accepted limit of the current supervisor until a structural remedy supersedes it.
- **Date**: 2026-12-27
- **Decided by**: Builder agent, issue #477
- **Consumes**: [0023](0023-supervisor-near-lock-bound.md) (the real-tap tt/ff acquisition runs); [0018](0018-win-det-taph-sampler-dffr-fast.md) (the `OVER` predicate, `dffr_fast`, the set/clear latch); [0005](0005-false-lock-exclusion.md) part 3 (the half-period window detector)
- **Evidence**: the sampler probe [sim/dll-top-smoke/results/20261227T180000Z-near-lock-probe-ttff](../../sim/dll-top-smoke/results/20261227T180000Z-near-lock-probe-ttff/record.md) and the TAPH-offset sweep [sim/supervisor-smoke/results/20261227T201600Z-taph-offset](../../sim/supervisor-smoke/results/20261227T201600Z-taph-offset/record.md). Schematic simulations at 1 GHz on the committed `dll_top` and `supervisor`, nominal devices, reduced-set corners: tt / 1.200 V / 27 °C and ff / 1.320 V / −40 °C. Simulated, never measured; no row is graded here.

## Decision

Record the simulated limit of the current supervisor with the real loaded line at 1 GHz. Stale `b_up` samples assert `OVER` below one period at both corners. At tt the s1/s5b rail delay of about 0.752 T already lies in the region. At ff the first stale samples on the s2/s3 ramps use delays of 0.807–0.809 T. The 1 GHz runs fail the acquisition required by rows 2 and 8. The ff power-up start parks near 0.51 T without an `OVER` or `RST` rise. Those rows remain open. The frequency calculations below are conditional predictions. A structural remedy and its testbench need a separate decision.

0018 says `dffr_fast` restores release at 0.8 T. That holds for ideal-source taps at ss and tt. At the s1/s5b rail delay on the loaded tt line, the sampled T4 fall leads REF by about 70 ps less than in the ideal analysis, and reset holds.

## What the probe shows

The probe is the 2026-12-22 replay with the three `win_det` samples and the `b_up` master saved, each unit stopped after its recorded `OVER` assertions. It reproduces the committed trace: at tt s1 `OVER` rises at 1.4201 ns and RST at 1.5908 ns, as in [trace.json](../../sim/dll-top-smoke/results/20261222T000300Z-near-lock-ttff/trace.json). Numbers below are from the fleet run, tt / 1.200 V / 27 °C, s1 and s5b, which agree within 2 ps on the times quoted here. [Probe record](../../sim/dll-top-smoke/results/20261227T180000Z-near-lock-probe-ttff/record.md)

**The taps.** REF rise to each tap rise, same launch: T0 144.0, T1 219.3, T2 291.2, T3 362.9, T4 444.8, T5 506.6, T6 578.5, T7 650.3, T8 752.3 ps. In s1 T4 rises 68.7 to 68.9 ps after half the REF-to-T8 delay of the same launch.

**The asserting edge.** At the REF rise of 1.0500 ns, T4 had fallen 54.0 ps earlier and T8 had risen 248.2 ps earlier, from the 0.0500 ns launch with a delay of 751.8 ps. Just before the rise `b_up` was low, `a_up` low and `a_dn_n` high. After it `a_up` rose at +108.8 ps, `b_up` rose at +291.3 ps with TAPH at 0 V, `OVER` rose at +370.1 ps, `set` followed, and RST latched at 1.5908 ns. `a_dn_n` never moved. From the next REF rise on, all three terms are high before every REF rise and `OVER` stays high.

**The `a_up` mask near one period in tt s3.** At 1.0500 ns T8 led REF by 38.5 ps, from a 961.5 ps sampled delay, and `a_up` stayed low. At 2.0500 ns it led by 60.7 ps, from a 939.3 ps sampled delay, and `a_up` rose. T4 was still high at that REF rise, and the newly asserted `a_up` enabled the first OVER rise while RST was already high.

**The `b_up` master at the s1 assertion.** T4 fell at −54.0 ps. `dn` rose at −10.8 ps (the `inv2x_lv` on TAPH takes 43 ps on this load), `ckb` fell at +69.4 ps, `ckd` rose at +82.0 ps. `qmb` rose only at +79.5 ps, after `ckb` had fallen, and fell back at +157.6 ps; `qm` dipped below 0.6 V from +173.2 to +178.7 ps and returned high. The master had started to take D = 0 (`rm` low, `qmb` rising) but had not completed it when `ckb` fell; the cut-off made `rm` high again, the latch regenerated to `qm` = 1, and the slave passed that stale 1 to `b_up`.

## Which term is wrong, and why

| Candidate | Verdict | Evidence |
|---|---|---|
| TAPH (T4) fall too close to REF | **In**, as the cause | The T4 fall leads REF by 54.0 ps at d = 0.752 T. 0018 and 0023 assume (T − d)/2 = 124 ps there. |
| A stale `b_up` capture | **In**, as the mechanism | `b_up` rises 291 ps after a REF rise at which TAPH had been low for 54 ps; the master race above. |
| The TAPN (T8) qualifier | **Out** as a cause | `a_up` = 1 and `a_dn_n` = 1 are correct samples: T8 rose 248 ps before REF and is low at REF fall. They are what the predicate asks for at d in (0.5 T, T) as much as at (1.5 T, 2 T); only TAPH separates the two, and TAPH's sample is the one that fails. |
| Pulse shape | Width contributes to the lead. The effect of slew on capture remains unresolved. | At tt s1 the sampled pulse is 501.2 ps wide, the T4 fall takes 102 ps (90–10 %), and the REF rise takes 82 ps (10–90 %). At ff, 520.3–521.8 ps pulse widths cost another 20.3–21.8 ps of lead beside the sampled rise offset. |

### Why T4 is late: the line's input offset

The window detector takes T4 as the half-period reference and assumes T4 = d/2. On the real line T0, the buffered REF, arrives 144 ps after REF (the first `tap_buffer` on the 100 ps input edge), and every tap carries that offset: T_k = t0 + k·τ. So T4 = t0 + 4τ = d/2 + t0/2. At tt that is 72.0 ps, less 3.3 ps of tap-to-tap non-uniformity (the per-stage steps run from 62 to 102 ps; T8's buffer also drives the PFD and the lock detector). For a launch with sampled T8 delay `d`, T4 rise offset `O = t4_rise − d/2` and T4 high time `W`, the fall leads the next REF rise by `T − d/2 − O − W`. At tt s1, `O = 68.9 ps` and `W = 501.2 ps`, leaving 54.0 ps at the sampled delay of 751.8 ps. The ideal pulse would give about 124 ps.

### Why 54 ps is not enough

`dffr_fast`'s D = 0 path is D → `dn` → `rm` → `qmb` → `qm`, racing the cut-off CK → `ckb`. With this drive the first gate takes 43 ps and `ckb` falls 69 ps after REF's half-rail crossing. On the observed entry trajectories, `b_up` stayed low at 54.5 ps of lead (s3) and took the stale high at 54.0 ps (s1 and s5b) or less (s3). This brackets the entry aperture at (54.0, 54.5] ps for those conditions. With reset already held in s3, `b_up` stayed high at leads of 54.9 and 55.3 ps. At 35.0500 ns it fell at +385.9 ps with 55.5 ps of lead, and RST released at 36.0261 ns. This is the observed release trajectory.

### Why the tt loop stays reset

Sustained `OVER` keeps `set` high and `clr = nhi AND !set` low (0018). RST turns on `XMRST`, drives VCTRL to the high rail and maintains the s1/s5b minimum delay with its 53.7–54.0 ps T4 lead. This sustains the stale capture. In s3 RST releases twice as the delay falls to about 0.745–0.749 T. Each ensuing ramp re-enters the region. After the third assertion the lead settles at 52.7–53.2 ps with RST held.

## ff

At the first s3 assertion, the REF rise at 8.0500 ns samples the T8 crossing 191.4 ps before it. The 7.0500 ns launch took 808.6 ps to reach T8. T4 rose 452.0 ps after that launch, an offset of 47.7 ps from half its T8 delay, and fell 27.0 ps before the sampling edge. This gives a 521.0 ps sampled pulse. The new launch at 8.0500 ns has a 797.2 ps T8 delay and a 65.2 ps T4 rise offset. Its T8 rise at 8.8472 ns follows both OVER at 8.2455 ns and RST at 8.3613 ns.

`a_up` and `a_dn_n` are high at the four asserting REF rises on the ramps; at other REF rises on those ramps the recorded levels include low ones, which mask `OVER` there. The `b_up` master runs the same race as at tt. At 8.0500 ns, `dn` rose 1 ps after REF, `ckb` fell at +55.7 ps, `qmb` rose at +68.2 ps, and `b_up` rose at +144.4 ps with TAPH at 0 V. RST then drives VCTRL to the rail. It releases and the ramp recurs about 93 ns later.

| Start | Sampling REF (ns) | Last passing sampled delay (ps) | First stale sampled delay (ps) | New delay at assertion (ps) | T4 lead, pass → stale (ps) |
|---|---:|---:|---:|---:|---:|
| s3 | 8.0500 | 785.5 | 808.6 | 797.2 | 37.6 → 27.0 |
| s3 | 101.0500 | 789.1 | 807.9 | 796.5 | 37.1 → 27.6 |
| s2 | 98.0500 | 789.7 | 807.2 | 793.6 | 35.9 → 26.7 |
| s2 | 191.0500 | 786.5 | 806.7 | 794.4 | 37.4 → 27.2 |

On the four stale samples, the T4 rise offsets of 47.7–48.9 ps and the pulse-width excesses of 20.3–21.8 ps together remove about 69 ps from the ideal lead. The observed entry aperture is (27.6, 35.9] ps. The s2/s3 ramps start near 0.51 T outside the region and reach it as VCTRL falls.

## The TAPH-offset sweep

The [corrected sweep](../../sim/supervisor-smoke/results/20261227T201600Z-taph-offset/record.md) exercised the supervisor alone with ideal 30 ps taps at `d/2` and `d/2 + 72 ps`, at tt and ff. With no offset, RST first settles high at 0.95 T; with 72 ps, at 0.80 T. Both offsets show RST low at 1.00 T and high at the 1.8 T control. All 32 settled classifications match the [historical run](../../sim/supervisor-smoke/results/20261227T181000Z-taph-offset/record.md), whose decks had overlapping PWL pulses at the offset-block boundary.

The real-tap waveforms establish the lead and capture mechanism above. They do not isolate the effect of edge rate or sampler load. The next probe below uses loaded timing to bound that effect and locate the region on both sides of T.

## Reset region per corner, and the consequence

All entries in the table are simulated at 1 GHz with nominal devices. Below T, stale `b_up` enables `OVER` on entry while the T8 samples are high. Toward T, low `a_up` can mask `OVER`.

| Corner | Observed `b_up` entry aperture | Lower edge on the observed trajectories | Upper edge below T |
|---|---|---|---|
| tt / 1.200 V / 27 °C | (54.0, 54.5] ps lead | Reaches the s1/s5b rail delay (about 0.752 T). In s3 the final ramp brackets entry between 750.2 and 751.5 ps. | Between sampled delays of 939.3 ps (asserts) and 961.5 ps (masked) in s3. The T8 rise leads are 60.7 and 38.5 ps respectively. |
| ff / 1.320 V / −40 °C | (27.6, 35.9] ps lead | Last passes at 785.5–789.7 ps and first stale samples at 806.7–808.6 ps, paired above. | Unmeasured on the real taps. 0023 reports an OVER rise during the late-clock start at a launch delay of 1.024 T. The sampled edge for that assertion is unresolved. |

**Consequence for rows 2 and 8.** At 1 GHz the nine starts with usable waveforms in 0023 all miss the one-period lock requirement. Three tt starts end with reset held, five ff starts see repeated resets, and ff power-up s5a parks at high VCTRL with delay 0.5114–0.5144 ns across 2,000 REF edges and zero OVER and RST rises. The five solver failures remain ungraded with unknown lock outcomes. These reduced-set diagnostics already show a failure at the center of the required row-2 range and a failure of the all-start acquisition required by row 8. [Per-start results and trace](../../sim/dll-top-smoke/results/20261222T000300Z-near-lock-ttff/record.md)

**Conditional frequency prediction.** If the rise offset `O`, the entry aperture `A` and the width excess `E = W − T/2` stay fixed in picoseconds, the entry estimate is `d = T − 2·(O + E + A)`. Using tt s1's `O ≈ 69 ps`, `E ≈ 1 ps` and `A ≈ 54 ps` gives about 585 ps at 1.2 GHz (0.70 T) and 1002 ps at 0.8 GHz (0.80 T). At 1.2 GHz the predicted entry would lie below the approximately 752 ps s1/s5b rail delay if that delay carries over. Using the sampled ff values `O ≈ 48 ps`, `E ≈ 21 ps` and `A` of about 28–36 ps gives about 623–639 ps at 1.2 GHz (0.75–0.77 T), above the approximately 510 ps ff rail delay if that carries over. These estimates locate a possible entry under the assumed pulse shape and sampling conditions. Closed-loop runs at the other frequencies are needed to establish acquisition and the mask or release boundaries there.

## What would change it

With the present REF sampling edge and ideal taps, the T4 fall lead (T − d)/2 goes to zero as d approaches T. The predicate relies on the `a_up` mask around T. Its real-tap extent above T is unresolved. The tt sampled rise offset and entry aperture consume about 123 ps of lead even before accounting for the small width excess. Candidates for a superseding record, none decided here:

1. Delay the TAPH sampling point. Holding the tt s1 offset and width excess fixed predicts a T4 fall by about +70 ps for delays up to T and at about +320 to +570 ps for delays of 1.5 T to 2 T. Allowing roughly 55 ps on either side leaves a candidate sampling delay of 125–265 ps at tt. Other corners and launch conditions need to be swept before choosing a delay.
2. A different `OVER` predicate that measures a ratio rather than a level: the duty of T4 against REF is about one half at one period and about t0/T at two. Robust to the offset in principle; a new sub-block.
3. Shift the sampling clock. At tt s1 the 751.8 ps REF-to-T8 launch gives T4 a 54.0 ps fall lead at REF. Holding the T4 rise offset, pulse width and sampler aperture fixed, each additional 2 ps of line delay consumes 1 ps of lead. Sampling 69 ps later would therefore move the estimated `b_up` entry to 751.8 + 2 × 69 ≈ 890 ps. Clocking `win_det` from T0 would sample 144 ps after REF at this corner, giving 198 ps of lead on the same launch and an estimated entry at 751.8 + 2 × 144 ≈ 1040 ps. Both estimates use input REF to T8 as the delay reference. The 1000 ps lock target lies between them. A sweep with the shifted clock must establish where `a_up` and `a_dn_n` qualify `OVER` before either estimate can predict reset.

Next probe: sweep supervisor timing at tt, ff and ss in 10 ps steps with each corner’s pulse shape and load from its real-tap waveform. Include the tt 102 ps T4 fall and roughly 69 ps rise offset, and the ff roughly 48 ps rise offset and 521 ps high time. Sweep entry and release separately and locate the `a_up` mask on both sides of T.

## Costs and what is not established

- **Not established**: the exit of the region above T on real taps at tt or ff; the ss real-tap region; a static ff threshold beyond the four ramp brackets; mismatch (nominal devices only); the separate shares of the T4 offset, the sampler aperture and the pulse shape pending a loaded timing sweep; behaviour at 0.8 and 1.2 GHz (nothing simulated off 1 GHz); whether the loop could sit at d = T if it reached it, where `b_up` is a correct 1 and `OVER` reduces to `a_up AND NOT a_dn`, both marginal.
- The tt s5b, ff s3 and ff s2 units, which include both ff units this record rests on, carry a `nonconvergence` warning (dynamic gmin stepping failed). tt s5b recovered the DC point by homotopy and agrees with s1 within 2 ps on the times quoted here; no homotopy recovery was recorded at ff ([probe record](../../sim/dll-top-smoke/results/20261227T180000Z-near-lock-probe-ttff/record.md), Provenance).
