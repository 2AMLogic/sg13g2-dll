# layout run record 20270101T084155Z

- repo HEAD: 9acc5616adcabbfaa4fcb880f9a6410eb0f248f8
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
inv_lv gds=c270c508213b8a86fc7eaaacea1f3c620e65a2f22f64efe5fecafcef15187354 drc=clean lvs=match
vmov_cmp gds=45a6c4e71b9e07994496c72eec6324da4796d84943c80754fd8f69e137ffe869 drc=clean lvs=match
inv2x_lv gds=2bfde2a5352d2aaded2d7a94d5f17ad4a96b44b4583b81714db01d8b76d84572 drc=clean lvs=match
inv4x_lv gds=5d65d125e9a0f6e769faa51bab18139a4f6d8f6998f6b530ba7426df4e322f45 drc=clean lvs=match
nand2_lv gds=6b52d959db8629e03fb06117e816764fa5ce4c9fa7b2b3d2d0c5dcb022f13a0b drc=clean lvs=match
nand2x_lv gds=b368c83aeafd82354ade6af81a45178b96ffe423e5e89288e9bb46272cf07036 drc=clean lvs=match
nand3_lv gds=69f7295eefb6973d4945b35a0fb6f78b95ccbd99ff522389adfdde60a00000d0 drc=clean lvs=match
edgedet gds=f21a24349570f06f13d3f889b1c9ef2a09b3b37f58dd575132b7a3aab2bc83cf drc=clean lvs=match
srlatch gds=d53e52d02683bcfb6dcb11bf20261ad0b0ff29be1caa1e2f834423b3d35eeeeb drc=clean lvs=match
srlatch_buf gds=3746697e9589e6181f4b1ef518eb1f2507d5835c34ac15792c22d09695bc2f33 drc=clean lvs=match
dffr_lv gds=914f61781882c29f7ba3df70ba7db1de0a0c600a28e0269fab1f086214208ccb drc=clean lvs=match
timeout_cnt gds=968b3c6e5ffd6ef2089ef15efde7aac9e5df9a507b05a66ffebdfdc500e1b257 drc=clean lvs=match
refmask gds=5557d11490301d98cd61b20d8c965ec53acad4afe9a1786951d4326b925a5d21 drc=clean lvs=match
win_det gds=34cd206526d1614d7544eb89fa48456f2a4762bead02484be6012f4e89062dbc drc=clean lvs=match
pfd gds=f34e49f9b2b962b2749cf5345173e38e2043a5fd84f456e8a1c1e8bb900a9265 drc=clean lvs=match
rail_cmp gds=829fd70066960d7e77f8da1678ab8a9f24d0105baa292664e9f1f5d00e92c3e9 drc=clean lvs=match
supervisor gds=49b4e20bbb71dc3be68b8a28de8e1d0f79d5af1cfb101c7542837bf1cb887dc4 drc=clean lvs=match
lock_detector gds=87835450ac7724644ac02f6d47cda5f7c66b8a51854410492ddd5c5e398fba09 drc=clean lvs=match
tap_buffer gds=2e94b0ad958417e35bd8a12ecb6e26e95472f97d7c6ff3238733aee330dac95e drc=clean lvs=match
delay_cell gds=1ab9bd1060ac11b973e717f1323ec5a3ce548350ad957f130b1db1373c2ca356 drc=clean lvs=match
delay_line gds=fcb656ecba6755b6e136849bb16861ea8641d22b22244c399a027a9095013ca6 drc=clean lvs=match
vbp_gen gds=f11c3948a590f15f6689b11a2ce7467479bd6d849eb7bdcd8632620f19057b25 drc=clean lvs=match
dll_top gds=01214816635e7a44a68c50929d5c8900ad40de2739cdd649042f185d83f3bb55 drc=clean lvs=match

## Start-up clear (#553)

`layout/build.sh --record` reproduced all 26 GDS files byte for byte,
including the unchanged `vmov_cmp`. The new `XEDGE`, `XMACT`, `XRIDLE`,
`XCIDLE` and `XACT` add 17 devices. The [wiring test](../../tests/test_lock_detector.py)
traces `active` to `XS1.CLRB` and VDD to `XS2.CLRB` on the stream.

Both references matched `origin/main` at `657f9f12` before restoring the
citations. With klt 0.8.0 and KLayout 0.30.14 both curated DRC runs had
zero violations and both LVS runs had zero errors. The per-cell
`../../scripts/klt.sh lvs --check lvs_report.json` checks passed.

| Cell | Reference SHA-256 | Matched devices | Nets | Anchored pins |
| --- | --- | ---: | ---: | ---: |
| `lock_detector` | `b9f7fd4234f479f854fdd256ba98db6c6d7cdfce45bfb17e7419896e145f0caa` | 518 | 274 | 6 |
| `dll_top` | `ef90428b3250403eeb4fee3691fbb7e242c1ae4b5dba03b8dfd6bc10be6da0d8` | 1,280 | 679 | 15 |

Each report has [seven warnings](../../README.md#dll_top-assembly-issue-367).
As negative controls, changing only `XS1.CLRB` to VDD or only `XS2.CLRB`
to `active` in a scratch detector reference produced 15 LVS errors apiece.
Changing only `XRIDLE` length from 64 to 63 µm or only `XCIDLE` width from
12 to 11 µm produced a `device.property` mismatch in each comparison.

The [native IHP v0.3.0 check](../20270101T053038Z/record.md) used
KLayout 0.30.12 in deep mode with `--no_density`. It still fails with
238 markers in `lock_detector` and 2,914 in `dll_top`. Compared with
`657f9f12`, all items in each combined `*_full.lyrdb` match by cell, rule,
multiplicity and geometry. See [coverage](../../README.md#lock-detector-coverage)
for the limits of the clean curated results.

Supply ERC found one VDD island, one VSS island and zero findings. The
findings-only command returns 4 because it omits antenna grading.
Top-level LVS matches both supplies by name. To regenerate the ERC report
from the repository root, run

```sh
scripts/klt.sh erc layout/dll_top/dll_top.gds layout/erc-supply-spec.json \
    --findings-only --omit-antenna-tables --format json > layout/erc/dll_top_erc_report.json
```

The [lumped-RC extraction](../../dll_top/extract/README.md) reproduced
byte for byte with all 15 ports in schematic order. The extractor dropped
90 dummy MOS devices and reported 270 unconnected Metal1 shapes. To check
them, I selected contacts (6/0) inside the dummy marker (99/50) or an
Activ island (1/0) touching that marker. The 270 Metal1 pads touching
those contacts cover 371.196 µm². Their XOR with the `dead_metal` boxes
from `klt extract --format json` was empty.

No simulation on this stream is recorded. `scripts/check-signoff.sh`
reproduced 6 of 11 T1 items met, including 2, 3, 4 and 11 on the same
GDS hash.
