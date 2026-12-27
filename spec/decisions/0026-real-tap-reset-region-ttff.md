# 0026 — Real-tap reset region below one period at tt and ff: T4's input offset and the TAPH sampler aperture

- **Status**: proposed — issue #477. **This record relaxes no `spec/` row and changes no `design/` cell.** It answers the question 0023 left open (why the merged supervisor holds RST at tt on the real line) and records the accepted limit of the current supervisor until a structural remedy supersedes it.
- **Date**: 2026-12-27
- **Decided by**: Builder agent, issue #477
- **Consumes**: [0023](0023-supervisor-near-lock-bound.md) (the real-tap tt/ff acquisition runs); [0018](0018-win-det-taph-sampler-dffr-fast.md) (the `OVER` predicate, `dffr_fast`, the set/clear latch); [0005](0005-false-lock-exclusion.md) part 3 (the half-period window detector)
- **Evidence**: the sampler probe [sim/dll-top-smoke/results/20261227T180000Z-near-lock-probe-ttff](../../sim/dll-top-smoke/results/20261227T180000Z-near-lock-probe-ttff/record.md) and the TAPH-offset sweep [sim/supervisor-smoke/results/20261227T181000Z-taph-offset](../../sim/supervisor-smoke/results/20261227T181000Z-taph-offset/record.md). Schematic simulations at 1 GHz on the committed `dll_top` and `supervisor`, nominal devices, reduced-set corners: tt / 1.200 V / 27 °C and ff / 1.320 V / −40 °C. Simulated, never measured; no row is graded here.

## Decision

Accept the limit of the current supervisor with the real loaded line. `OVER` asserts at line delays below one period at tt and ff, and at tt the region reaches the line's minimum delay, so no delay the tt line can produce is reset-free below the band that `a_up` masks. Acquisition to one period from a start below the region is blocked at both corners by the supervisor, not by the loop. Rows 2 and 8 cannot pass at tt or ff on this circuit at 1 GHz, and by the arithmetic below not at 1.2 GHz either, until the `OVER` predicate or its sampling point changes. The remedy is structural, needs its own decision record and testbench, and is not made here; the candidates and the next probe are named below.

0018 says `dffr_fast` restores release at 0.8 T. That holds for ideal-source taps at ss and tt. It does not hold for the loaded line at tt, where 0.8 T lies inside the reset region, because the lead the sampler sees is about 70 ps shorter than the ideal analysis assumes (below). Do not use 0018's release as a real-tap guarantee; 0023 said so, and this record gives the reason.

## What the probe shows

The probe is the 2026-12-22 replay with the three `win_det` samples and the `b_up` master saved, each unit stopped after its recorded `OVER` assertions. It reproduces the committed trace: at tt s1 `OVER` rises at 1.4201 ns and RST at 1.5908 ns, as in [trace.json](../../sim/dll-top-smoke/results/20261222T000300Z-near-lock-ttff/trace.json). Numbers below are from the fleet run, tt / 1.200 V / 27 °C, s1 and s5b, which agree within 2 ps on the times quoted here. [Probe record](../../sim/dll-top-smoke/results/20261227T180000Z-near-lock-probe-ttff/record.md)

**The taps.** REF rise to each tap rise, same launch: T0 144.0, T1 219.3, T2 291.2, T3 362.9, T4 444.8, T5 506.6, T6 578.5, T7 650.3, T8 752.3 ps. T4 rises 68.7 to 68.9 ps after half the REF-to-T8 delay of the same launch, at every launch.

**The asserting edge.** At the REF rise of 1.0500 ns, T4 had fallen 54.0 ps earlier and T8 had risen 248.2 ps earlier. Just before the rise `b_up` was low, `a_up` low and `a_dn_n` high. After it `a_up` rose at +108.8 ps, `b_up` rose at +291.3 ps with TAPH at 0 V, `OVER` rose at +370.1 ps, `set` followed, and RST latched at 1.5908 ns. `a_dn_n` never moved. From the next REF rise on, all three terms are high before every REF rise and `OVER` stays high.

**The sampler's boundary at tt, from s3.** The mid-range start puts the line at 0.96 T with VCTRL at the rail; the delay falls to 0.745 T, RST releases at 13.96 ns, VCTRL falls and the delay climbs. At the REF rises from 15.05 to 21.05 ns the T4 lead went from 57.2 down to 54.5 ps and `b_up` captured 0 every time, so OVER stayed low. At 22.0500 ns the lead was 53.3 ps, `b_up` rose 248 ps after the rise and OVER asserted; RST latched, the delay came back to 0.748 T, `b_up` fell at 36 ns and RST released again; the third latch, at 40.58 ns, held because the rail-driven delay then settled at 0.754 to 0.756 T. On these launches `b_up` captures 0 at a T4 lead of 54.5 ps and above and 1 at 54.0 ps and below (s1 and s5b at 54.0, s3 at 53.9 and less): the real-tap tt bracket of the `b_up` sampler is (54.0, 54.5] ps, and the line's minimum delay sits on it. The `a_up` mask also has a boundary on real taps: at 1.0500 ns T8 led REF by 38.5 ps and `a_up` stayed low; at 2.0500 ns it led by 60.7 ps and `a_up` rose, and that, not `b_up`, produced the first assertion (T4 was still high).

**The `b_up` master at that edge.** T4 fell at −54.0 ps. `dn` rose at −10.8 ps (the `inv2x_lv` on TAPH takes 43 ps on this load), `ckb` fell at +69.4 ps, `ckd` rose at +82.0 ps. `qmb` rose only at +79.5 ps, after `ckb` had fallen, and fell back at +157.6 ps; `qm` dipped below 0.6 V from +173.2 to +178.7 ps and returned high. The master had started to take D = 0 (`rm` low, `qmb` rising) but had not completed it when `ckb` fell; the cut-off made `rm` high again, the latch regenerated to `qm` = 1, and the slave passed that stale 1 to `b_up`.

## Which term is wrong, and why

| Candidate | Verdict | Evidence |
|---|---|---|
| TAPH (T4) fall too close to REF | **In**, as the cause | The T4 fall leads REF by 54.0 ps at d = 0.752 T. 0018 and 0023 assume (T − d)/2 = 124 ps there. |
| A stale `b_up` capture | **In**, as the mechanism | `b_up` rises 291 ps after a REF rise at which TAPH had been low for 54 ps; the master race above. |
| The TAPN (T8) qualifier | **Out** as a cause | `a_up` = 1 and `a_dn_n` = 1 are correct samples: T8 rose 248 ps before REF and is low at REF fall. They are what the predicate asks for at d in (0.5 T, T) as much as at (1.5 T, 2 T); only TAPH separates the two, and TAPH's sample is the one that fails. |
| Pulse shape | See the offset sweep below | T4's fall takes 102 ps (90–10 %) and REF's rise 82 ps (10–90 %, the spec's 100 ps edge), against 30 ps in the 0018 and 0023 sweeps. |

### Why T4 is late: the line's input offset

The window detector takes T4 as the half-period reference and assumes T4 = d/2. On the real line T0, the buffered REF, arrives 144 ps after REF (the first `tap_buffer` on the 100 ps input edge), and every tap carries that offset: T_k = t0 + k·τ. So T4 = t0 + 4τ = d/2 + t0/2. At tt that is 72.0 ps, less 3.3 ps of tap-to-tap non-uniformity (the per-stage steps run from 62 to 102 ps; T8's buffer also drives the PFD and the lock detector). The T4 fall therefore leads the next REF rise by (T − d)/2 − 69 ps, not (T − d)/2. At the tt minimum delay of 0.752 T the lead is 54 ps, not 124 ps.

### Why 54 ps is not enough

`dffr_fast`'s D = 0 path is D → `dn` → `rm` → `qmb` → `qm`, four gates, racing the cut-off CK → `ckb`. With this drive the first gate alone takes 43 ps, and REF's own 82 ps edge puts `ckb` 69 ps after the half-rail crossing. On these launches the master latches 0 before it is cut off at a lead of 54.5 ps and above and loses the race at 54.0 ps and below (s1, s5b, s3). The 0018 ideal-tap tt bracket of (40, 60] ps was measured with 30 ps edges and no `tap_buffer` load, and it straddles 54 ps.

### Why the tt loop stays reset

`OVER` sustained holds `set` high, `clr = nhi AND !set` stays low, and RST cannot clear even with VCTRL at the high rail (0018). RST high turns on `XMRST`, which holds VCTRL at VDD, which is the minimum delay, which is the 54 ps lead. The loop is in the region from its first REF edge, and nothing inside the region releases it. That is the tt hold of 0023. The s3 trajectory shows the hold is not the only outcome: when the rail-driven delay happens to fall under the entry (0.745 to 0.748 T in s3), `b_up` captures 0, OVER drops and RST releases; VCTRL then falls, the delay climbs through the entry within 8 ns, and the loop is reset again. A release followed by a reset and a hold, or a release followed by an endless cycle (ff, below), is the same region seen from different starting points. The difference between "held" and "reset over and over" at tt is 1 to 2 ps of minimum delay against a sampler boundary of (54.0, 54.5] ps.

## ff

The same mechanism with the numbers scaled. T0 is 103 ps after REF, and at the assertion T4 rises 65 ps after half the delay (463.8 ps against 398.6). The ff sampler is about twice as fast as at tt: `b_up` captures 0 at a T4 lead of 35.9 ps and above and 1 at 27.6 ps and below, a bracket of (27.6, 35.9] ps at the resolution the loop offers, against (54.0, 54.5] ps at tt. The ff line's minimum delay is 0.51 T, where the T4 lead is 195 ps, so the ff loop starts outside the region and is reset on its way up: as VCTRL falls and the delay climbs, the lead reaches 27 ps at 0.797 T and `b_up` goes stale (OVER at 8.2455 and 101.2549 ns in s3, from the REF rises of 8.05 and 101.05 ns). RST latches, `XMRST` drives VCTRL to the rail, RST releases at 10.52 and 103.53 ns, and the cycle repeats every 93 ns, as 0023 recorded. `a_up` and `a_dn_n` are high at every REF rise of the ramp: correct samples, not the error. The master race is the same: `dn` rose 1 ps before REF, `ckb` fell at +55.7 ps, `qmb` rose at +68.2 ps, after the cut-off, and `b_up` rose at +144 ps with TAPH at 0 V.

The maximum-rail start (s2) is the same cycle from a different start: the line begins at 0.927 T, RST releases at 2.26 ns, VCTRL falls for 96 ns while the delay climbs from 0.51 T, and `b_up` goes stale at the REF rises of 98.05 and 191.05 ns with T4 leads of 26.7 and 27.2 ps, after passes at 35.9 and 37.4 ps the rise before. Over both ff units the `b_up` sampler captures 0 at a T4 lead of 35.9 ps and above and 1 at 27.6 ps and below: the ff bracket is (27.6, 35.9] ps, on four assertions and five passes.

## The TAPH-offset sweep

To separate the offset from the edge rate and the `tap_buffer` load, the supervisor was swept alone with ideal 30 ps taps, TAPH at d/2 and at d/2 + 72 ps. At tt with no offset, RST stays low from 0.70 to 0.90 T and first settles high at 0.95 T; with the 72 ps offset it stays low at 0.70 and 0.75 T and settles high from 0.80 T. Both release at 1.00 T (`a_up` and `a_dn_n` low) and assert at 1.8 T. The lower edge is set by the T4 fall lead alone: 50 ps passes and 25 ps fails without the offset, 53 ps passes and 28 ps fails with it. One aperture, 25 to 50 ps on these ideal edges, sits behind both edges of the region, and the offset moves the region by twice itself in delay. At ff the settled table is identical at this resolution. The closed loop at tt needs a lead of 54.0 to 54.5 ps for the same capture, against at most 50 ps on ideal edges: the real 100 ps REF edge, the 102 ps T4 fall and the sampler load widen the aperture by at least 4 ps, at the resolution of these two benches.

**Pulse shape is ruled in as a secondary term and ruled out as the cause.** The offset removes 69 of the 124 ps that the ideal analysis assumes at the tt minimum delay. The edge rate and load then decide on which side of the boundary the line's minimum delay falls, and at tt it falls on the resetting side by under a picosecond. [Offset sweep](../../sim/supervisor-smoke/results/20261227T181000Z-taph-offset/record.md)

## Reset region per corner, and the consequence

Lower edge: the delay at which the T4 fall lead falls under the `b_up` sampler's aperture. Upper edge: where `a_up` stops capturing T8 high. All figures are 1 GHz, nominal devices, simulated.

| Corner | `b_up` aperture, as a T4 fall lead | Lower edge, from below | Upper edge | What the loop does |
|---|---|---|---|---|
| tt / 1.200 V / 27 °C | (54.0, 54.5] ps | 0.752 T, the line's minimum delay; the lead there is 53.7 to 54.0 ps | between 0.937 T (asserts) and 0.962 T (masked); the `a_up` boundary is a T8 lead of (38.5, 60.7] ps | s1 and s5b held at 0.752 T from their first REF edges; s3 released twice and was held the third time |
| ff / 1.320 V / −40 °C | (27.6, 35.9] ps | 0.797 T | not measured on real taps; the late-clock start of 0023 was first reset at 1.024 T, so the region reaches above T | reset every 93 ns from every graded start except power-up, never held |

Ideal-tap reference (supervisor alone, 30 ps edges): at tt and at ff the entry is (0.90, 0.95] T with TAPH at d/2 and (0.75, 0.80] T with it at d/2 + 72 ps; release at 1.00 T at both offsets.

**Consequence for rows 2 and 8.** At 1 GHz, simulated, every graded tt and ff start of 0023 fails row 8 on the supervisor: it is reset at a delay below T before the loop can reach T, whether the reset then holds (tt) or repeats (ff). Row 2's Locked predicate cannot be met at 1 GHz at tt or ff on this circuit from any of the row-8 start states. The five tt and ff solver failures of 0023 are unaffected and stay ungraded. Arithmetic from these 1 GHz figures, not simulation, and not to be entered in any row: the TAPH high time is REF's high time carried down half the line, so it is T/2 (501 ps here) and scales with T, and the entry is d = T − 2·(offset + aperture). At tt, with 69 and 54 ps held fixed: at 1.2 GHz (T = 833 ps) the entry is 833 − 2·(69 + 54) ≈ 587 ps (0.70 T), below the line's 752 ps minimum delay, so the whole range up to the `a_up` mask still lies in the region; at 0.8 GHz (T = 1.25 ns) it is ≈ 1004 ps (0.80 T), so the region does not close: it starts at about the same fraction of T as at 1 GHz, and a lower frequency alone is not a remedy. At ff, with 65 and 36 ps, the 1.2 GHz entry is ≈ 631 ps (0.76 T), above the line's minimum delay of about 510 ps, so the loop still ramps into the region. The aperture and the offset are held fixed in seconds; T/2 and (T − d)/2 scale.

## What would change it

The lead (T − d)/2 goes to zero as d approaches T, so any sampling of T4 at a fixed phase of REF is marginal at the lock point, with or without the input offset. The `a_up` mask is what makes the predicate usable at all, and it is a band of finite width on both sides of T. The input offset (69 ps at tt) and the loaded sampler aperture (at least 54 ps at tt) have moved the stale-`b_up` boundary down and the mask has not moved with it. Candidates for a superseding record, none decided here:

1. A TAPH sampling point not tied to (T − d)/2: for every d up to T, T4 has fallen by t0/2 = 69 ps after REF, and for the 1.5 T to 2 T fault it falls between 319 and 569 ps after REF; so sampling T4 with REF delayed by t_d in (69 + t_su, 319 − t_su), about 125 to 265 ps at tt, gives a clean `b_up` on both sides. The aperture is narrow and corner-dependent (ss: slower sampler, larger t0), so a fixed gate delay is unlikely to track it; this needs a sweep before any cell is sized.
2. A different `OVER` predicate that measures a ratio rather than a level: the duty of T4 against REF is about one half at one period and about t0/T at two. Robust to the offset in principle; a new sub-block.
3. Removing the offset alone (clocking `win_det` from T0, or matching the T4 and T8 loads) moves the entry back up by about 0.14 T, to about 0.9 T at tt. The loop would then be reset at 0.89 T instead of at its minimum delay. It is not a remedy.

Next probe: a supervisor-level sweep with the measured real edges (100 ps REF, 102 ps T4 fall, +69 ps T4 offset) at tt, ff and ss, 10 ps steps, to place both edges of the region at each corner; the closed loop cannot hold a phase inside it. On the real line, the exit above T is unmeasured at both corners.

## Costs and what is not established

- No cell changes, no layout impact, no netlist change; `design/netlist.sh --check` is unaffected.
- **Not established**: the exit of the region above T on real taps at tt or ff; the ss real-tap region; the entry at ff to better than the sweep resolution; mismatch (nominal devices only); the separate shares of the T4 offset, the sampler aperture and the pulse shape (the offset sweep separates the offset from the rest with ideal edges only); behaviour at 0.8 and 1.2 GHz (nothing simulated off 1 GHz); whether the loop could sit at d = T if it reached it, where `b_up` is a correct 1 and `OVER` reduces to `a_up AND NOT a_dn`, both marginal.
- The tt s5b, ff s3 and ff s2 units, which include both ff units this record rests on, carry a `nonconvergence` warning (dynamic gmin stepping failed). tt s5b recovered the DC point by homotopy and agrees with s1 within 2 ps on the times quoted here; no homotopy recovery was recorded at ff ([probe record](../../sim/dll-top-smoke/results/20261227T180000Z-near-lock-probe-ttff/record.md), Provenance).
