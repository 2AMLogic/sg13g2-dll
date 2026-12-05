# lock-detector-smoke record (nand2_lv switching threshold, the sa/sb margin, issue #230)

**PROBE, not a graded spec result** (`sim/corners.json`: the reduced set is never a recorded result).
Simulated, never measured.

## Question

Decision [0019](../../../../spec/decisions/0019-vmov-cmp-replica-threshold.md) reads the stillness flags `sa`/`sb` of `vmov_cmp`
with `XSN nand2_lv` and `XSI inv_lv` as `STILL = sa AND sb`. The flags are analog mid-rail levels, not restored logic
levels (minimum 0.706 / 0.601 / 0.793 V at tt / ss / ff in `../20261124T025009Z-dcprobe/`). At rest both must be read as
high, so that `still_n` is low and `STILL` sits at the rail. At what input level does the gate switch, and how far above that
level does the flag rest? Issue #230 suspected a trip above VDD/2 from the series NMOS stack, tightest at ss.

## Method

- Deck `decks/nand2trip.spice` = the committed `design/netlist/lock_detector.spice` (current at `b0f5060`: `design/netlist.sh
  --check` passes; `nand2_lv` and `inv_lv` are used verbatim) + the probe body. Deck identity
  `sha256:64e10174a5ae732fc6726a33e325efeb05d2e1143c2a887dbd64b418bbf4cf4e`.
- One `.dc Va 0 1.32 0.0005` sweep (2641 points; it covers 0..rail at every corner) shared by five instances:
  - `XNR`: `nand2_lv` alone, A1 swept, A2 at the corner's own rail (`v(vdd)`). The single-input transfer the issue asked for.
  - `XNS`: the pins swapped (A2 swept, A1 at the rail). The two stack positions differ by the body effect on the lower device.
  - `XNC`: `nand2_lv` alone, both inputs swept together. This is the connection the gate sees: `sa` and `sb` rest at one level
    and move together with VCTRL.
  - `XNC2 -> XI`: the same common-mode `nand2_lv` into the `inv_lv` that restores `STILL` in `vmov_cmp` (`XSN -> XSI`), each on
    its own supply tap (`Vn`, `Vi`).
  - `XIV`: `inv_lv` alone, input swept, for comparison with the trip the old inverter readers presented.
- The trip is the swept input at which the output crosses 50 % of the corner's own rail. The deck's `half` / `y99` / `y01`
  reference nodes follow `v(vdd)`, so the [request's](requests/nand2trip.request.json) `WHEN` cards carry no per-corner literal
  and the one request grades every corner. The first crossing is taken (falling for the NAND outputs, rising for the restored
  output). The 99 % and 1 % levels bound the transition; Vin = Vout is the classical switching threshold.
- Flag levels are read from the #196 envelope `../20261124T025009Z-dcprobe/vmov_dc.envelope.json`: the minimum of `sa` and
  `sb` over VCTRL 0..0.85 V (`sa_min_085`, `sb_min_085`) and their value at 0.600 V (`sa_0600`). The margins below are
  arithmetic on the two envelopes. The `*_min_<corner>*` and `i*_0600_<corner>*` cards evaluate the chain with both inputs at
  that corner's flag level, on the 0.5 mV sweep grid; each is meant for its own corner.
- Corners tt 1.2 V 27 °C, ss 1.08 V 125 °C, ff 1.32 V −40 °C, MOS sections only (neither cell has a passive device); typical
  devices, no mismatch. Submitted `--backend batch --wait-for-capacity 600` from client klt 0.9.2 (released pin via `uvx`: the
  worker's default klt 0.10.1 is one minor release ahead of the fleet runner, whose gate requires an equal major.minor).
  Batch job `klt-sim-2d869579b99a`: done, exit 0, 10 s on an m6i.4xlarge spot instance; fleet runner klt 0.9.0
  (`runner_compatibility: match`); ngspice 47 with the client's engine build and staged PDK inputs (`match`); all three units
  `pass`, no diagnostics.
- Before submission the same deck was run at tt only on this host (`--backend local`, scratch directory, not evidence): its
  values equal the batch tt unit's. A local tt-only run of the three standalone instances with the `crossings` measurement
  form counted one crossing of each level and gave the same inputs to within 1 µV.

## Result

| quantity | tt (1.200 V) | ss (1.080 V) | ff (1.320 V) |
|---|---|---|---|
| `V_trip`, A1 swept, A2 at the rail (50 % of rail) | 0.5880 V (49.0 %) | 0.5277 V (48.9 %) | 0.6510 V (49.3 %) |
| `V_trip`, A2 swept, A1 at the rail | 0.5846 V (48.7 %) | 0.5268 V (48.8 %) | 0.6421 V (48.6 %) |
| `V_trip`, both inputs together | 0.6564 V (54.7 %) | 0.5902 V (54.6 %) | 0.7324 V (55.5 %) |
| input at which the restored `STILL` (`nand2_lv` + `inv_lv`, both inputs together) crosses 50 % | 0.6554 V (54.6 %) | 0.5892 V (54.6 %) | 0.7311 V (55.4 %) |
| `inv_lv` trip | 0.6225 V (51.9 %) | 0.5615 V (52.0 %) | 0.6876 V (52.1 %) |
| Vin = Vout, A1 swept / both inputs together | 0.5887 / 0.6540 V | 0.5285 / 0.5881 V | 0.6515 / 0.7292 V |
| input where the NAND output is 99 % → 1 % of rail, A1 swept / both together | 0.4375 → 0.7307 / 0.5314 → 0.7826 V | 0.3985 → 0.6503 / 0.4868 → 0.7012 V | 0.4592 → 0.8424 / 0.5629 → 0.8974 V |
| flag minimum `sa_min_085` (#196) | 0.7064 V (58.9 %) | 0.6010 V (55.7 %) | 0.7926 V (60.0 %) |
| **margin, both inputs together: `sa_min − V_trip`** | **+50.0 mV (4.2 % of rail)** | **+10.8 mV (1.0 %)** | **+60.2 mV (4.6 %)** |
| margin to the restored-`STILL` flip | +51.1 mV (4.3 %) | +11.8 mV (1.1 %) | +61.5 mV (4.7 %) |
| margin, one input at the rail: `sa_min − V_trip` | +118.4 mV (9.9 %) | +73.3 mV (6.8 %) | +141.6 mV (10.7 %) |
| margin, both inputs together, at the 0.600 V smoke bias (`sa_0600` = 0.7465 / 0.6657 / 0.8245 V) | +90.1 mV | +75.5 mV | +92.1 mV |
| NAND output with both inputs at `sa_min` | 0.0693 V | 0.3087 V | 0.0914 V |
| restored `STILL` with both inputs at `sa_min` | 1.2000 V | 1.07959 V (rail − 0.41 mV) | 1.3200 V |
| NAND supply current with both inputs at `sa_0600` | 6.0 µA | 2.9 µA | 17.9 µA |
| `inv_lv` supply current there | 0.04 nA | 0.13 nA | 0.05 nA |

- **The margin is positive at all three corners for typical devices, and thin at ss in the connection the gate actually
  sees.** With both flags at one level, 10.8 mV (1.0 % of the rail) separates the ss flag minimum from the trip; the restored
  `STILL` flips 11.8 mV below it. tt and ff leave 50.0 and 60.2 mV (4.2 % and 4.6 % of the rail).
- **The suspected cause is refuted as stated.** With the other input at the rail the trip is at 49 % of the rail at every
  corner, 9–12 mV **below** VDD/2 and 34–37 mV below the `inv_lv` trip. Evaluated on that transfer, as the issue proposed, the
  ss margin would read 73.3 mV.
- **ss is the tightest point, for a different reason.** With both flags at one level both PMOS devices conduct and the
  NMOS stack has two partly-on devices instead of one, so the output needs a higher input to fall: the common-mode trip is
  54.6–55.5 % of the rail, 62–81 mV above the single-input trip and above the `inv_lv` trip. The common-mode trip is nearly
  the same fraction of the rail at the three corners; what makes ss tight is its flag minimum, 55.7 % of the rail against
  58.9 % and 60.0 %.
- The thin point is at the bottom of the VCTRL range: in the #196 sweep the restored `STILL` droops most at VCTRL = 0.05 V
  (1.07962 V), the droop growing as the flag nears the trip, and this chain, fed the ss flag minimum, gives 1.07959 V against
  `still_min_all` 1.0796 V in situ. At the 0.600 V smoke bias the ss margin is 75.5 mV.
- The gate does not deliver a restored low at the flag minimum: its output is 0.069 / 0.309 / 0.091 V there, inside the
  99 %–1 % transition (`sa_min` minus the 1 % input is −24 / −49 / −50 mV with one input at the rail and −76 / −100 /
  −105 mV with both together). `XSI inv_lv` restores the level. The two trip definitions agree within 3.3 mV, and the
  restored output flips within 1.3 mV of the NAND's own 50 % point.
- For scale only, not a result: 10.8 mV equals the one-device threshold-mismatch sigma of a 1 × 0.13 µm LV NMOS
  (3.9 mV·µm / √(WL), the coefficient decision 0019 cites), before the flag level's own spread, which #323 measures.
- Supply current: at the 0.600 V flag level the gate draws 6.0 / 2.9 / 17.9 µA and the inverter under 0.2 nA, i.e.
  6.7 % / 5.0 % / 10.5 % of the rise in block supply current from the #189 sensor to this one (89.0 / 58.4 / 169.8 µA).
  The issue's suspicion that part of that rise sits in this gate holds, as a minor share.

## What this does not show

Mismatch and Monte Carlo spread of the flag level or of the trip (#323), other supply, temperature or process points, and
where the flag minimum lies in VCTRL beyond the #196 sweep's recorded points. The trip of one flag moving while the other
rests, which is how a movement reaches the gate, is expected to lie between the rail-tied and common-mode values and was not
measured; the movement threshold itself is #276's. Everything here is a settled DC transfer: it says nothing about a step.
