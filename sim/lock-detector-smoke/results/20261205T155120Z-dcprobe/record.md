# lock-detector-smoke record (vmov_cmp quiet-input DC sweep, revised interface, issue #340)

**PROBE, not a graded spec result** (`sim/corners.json`: the reduced set is never a recorded result).
Simulated, never measured.

## Question

Does the revised `vmov_cmp` output interface of issue #340 (`MQPxR`/`MQPxS` 4 µm / 1 µm, `MQNxS` 1.73 µm / 0.5 µm, per-flag
`inv_lv` buffers `XISA`/`XISB` feeding a device-level 2-input CMOS NOR) raise the quiet flag minimum `sa_min_085` across
VCTRL 0–0.85 V (and 0–1.32 V) without regressing the settled `STILL = 1` quiet state of the #196 DC probe
(`../20261124T025009Z-dcprobe/`)?

## Method

- Same bench and sweep as #196 (`../20261124T025009Z-dcprobe/`): `XDUT vctrl still vdd 0 vmov_cmp` alone,
  `.dc Vctrl 0 1.32 0.005` (265 points). At DC the low-pass capacitor is open so both OTA inputs follow the settled follower
  output.
- Deck `decks/vmov_dc.spice` = regenerated `design/netlist/lock_detector.spice`
  (`sha256:1ee0e3e6da1f4f9f94c22eff667975d307bca933349aa9bc46d785347508de36`) + the #189/#196 DC probe body; deck identity
  `sha256:3f63dfd8b59dac81d8c1a8711868afbb336748422c0f08384f57ebf922bf829d`.
- Keeps all 28 measurements from the #196 request plus `sa_min_all` / `sb_min_all` over 0–1.32 V, `sa_0050` / `ra_0050` at
  VCTRL = 0.05 V, and the inverted flag nodes `sa_n` / `sb_n`.
- Reduced-set corners tt (`mos_tt` / 1.200 V / 27 °C), ss (`mos_ss` / 1.080 V / 125 °C) and ff (`mos_ff` / 1.320 V / −40 °C)
  with `cornerRES res_typ` and `cornerCAP cap_typ` beside each MOS section; typical devices, local mismatch disabled.
- Submitted `--backend batch --wait-for-capacity 600` from client klt 0.9.2 (`uvx`) to fleet runner klt 0.9.0; batch job
  `klt-sim-3d02de1ff121` (`m6i.4xlarge` spot, 10 s), **ngspice 47**, all three units `pass`, zero diagnostics.

## Result (simulated, typical devices, no mismatch, ngspice 47)

| quantity | tt (`mos_tt`, 1.200 V, 27 °C) | ss (`mos_ss`, 1.080 V, 125 °C) | ff (`mos_ff`, 1.320 V, −40 °C) |
|---|---|---|---|
| `STILL` at 0.585 / 0.600 / 0.615 V | rail (1.2000 V) | rail (1.0800 V) | rail (1.3200 V) |
| `STILL` at 0.05 / 0.30 / 0.85 / 1.00 / 1.315 V | rail at all five | rail (1.0800 V) at all five | rail at all five |
| min / max of `STILL` over 0–1.32 V | 1.2000 / 1.2000 V | 1.0800 / 1.0800 V | 1.3200 / 1.3200 V |
| operating point at 0.600 V: `oa = ob` (`= da`) | 0.5090 V | 0.4721 V | 0.5222 V |
| `sa` / `sb` at 0.600 V | 0.7928 / 0.7931 V | 0.7053 / 0.7054 V | 0.8948 / 0.8953 V |
| **`sa_min_085` / `sb_min_085` (min over [0, 0.85] V, = min over [0, 1.32] V)** | **0.7731 / 0.7733 V (64.4 %)** | **0.6809 / 0.6809 V (63.0 %)** | **0.8762 / 0.8764 V (66.4 %)** |
| #196 `sa_min_085` (`20261124T025009Z-dcprobe`) | 0.7064 V (58.9 %) | 0.6010 V (55.7 %) | 0.7926 V (60.0 %) |
| replica node `ra = rb` at 0.600 V / at 0.05 V | 0.4094 / 0.3849 V | 0.3629 / 0.3339 V | 0.4816 / 0.4580 V |
| inverted flags `sa_n` / `sb_n` at 0.600 V | 5.09 / 5.06 mV | 5.46 / 5.45 mV | 7.36 / 7.28 mV |
| max of `sa_n` / `sb_n` over [0, 0.85] V | 8.14 / 8.12 mV | 9.86 / 9.85 mV | 10.68 / 10.64 mV |
| block supply current at 0.600 V | 224.2 µA | 127.4 µA | 369.1 µA |

- **No regression in the restored quiet state; the ss low-VCTRL droop disappears.** `STILL` sits at the exact rail
  (1.2000 / 1.0800 / 1.3200 V) across the entire 0–1.32 V VCTRL sweep, eliminating the 0.4 mV ss droop (`still_min_all`
  1.0796 V at VCTRL = 0.05 V) recorded in `20261124T025009Z-dcprobe`.
- **Quiet flag minimum rises by 66.7–83.6 mV.** Widening `MQPxR`/`MQPxS` to 4 µm / 1 µm lifts `ra` from 0.229–0.298 V to
  0.363–0.482 V at VCTRL = 0.600 V (and 0.334–0.458 V at VCTRL = 0.05 V), raising `sa_min_085` from 0.7064 / 0.6010 /
  0.7926 V to **0.7731 / 0.6809 / 0.8762 V** (64.4 % / 63.0 % / 66.4 % of rail). Paired with the per-flag `inv_lv` + NOR2
  receive stage ([`../20261205T155120Z-flagtrip/record.md`](../20261205T155120Z-flagtrip/record.md)), the ss quiet margin
  is **+116.2 mV (10.8 % of rail)**.
- **Supply current is essentially unchanged.** At VCTRL = 0.600 V the block draws 224.2 / 127.4 / 369.1 µA against #196's
  217.4 / 122.9 / 363.6 µA (+2.9 % / +3.7 % / +1.5 %; 0.487 mW at ff / 1.32 V / −40 °C).

## What this does not show

Dynamic movement threshold (see [`../20261205T155120Z-stepprobe/record.md`](../20261205T155120Z-stepprobe/record.md)),
mismatch and Monte Carlo spread (#323), other supply or temperature points, step sensitivity at higher VCTRL (#276), or
slow ramps (#320).
