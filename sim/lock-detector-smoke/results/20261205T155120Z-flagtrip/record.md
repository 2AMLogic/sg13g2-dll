# lock-detector-smoke record (vmov_cmp flag-to-STILL transfer, revised interface, issue #340)

**PROBE, not a graded spec result** (`sim/corners.json`: the reduced set is never a recorded result).
Simulated, never measured.

## Question

In the #230 transfer (`../20261205T150157Z-nand2trip/`), `vmov_cmp` drove `XSN nand2_lv` and `XSI inv_lv` directly from
its analog stillness flags `sa`/`sb`. With both flags resting at one mid-rail level, the series NMOS stack and parallel
PMOS pair of `nand2_lv` put the restored-`STILL` switching threshold at 54.6–55.4 % of the rail (0.6554 / 0.5892 /
0.7311 V at tt / ss / ff, typical devices, ngspice 47), leaving only **11.8 mV (1.1 % of rail)** below the #196 ss flag
minimum (`sa_min_085` = 0.6010 V). Issue #340 widens the replica/sense PMOS mirrors (`MQPxR`/`MQPxS` from 2 µm / 1 µm to
4 µm / 1 µm, `MQNxS` from 1.6 µm / 0.5 µm to 1.73 µm / 0.5 µm) and replaces `XSN` + `XSI` inside `vmov_cmp` with per-flag
`inv_lv` buffers (`XISA`, `XISB`) feeding a device-level 2-input CMOS NOR (`MNORP1`/`MNORP2` 2 µm / 0.13 µm, `MNORN1`/`MNORN2`
1 µm / 0.13 µm; shared `nand2_lv` untouched). Where does the revised output interface switch, and what quiet margin does it
leave at the flag minimum at tt, ss and ff?

## Method

- Deck `decks/flagtrip.spice` = the updated `design/netlist/lock_detector.spice`
  (`sha256:1ee0e3e6da1f4f9f94c22eff667975d307bca933349aa9bc46d785347508de36`, `design/netlist.sh --check` clean; `inv_lv` and
  `nand2_lv` used verbatim) + the probe body (`vmov_cmp_out` wraps the exact 6-element output stage of `vmov_cmp` on separate
  supply taps `Vi` and `Vn`). Deck identity `sha256:4cd7d6d05c0bdd676cc0b79ea3240033ea6d687610e9663fcb0a8c8da00c3215`.
- One `.dc Va 0 1.32 0.0005` sweep (2641 points, covering 0..rail at every corner) shared by five instances:
  - `XRA`: `sa` swept, `sb` held at the corner's own rail (`v(vdd)`), single-input A transfer to `STILL` (`yr`).
  - `XRB`: `sb` swept, `sa` held at the corner's own rail (`v(vdd)`), single-input B transfer to `STILL` (`ys`).
  - `XRC`: both `sa` and `sb` swept together — the in-circuit quiet condition — exposing the first-stage `inv_lv` output
    `san_c` and the restored `STILL` (`yi`) on separate supply taps `Vi` (both `inv_lv`) and `Vn` (the 2-input NOR).
  - `XIV`: `inv_lv` alone, input swept (`yiv`).
  - `XNC2 -> XI`: the #230 `nand2_lv -> inv_lv` chain with both inputs swept together (`yi_old`), kept as an in-deck baseline
    control.
- Switching thresholds are the swept input where each output crosses 50 % of the corner's own rail (`v(half) = 0.5*v(vdd)`);
  `y01` and `y99` (1 % and 99 % of `v(vdd)`) bound the restored-`STILL` transition.
- Quiet flag levels are read from the companion DC sweep [`../20261205T155120Z-dcprobe/vmov_dc.envelope.json`](../20261205T155120Z-dcprobe/vmov_dc.envelope.json)
  (batch job `klt-sim-3d02de1ff121`, ngspice 47, typical devices, no mismatch): `sa_min_085` (identical to `sa_min_all` over
  0–1.32 V) and `sa_0600`. The `*_min_<corner>` and `i*_0600_<corner>` cards evaluate the chain on the 0.5 mV grid at each
  corner's own level (0.7730 / 0.6810 / 0.8760 V and 0.7930 / 0.7055 / 0.8950 V).
- Reduced-set corners tt (`mos_tt` / 1.200 V / 27 °C), ss (`mos_ss` / 1.080 V / 125 °C) and ff (`mos_ff` / 1.320 V / −40 °C),
  typical devices for each corner with local mismatch disabled. Submitted `--backend batch --wait-for-capacity 600` from
  client klt 0.9.2 (`uvx`) to fleet runner klt 0.9.0; batch job `klt-sim-bbf998eb7e2c` (`m6i.4xlarge` spot, 13 s),
  **ngspice 47**, all three units `pass`, zero diagnostics.

## Result (simulated, typical devices, no mismatch, ngspice 47)

| quantity | tt (`mos_tt`, 1.200 V, 27 °C) | ss (`mos_ss`, 1.080 V, 125 °C) | ff (`mos_ff`, 1.320 V, −40 °C) |
|---|---|---|---|
| `V_trip` of restored `STILL`, `sa` swept, `sb` at rail (`vtrip_a1`) | 0.6217 V (51.8 %) | 0.5608 V (51.9 %) | 0.6864 V (52.0 %) |
| `V_trip` of restored `STILL`, `sb` swept, `sa` at rail (`vtrip_a2`) | 0.6222 V (51.8 %) | 0.5611 V (52.0 %) | 0.6872 V (52.1 %) |
| **`V_trip` of restored `STILL`, both flags together (`vtrip_path_cm`)** | **0.6260 V (52.2 %)** | **0.5647 V (52.3 %)** | **0.6918 V (52.4 %)** |
| first-stage `inv_lv` 50 % trip (`vtrip_san_cm` = `vtrip_inv`) | 0.6225 V (51.9 %) | 0.5615 V (52.0 %) | 0.6876 V (52.1 %) |
| first-stage `inv_lv` classical `Vin = Vout` (`vm_inv`) | 0.6213 V | 0.5603 V | 0.6861 V |
| in-deck #230 control (`nand2_lv -> inv_lv` common-mode, `vtrip_old_path_cm`) | 0.6554 V (54.6 %) | 0.5892 V (54.6 %) | 0.7311 V (55.4 %) |
| input where restored `STILL` rises 1 % → 99 % of rail, `sa` swept / both together | 0.6147 → 0.6313 / 0.6191 → 0.6340 V | 0.5545 → 0.5694 / 0.5583 → 0.5722 V | 0.6769 → 0.6990 / 0.6826 → 0.7021 V |
| flag minimum `sa_min_085` (= `sa_min_all`, [`20261205T155120Z-dcprobe`](../20261205T155120Z-dcprobe/record.md)) | 0.7731 V (64.4 %) | 0.6809 V (63.0 %) | 0.8762 V (66.4 %) |
| **margin to restored-`STILL` flip, both together: `sa_min_085 − vtrip_path_cm`** | **+147.2 mV (12.3 % of rail)** | **+116.2 mV (10.8 % of rail)** | **+184.3 mV (14.0 % of rail)** |
| margin to first-stage `inv_lv` 50 % point: `sa_min_085 − vtrip_san_cm` | +150.6 mV (12.6 % of rail) | +119.3 mV (11.1 % of rail) | +188.6 mV (14.3 % of rail) |
| baseline #230 margin to restored-`STILL` flip (`20261205T150157Z-nand2trip`) | +51.1 mV (4.3 % of rail) | +11.8 mV (1.1 % of rail) | +61.5 mV (4.7 % of rail) |
| margin, both together, at 0.600 V smoke bias (`sa_0600` = 0.7928 / 0.7053 / 0.8948 V) | +166.9 mV (13.9 %) | +140.6 mV (13.0 %) | +203.0 mV (15.4 %) |
| first-stage `inv_lv` output `sa_n` with both inputs at `sa_min_085` | 8.2 mV | 9.8 mV | 10.7 mV |
| restored `STILL` with both inputs at `sa_min_085` | 1.2000 V (rail) | 1.0800 V (rail) | 1.3200 V (rail) |
| supply current of both `inv_lv` buffers combined (`Vi`) at `sa_0600` | 2.6 µA | 1.5 µA | 6.5 µA |
| supply current of 2-input NOR stage (`Vn`) at `sa_0600` | 0.13 nA | 0.42 nA | 0.21 nA |

- **The ss quiet margin at the low-VCTRL flag minimum rises from 11.8 mV (1.1 % of rail) to 116.2 mV (10.8 % of rail)**
  against the restored-`STILL` 50 % point (119.3 mV = 11.1 % against the first-stage `inv_lv` 50 % point), exceeding issue
  #340's 4.3 % / 51.1 mV criterion by more than 2.2×. At tt and ff the margins rise from 51.1 / 61.5 mV to 147.2 / 184.3 mV
  (12.3 % / 14.0 % of rail).
- **Both mechanisms contribute.** Widening `MQPxR`/`MQPxS` from 2 µm / 1 µm to 4 µm / 1 µm lifts the replica diode `ra` out
  of low-VCTRL compression (`ra` at VCTRL = 0.05 V rises to 0.385 / 0.334 / 0.458 V) and raises `sa_min_085` by +66.7 /
  +79.9 / +83.6 mV across tt / ss / ff. Buffering each flag through its own `inv_lv` before combining in the 2-input NOR
  removes the series-NMOS common-mode penalty of `nand2_lv`: the common-mode trip sits within 3.9–5.4 mV of the single-input
  trip (52.2–52.4 % vs 51.8–52.1 % of rail), lowering the common-mode `STILL` flip by −29.4 / −24.6 / −39.3 mV relative to
  the #230 `nand2_lv -> inv_lv` chain (reproduced in-deck at 0.6554 / 0.5892 / 0.7311 V).
- **Clean restoration and lower static gate current.** With two CMOS stages of gain, the 1 %–99 % transition of `STILL` is
  13.9–19.6 mV wide; at `sa_min_085`, `sa_n` is already at 8.2 / 9.8 / 10.7 mV (against 308.7 mV on `still_n` at ss in #230)
  and `STILL` sits at the exact rail at all three corners. At `sa_0600` both `inv_lv` buffers together draw 2.6 / 1.5 / 6.5 µA
  (less than half of `XSN nand2_lv`'s 6.0 / 2.9 / 17.9 µA in #230) and the NOR stage draws under 0.5 nA.
- **Shared `nand2_lv` is untouched.** The change is confined to `vmov_cmp`, so `dffr_lv`, `srlatch` and `edgedet` are
  unchanged.

## What this does not show

Mismatch and Monte Carlo spread of `sa`/`sb` and of the `inv_lv` trip (#323), other supply, temperature or process points,
step sensitivity at biases other than 0.600 V (#276), and the slow-ramp response (#320).
