# 0024 — The taps leave `dll_top` on one matched bus, and post-layout spacing is graded at the `dll_top` ports

- **Status**: proposed. **This record relaxes no `spec/` row and edits no `design/` cell.** It takes the first of the two options #416 offers and names the boundary a post-layout spacing number is for. Its merge ratifies nothing.
- **Date**: 2026-12-10
- **Decided by**: Builder agent, issue #416 (the option its curation recommended).
- **Consumes**: [`../target-spec.md`](../target-spec.md) row 4 (grading condition: "post-layout extracted result is the graded one"), [0017](0017-row-4-monte-carlo-limit-commit-later.md) (the precondition for the row-4 Monte Carlo limit: post-layout, locked), [0007](0007-rail-1p2v-thin-oxide.md) decision 7 (the 20 fF tap load), the `dll_top` assembly of #367
- **Related**: #173 (the bench whose boundary this names), #26 and #27 (DRC and LVS of `dll_top`), #25

## Problem

#367 wired `T0..T8` as it wired every other net: one channel track each, in the order the netlist lists them. The taps' pins are one height, their tracks climb 2.5 um per tap, and two taps carry fan-out. The baseline below uses the unmatched decision 0018 stream on main at `387a125` (`dll_top.gds`, SHA-256 `f1eab597adb34da2f1fab2e5c4e81b99b181c7ada58db081792a742c69423155`), so both streams include the same supervisor. The measurement is `tap_routes` in `layout/dll_top/generate.py`.

| tap | Metal4 run (um) | Metal3 verticals, summed (um) |
|---|---:|---:|
| T0 | 0.60 | 91.80 |
| T1 | 0.60 | 94.30 |
| T2 | 0.60 | 96.80 |
| T3 | 0.60 | 99.30 |
| T4 | 1059.48 | 138.70 |
| T5 | 0.60 | 104.30 |
| T6 | 0.60 | 106.80 |
| T7 | 0.60 | 109.30 |
| T8 | 1394.39 | 381.40 |

Seven taps end at their own port label. T4 also reaches the supervisor, and T8 reaches the PFD, supervisor and lock detector at the right-hand end of the row. The unequal tap loads can contribute to spacing error even with the regular `delay_line` array (`layout/tests/test_delay_line.py`).

## Decisions

| # | Question | Decision |
|---|---|---|
| 1 | Match the tap routes, or grade at a narrower boundary? | **Match the routes** (#416 option 1). Option 2 would leave the routing as it is and exclude it from the spacing claim; that gives up the matched-load half of the rule to save the work, and is not taken. |
| 2 | Which geometry is copied? | All nine main Metal3 risers extend to the highest tap track and all Metal4 runs have the length of the longest run. Each Metal3 receiver drop has a copy on the other eight taps at the same offset and length. All nine taps have the same Metal4 run length, Metal3 riser lengths and Via3 count. Real Metal2 landings have Via2 cuts. Dummy drops terminate on Metal3. |
| 3 | Where in the channel do the taps sit? | On consecutive tracks between the two supply rails, at the top of the channel. A switching tap run then neighbours only another tap or a rail, not VCTRL or a bias track. |
| 4 | The risers beside T0 | T0's pin is a 0.6 um Metal2 stub next to the delay line's full-width REF, vbp, VCTRL, VDD and VSS pins. Those five risers keep 5 um from T0's. On the unmatched stream VCTRL was 0.6 um away and REF 0.65 um. |
| 5 | **Which boundary is a post-layout spacing number for?** | **The `dll_top` ports `T0..T8`.** A post-layout phase-spacing number for row 4 or the Monte Carlo bench of #173 comes from the extracted `dll_top` with its tap buffers, top-level routes and receiver fan-out. It is not a number for the `delay_line` tap pins. The bench #173 builds states this boundary next to its number. |
| 6 | Where does asymmetry remain? | The source Via2 meets each main riser at the pin and the Via3 meets it at the tap's own track height. The resulting source-to-track distances differ. T4 and T8 also drive real receiver landings, metal inside the receiver blocks and the input devices of the supervisor, PFD and lock detector. |

## Result

The rebuilt stream (`layout/dll_top/dll_top.gds`, SHA-256 `f0d125c36d4273545928418cb58f09d6032cbf4e37d1643174ae9dec17249d05`) has a 1394.39 um Metal4 run, five Via3 cuts and five Metal3 risers totaling 543.30 um on each tap. The 136.8 um riser is the tap's own. The 139.9, 72.6 and 132.1 um drops originate on T8 and the 61.9 um drop on T4. The other taps carry those drops as dummies on their own nets.

| tap | track y (um) | top-level Via2 cuts on the tap | source Via2 to track Via3, center-to-center (um) |
|---|---:|---:|---:|
| T0 | 140.34 | 1 | 116.2 |
| T1 | 142.84 | 1 | 118.7 |
| T2 | 145.34 | 1 | 121.2 |
| T3 | 147.84 | 1 | 123.7 |
| T4 | 150.34 | 2 | 126.2 |
| T5 | 152.84 | 1 | 128.7 |
| T6 | 155.34 | 1 | 131.2 |
| T7 | 157.84 | 1 | 133.7 |
| T8 | 160.34 | 4 | 136.2 |

Via2 counts are intersections of the top-cell cuts with the five Metal3 risers. The differing source-to-track distances and receiver landings limit what the geometric match says about source-to-port RC.

### Lumped-RC extraction

Run on both streams with klt 0.8.0 (the `scripts/klt.sh` pin):

```sh
scripts/klt.sh extract --deck sg13g2 --parasitics --parasitics-net-pattern 'T[0-8]' \
    --critical-net-pattern 'T[0-8]' --parasitics-top-cell-only --top dll_top \
    --format json layout/dll_top/dll_top.gds
```

The after report is [`tap_parasitics.json`](../../layout/dll_top/tap_parasitics.json), trimmed to the header, summary, warnings and nine tap nets. Its input hash identifies the matched stream above. The model uses one lumped series resistance per net, spread as a star across the terminals (`parasitics.model.resistance`). The top-cell totals are equal to the precision shown. They do not resolve individual source-to-port paths.

The report includes 36 vertical-overlap coupling capacitors totaling 1.81 fF. The reported pairs have empty `lateral_levels` arrays. The deck warning identifies the missing `PARASITICS.metal_sidewalls` coefficients, and klt's lateral model also has a minimum-spacing lookback shorter than the 1.9 um tap-track gap (2AMLogic/klayout-tools#9653). The nine runs switch an eighth of a period apart. The end taps have a rail on one side and the seven interior taps have neighbouring phases on both sides. Those coupling effects are outside this extraction's coverage.

| tap | top-level C before (fF) | top-level C after (fF) | C inside the blocks, after (fF) | top-level R after (ohm) | whole-net R before / after (ohm) |
|---|---:|---:|---:|---:|---:|
| T0 | 6.18 | 124.74 | 2.58 | 363.88 | 36 / 373 |
| T1 | 6.34 | 124.74 | 2.57 | 363.88 | 36 / 373 |
| T2 | 6.51 | 124.74 | 2.57 | 363.88 | 37 / 373 |
| T3 | 6.68 | 124.74 | 2.57 | 363.88 | 38 / 373 |
| T4 | 76.58 | 124.74 | 21.26 | 363.88 | 275 / 443 |
| T5 | 7.01 | 124.74 | 2.57 | 363.88 | 39 / 373 |
| T6 | 7.17 | 124.74 | 2.56 | 363.88 | 40 / 373 |
| T7 | 7.34 | 124.74 | 2.56 | 363.88 | 41 / 373 |
| T8 | 113.99 | 124.74 | 42.47 | 363.88 | 484 / 531 |

The extra in-block metal from the T4 and T8 fan-outs adds about 18.7 and 39.9 fF, respectively, compared with the roughly 2.6 fF inside the blocks on the other taps. The extraction's metal totals exclude the input capacitance of the MOS gates they drive. The spec applies a separate 20 fF consumer load at every tap port.

## What the matched load does to the buffer that drives it

The estimate below adds the 20 fF consumer load to the extracted metal C. The effective output resistance of the 3 um PMOS / 1.5 um NMOS stage in `tap_buffer` is assumed to be 1.1 kohm at tt / 1.20 V / 27 °C (sensitivity range 0.9–1.5 kohm), from generic thin-oxide drive currents. It is a first-order sensitivity model. A change in drive, swing, coupling or waveform can change the result.

| tap | wire plus consumer load before (fF) | after (fF) | increase (fF) | extra 0.69 R C at 1.1 kohm (ps) |
|---|---:|---:|---:|---:|
| T0..T3, T5..T7 | 28.8–30.0 | 147.3 | about 118 | about 90 |
| T4 | 117.9 | 166.0 | 48.1 | 37 |
| T8 | 176.5 | 187.2 | 10.7 | 8 |

The 147.3 fF load corresponds to roughly 18 times the estimated 8 fF input capacitance of that stage. At 1.1 kohm its estimated 10–90 % edge is about 360 ps. Applying the assumed slow-corner factor of 1.7 gives about 606 ps, beyond the 500 ps half-period at 1 GHz. The assumed edge model cannot determine settling or the VDD/2 crossings. In the same model, the sensitivity of buffer delay to a change in output resistance grows in proportion to load (roughly 5× on the seven ordinary taps). The mismatch distribution still needs a locked Monte Carlo result.

### Locked spacing and range

Let `a` be the delay from the external REF crossing to the corresponding unbuffered node feeding T0, `d_i` the incremental cell delays (from that node through cell 8), and `b_i` the delay from each unbuffered node to the port crossing. At the grading ports, the signed lock error `e` satisfies

```text
e = a + sum(d_1 .. d_8) + b_8 - T
spacing_i - T/8 = d_i + b_i - b_(i-1) - T/8   (i = 1 .. 8)
```

The PFD compares the internally routed T8 feedback to the supervisor's REFM path. Their timing contributes to the externally observed `e`. Even with identical cell delays, the interval error is `(e - a - b_8)/8 + b_i - b_(i-1)`. Equal buffer delays cancel in the adjacent difference at fixed cell delays. At lock, feedback also changes the cell delays, so the common buffer delay can affect every interval.

At exact external lock, the required cell-chain delay is `T - a - b_8`. For a fixed input path and frequency, increasing `b_8` requires a shorter minimum cell-chain delay and adds to the slow-corner range shortfall in [0020](0020-delay-tap-two-stage-widened-starving-devices.md) and [0022](0022-no-delay-cell-candidate-closes-the-ss-range.md). Those schematic results used the 20 fF consumer load without this routing. The change in locked range still requires an extracted run.

At 1.1 kohm, the extra in-block metal gives buffer-delay sensitivities of about 14 ps on T4 and 30 ps on T8 (about 13 and 29 ps on the earlier matched stream). They are increments of `b_4` and `b_8` in this model. The T7→T8 interval also includes `d_8` and `b_7`, and the changed feedback load can move all the cell delays. The generic resistance, unmodelled coupling and gate load leave the sign and margin of the interval error to the locked port crossings. #173 needs all eight locked intervals at the extracted T0..T8 ports into 20 fF per port, with the actual fan-out and coupling coverage documented. Random mismatch is reported separately under [0017](0017-row-4-monte-carlo-limit-commit-later.md).

### Supervisor sampling

The `OVER` estimate in `design/NOTES.md` used a common tap-buffer delay. With separate delays, its falling-T4 lead is `(T - D + b_8)/2 - b_4` at fixed REF-to-T8 delay `D`. The wire-load increments over the unmatched stream imply a shift of about `8/2 - 37 = -33 ps` at fixed `D`. The schematic sampling lead and the routed increment have different baselines. The loaded edge rate also affects sampling, so the drawn route needs the supervisor re-check with the current design and extraction.

## What the match costs

The nine top-level tap nets rise from about 238 fF to 1123 fF. Seven taps that drew 6–7 fF of top-level interconnect now draw 124.74 fF each. With the wire and the 20 fF port load combined, T4 and T8 rise by about 41 % and 6 %, respectively.

The extracted metal capacitance is 1204.39 fF (1122.69 fF top-level and 81.70 fF inside blocks). Adding nine 20 fF consumer loads gives 1384.39 fF. Assuming one full charge/discharge per period, the resulting tap-wire and load contribution is `C V² f`.

| frequency | 1.20 V (mW) | 1.32 V (mW) | Row 10 whole-macro limit (mW) |
|---|---:|---:|---:|
| 500 MHz fallback | 0.997 | 1.206 | 10 |
| 1 GHz target | 1.994 | 2.412 | 5 |
| 2 GHz stretch | 3.987 | 4.824 | 2 |

Against a 2 mW reference at 1 GHz the nominal arithmetic remainder is about 6 µW, and the high-supply estimate is about 0.41 mW above it. Row 10 applies that limit at 2 GHz, where this contribution alone exceeds it at both supplies under the full-swing assumption. Gate input capacitance, buffer short-circuit current and the rest of the macro's supply draw are outside this estimate. The row is graded by total average VDD supply power during locked operation.

## Verification and remaining evidence

- The curated `klt drc --deck sg13g2` run on the stream above reports `clean`, with 0 violations. The committed [DRC report](../../layout/dll_top/drc_report.json) records its checked rules, six skipped rules, layers without curated rules and net-aware limitations. This covers the reported rule subset. Antenna remains open (#26).
- The committed [LVS report](../../layout/dll_top/lvs_report.json) on the same stream reports `match` with the 0018 schematic (673 nets, 1282 devices and 15 pins matched). See the [layout README](../../layout/README.md#dll_top-assembly-issue-367) for the flat compare and its parameter limitations.
- The committed [PEX](../../layout/dll_top/extract/README.md) binds to this stream. Locked crossing times, range, and supply power on this extraction remain unverified (#173, #357, #434). The five risers nearest T0 are moved as in decision 4, and the asymmetric neighbours and coupling still need to be accounted for when using spacing results.

## Against the sibling precedent (EE F7)

No `<pdk>-dll` sibling exists. The nearest same-PDK precedent is `sg13g2-aib` DR-0010, which matches arrival at its I/O column with a balanced tree drawn symmetric about the column's centre and verifies it from per-net extracted R, C **and delay**, with a spread statistic across the set. This record differs, and says why:

| | DR-0010 (`sg13g2-aib`) | 0024 |
|---|---|---|
| How equal | a symmetric tree: equal by geometry | Metal3, Metal4 and Via3 copies checked on the stream (`check_matched_taps`, `check_tap_copies`) |
| Why not the same | the column is a regular array a tree can span | the taps leave one delay line at nine pins on one side and end at one port each; no tree is symmetric about them, and the destination blocks are at the far end of the row |
| Level | not stated | the heaviest tap's: the heaviest is set by the fan-out wire, which routing cannot shorten, so matching down is not available (decision 2; #419) |
| R, C | per net, compared | per net, top-level and whole: lumped top-level totals of C 124.74 fF and R 363.88 ohm on all nine, with whole-net spreads of 39.9 fF and 159 ohm |
| Delay | per net, extracted | **not produced**; klt 0.8.0 gives R and C and no delay, and the hand estimate above is not a substitute for it. #173's bench measures it at the ports |
| Spread statistic | across the set | top-level: 0 fF and 0 ohm; whole net: the ranges above. No worst-pair delay statistic |

DR-0010 asked of the tools a per-net delay and a spread statistic across a set, and said they would be filed when the layout was in hand. This layout is; neither is produced by klt 0.8.0 (nor by 0.10.0), and the tool gap is filed at `2AMLogic/klayout-tools#9674`, described as a gap and not as this design.

## Open, not decided here

The roughly 125 fF per tap follows the length of T8's fan-out route. Reducing it would take a design or floorplan change outside #416:

1. **Buffer the fan-out at the netlist.** A tap buffer per branch off T4 and T8 leaves each tap's own net a short run, and the matched copy of it a few tens of fF. It is a design change: a buffer in the PFD's feedback path moves where one period of delay is measured, and one before the supervisor's window detector moves its sampling point, so both need the false-lock record (0008) and the supervisor timing re-examined.
2. **Place the supervisor and the lock detector next to the delay line.** By the pin positions of the committed streams, not drawn, that would take T8's run from about 1.39 mm to about 1 mm, so it lowers the cost by about a third and does not remove it.

The geometric match carries roughly 125 fF of top-level wire per tap and leaves the asymmetric receiver fan-out in place.
