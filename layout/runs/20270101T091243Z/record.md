# layout run record 20270101T091243Z

- repo HEAD: 9ffd6a5b074c2ded46a9210e577a7d25c9f23ba5
- klt: klt 0.8.0 (scripts/klt.sh pin)
- klayout (wiring): 0.30.13 (`uv run --with klayout==0.30.13`)
- item-2 attestation (manifests/evidence/item-2-layout.json): klt 0.10.0,
  `uvx --from klayout-tools==0.10.0 klt signoff --attest 2 --input layout/dll_top/dll_top.gds
  --generator layout/build.sh --regenerated-hash sha256:<dll_top gds below>`; the pinned
  scripts/klt.sh (0.8.0) grades it but cannot generate it (issue #367)
- PDK: ihp-sg13g2 (fetched:0.3.0, sim/pdk.json; root resolved by klt pdk find)

Per-cell evidence: the committed drc_report.json / lvs_report.json
next to each GDS are this run's envelopes; the sha256 below binds
them to the stream that produced them.

loop_filter gds=abd1746d3f90b250d4ee0b00bd51a851cd6d547da4a9c8f86fa4c6398ad14d92 drc=clean lvs=match
cp_bias gds=8fbfb3041ab3240c49dc7f066fe902d43530302da93990d2b21c3b1516568a1a drc=clean lvs=match
cp gds=13ea0f0b262bd6842de587e99c179be439f4e00f03fc060edd49dc1a5a582310 drc=clean lvs=match
inv_lv gds=05fa2fb84555902b46ea85467e5d8bd299200f5163871af9fbb9cf8cd3496758 drc=clean lvs=match
vmov_cmp gds=45a6c4e71b9e07994496c72eec6324da4796d84943c80754fd8f69e137ffe869 drc=clean lvs=match
inv2x_lv gds=2bfde2a5352d2aaded2d7a94d5f17ad4a96b44b4583b81714db01d8b76d84572 drc=clean lvs=match
inv4x_lv gds=5d65d125e9a0f6e769faa51bab18139a4f6d8f6998f6b530ba7426df4e322f45 drc=clean lvs=match
nand2_lv gds=6b52d959db8629e03fb06117e816764fa5ce4c9fa7b2b3d2d0c5dcb022f13a0b drc=clean lvs=match
nand2x_lv gds=b368c83aeafd82354ade6af81a45178b96ffe423e5e89288e9bb46272cf07036 drc=clean lvs=match
nand3_lv gds=69f7295eefb6973d4945b35a0fb6f78b95ccbd99ff522389adfdde60a00000d0 drc=clean lvs=match
edgedet gds=397c5164f85c87a90c3419d569cf3c6a7c6b965efb6cee61bfbbdba356d99a2f drc=clean lvs=match
srlatch gds=d53e52d02683bcfb6dcb11bf20261ad0b0ff29be1caa1e2f834423b3d35eeeeb drc=clean lvs=match
srlatch_buf gds=3746697e9589e6181f4b1ef518eb1f2507d5835c34ac15792c22d09695bc2f33 drc=clean lvs=match
dffr_lv gds=914f61781882c29f7ba3df70ba7db1de0a0c600a28e0269fab1f086214208ccb drc=clean lvs=match
timeout_cnt gds=968b3c6e5ffd6ef2089ef15efde7aac9e5df9a507b05a66ffebdfdc500e1b257 drc=clean lvs=match
refmask gds=5557d11490301d98cd61b20d8c965ec53acad4afe9a1786951d4326b925a5d21 drc=clean lvs=match
win_det gds=34cd206526d1614d7544eb89fa48456f2a4762bead02484be6012f4e89062dbc drc=clean lvs=match
pfd gds=6997663f8c4b693318954b9ee0cad8c77ac4c807ab32da76668dd9ab6e6f7ce3 drc=clean lvs=match
rail_cmp gds=829fd70066960d7e77f8da1678ab8a9f24d0105baa292664e9f1f5d00e92c3e9 drc=clean lvs=match
supervisor gds=72c6e40a1ed0cf8f2366958c02f5dc55f85efa1a17efce9356cf48eaec866973 drc=clean lvs=match
lock_detector gds=df72207b3983bd938588f4794a4a1c911931c107a0009ebb9b5dabdac7767dc9 drc=clean lvs=match
tap_buffer gds=2e94b0ad958417e35bd8a12ecb6e26e95472f97d7c6ff3238733aee330dac95e drc=clean lvs=match
delay_cell gds=1ab9bd1060ac11b973e717f1323ec5a3ce548350ad957f130b1db1373c2ca356 drc=clean lvs=match
delay_line gds=fcb656ecba6755b6e136849bb16861ea8641d22b22244c399a027a9095013ca6 drc=clean lvs=match
vbp_gen gds=f11c3948a590f15f6689b11a2ce7467479bd6d849eb7bdcd8632620f19057b25 drc=clean lvs=match
dll_top gds=74339f50b69f84b13866d67bf505b1bf7045895d1eb66bd1dd6ad720666a8cc4 drc=clean lvs=match

## Gate and implant margins for the start-up clear (#553, PR #559)

`Block.child` copies finished masks. The detector's `mos_endcaps` setting
covered `XMACT` alone. Enabling it in `inv_lv` and `edgedet` extends the
full gate stripe at least 0.18 µm past both ends of Activ and encloses
each PFET channel in pSD by at least 0.30 µm.

The [geometry regression](../../tests/test_lock_detector.py) checks the
15 start-up gates and seven PFETs in the detector GDS. It failed both
rules in both imported cells on `d6e9b37d` and passes here. Comparing
the six changed streams with that revision, only GatPoly (5/0) and pSD
(14/0) gained area. Cell bounds and Activ/GatPoly intersections stayed
identical. The PFD and supervisor also use these leaves.

### Native IHP DRC

The [first run](../20270101T084155Z/record.md) used deep mode. Its counts
did not expose repeated errors in shared cells. With KLayout 0.30.12 and
IHP v0.3.0, count the items in each combined `*_full.lyrdb` report. Run
from the repository root with density checks disabled.

```sh
for mode in flat deep; do
    cells="lock_detector dll_top"
    if [ "$mode" = flat ]; then cells="$cells inv_lv edgedet pfd supervisor"; fi
    for cell in $cells; do
        uv run --with klayout==0.30.13 python3 \
            "$PDK_ROOT/ihp-sg13g2/libs.tech/klayout/tech/drc/run_drc.py" \
            --path "layout/$cell/$cell.gds" --no_density --run_mode "$mode"
    done
done
```

| Cell | Mode | Base `657f9f12` | Reviewed `d6e9b37d` | This run |
| --- | --- | ---: | ---: | ---: |
| `inv_lv` | flat | 6 | 6 | 0 |
| `edgedet` | flat | 36 | 36 | 0 |
| `pfd` | flat | 174 | 174 | 102 |
| `supervisor` | flat | 2,092 | 2,092 | 2,026 |
| `lock_detector` | flat | 1,368 | 1,410 | 1,284 |
| `dll_top` | flat | 4,520 | 4,562 | 4,298 |
| `lock_detector` | deep | 238 | 238 | 196 |
| `dll_top` | deep | 2,914 | 2,914 | 2,758 |

In flat mode the reviewed stream added six markers at `XACT` and 36 at
`XEDGE`, 14 each for `Act.c`, `Gat.c` and `pSD.i`. Both standalone leaves
now have zero flat markers. The 264 removed from the reviewed DLL break
down into 126 in the detector, 72 in the PFD and 66 in the supervisor.
All three blocks and the DLL still fail the native deck. Every remaining
marker matches one on the base by cell, rule, multiplicity and geometry,
allowing for the 47.32 µm shift of the counter and later cells in the
flat comparison.

### Verification

`layout/build.sh --record` reproduced all 26 streams byte for byte.
All passed curated DRC and LVS. Both schematic exports match `657f9f12`.
LVS matched 518 devices and six named pins in the detector and 1,280
devices and 15 named pins in the DLL. Each report carries
[seven warnings](../../README.md#dll_top-assembly-issue-367).
In both comparisons, independent edits to either sampler clear, the
`XEDGE` input, `XMACT` width, `XRIDLE` length or `XCIDLE` width each
failed LVS. The three dimension changes each raised `device.property`.

[Supply ERC](../../erc/dll_top_erc_report.json) found one island per rail
and zero findings. LVS paired VDD and VSS by name. Two
[extractions](../../dll_top/extract/README.md) gave identical SPICE
with all 15 ports in schematic order. The [dummy pad comparison](../20270101T084155Z/record.md#start-up-clear-553)
again gave an empty XOR between the 270 unconnected Metal1 boxes and
the 371.196 µm² of pads on the 90 dummy devices.
`scripts/check-signoff.sh` reproduced six of 11 T1 items met, including
2, 3, 4 and 11 on this GDS. Lock and phase performance remain unverified.
