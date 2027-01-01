# layout run record 20270101T131528Z

- repo HEAD: 717b73f508df1d277a6a0f51a755c9d1fb03f4eb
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
vmov_cmp gds=ce454d866b0f808b433c7390d4e220269cb1672fb02dcee024f094bccd767793 drc=clean lvs=match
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
lock_detector gds=05f66a08a01ccd6f54cab16cb8a24bbbc1976a93ba9557f8b700aa8c64500c8d drc=clean lvs=match
tap_buffer gds=2e94b0ad958417e35bd8a12ecb6e26e95472f97d7c6ff3238733aee330dac95e drc=clean lvs=match
delay_cell gds=1ab9bd1060ac11b973e717f1323ec5a3ce548350ad957f130b1db1373c2ca356 drc=clean lvs=match
delay_line gds=fcb656ecba6755b6e136849bb16861ea8641d22b22244c399a027a9095013ca6 drc=clean lvs=match
vbp_gen gds=f11c3948a590f15f6689b11a2ce7467479bd6d849eb7bdcd8632620f19057b25 drc=clean lvs=match
dll_top gds=27399862ed87933d7f7718a395005c464486f51c3ee0c12b46c1d11e2ca1dda8 drc=clean lvs=match

## Movement sensor redraw (#562)

`layout/build.sh --record` ran on `717b73f5` and reproduced all 26 GDS
streams and all 10 flat LVS references byte for byte. `vmov_cmp`,
`lock_detector` and `dll_top` are new in that commit; the other 23 streams
are those of the [previous record](../20270101T091243Z/record.md). The 52
committed DRC and LVS envelopes did not change when this run rewrote them.

`vmov_cmp` draws the sensor of
[decision 0035](../../../spec/decisions/0035-vmov-cmp-bias-flat-threshold.md)
as merged by #563: a cascode on each follower sink (`MCA`, `MCB`), a
cascoded bias reference leg (`MBC`, `RC`), a replica stage on each reader
(`MXPA`/`MXNA`, `MXPB`/`MXNB`) in place of the two flag inverters, and `RS`
at 6 × 10.2 µm. `vmov_cmp/lvs_reference.spice` equals the output of
`python3 -I layout/flatref.py vmov_cmp design/netlist/lock_detector.spice`.

| Cell | Previous size (µm) | This run (µm) |
| --- | ---: | ---: |
| `vmov_cmp` | 313.35 × 38.52 | 346.49 × 38.52 |
| `lock_detector` | 920.45 × 44.52 | 953.59 × 44.44 |
| `dll_top` | 2,496.16 × 163.24 | 2,529.30 × 163.24 |

The sensor keeps its height because three nets of the half's bottom band
and three gate pads of its top band share a Metal2 row over disjoint spans
([layout notes](../../README.md#movement-sensor-redraw-562)). The detector
is 0.08 µm lower because the sensor's MiM plate no longer reaches below the
block's VSS rail, and `XLOCK` sits 0.08 µm lower in the DLL for that reason.

### LVS

klt 0.8.0 (`scripts/klt.sh`) resolved KLayout 0.30.14. All three curated DRC
runs had zero violations and all three LVS runs zero errors, with `rppd`
L and W and `cap_cmim` A and P compared and every pin anchored by name.
`../../scripts/klt.sh lvs --check lvs_report.json` and
`../../scripts/klt.sh drc --check drc_report.json` pass in each cell directory.

| Cell | GDS SHA-256 | Reference SHA-256 | Matched devices | Nets | Anchored pins | Warnings |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| `vmov_cmp` | `ce454d866b0f808b433c7390d4e220269cb1672fb02dcee024f094bccd767793` | `a8a529e76a3a2ee065b1d24d996956977ea75501c94b9cba57b8bfad53b5525e` (`lvs_reference.spice`) | 61 | 46 | 4 | 6 |
| `lock_detector` | `05f66a08a01ccd6f54cab16cb8a24bbbc1976a93ba9557f8b700aa8c64500c8d` | `c1ad68d5953903b20fda0420dc20ef8ce7f1cee137d36af8633785e18936416c` | 522 | 278 | 6 | 7 |
| `dll_top` | `27399862ed87933d7f7718a395005c464486f51c3ee0c12b46c1d11e2ca1dda8` | `8293deb33589149920461bd53df69cf2636390ede0e62dc22fc9624fd72374c2` | 1,284 | 683 | 15 | 7 |

The warnings are the ones the [layout README](../../README.md#dll_top-assembly-issue-367)
lists: five passive-parameter disclosures, the pin anchoring and, for the
two flattened references, `topology.flattened`.

As negative controls, each edit below was made alone in a scratch copy of
each of the three references and compared with the committed stream. All 33
comparisons reported `mismatch` with the same error count at every level,
and the three unedited copies matched.

| Edit to the reference | LVS errors | Category that carries the edit |
| --- | ---: | --- |
| `XRS1` length 10.2 → 8.6 µm | 4 | `device.property` |
| `XRC` length 15 → 14 µm | 4 | `device.property` |
| `XRC` width 0.5 → 0.6 µm | 4 | `device.property` |
| `XMCB` length 0.5 → 1 µm | 9 | `device.property` |
| `XMXPA` width 4 → 2 µm | 8 | `device.property` |
| `XMCA` gate `nc` → `nbias` | 5 | `device.unmatched` |
| `XMBC` gate `nc` → `nbias` | 5 | `device.unmatched` |
| `XMKP2` drain `nc` → `nbias` | 3 | `device.unmatched` |
| `XMXNA` gate `da` → `oa` | 17 | `device.unmatched` |
| `XMXPB` gate `sb` → `rb` | 7 | `device.unmatched` |
| `XMNORN2` gate `sb_n` → `sb` | 4 | `device.unmatched` |

### Native IHP DRC

IHP v0.3.0 runner, KLayout 0.30.12, density checks disabled, items counted
in each combined `*_full.lyrdb`. Run from the repository root.

```sh
for mode in flat deep; do
    for cell in vmov_cmp lock_detector dll_top; do
        uv run --with klayout==0.30.13 python3 \
            "$PDK_ROOT/ihp-sg13g2/libs.tech/klayout/tech/drc/run_drc.py" \
            --path "layout/$cell/$cell.gds" --no_density --run_mode "$mode"
    done
done
```

| Cell | Mode | Base `b275b2a5` | This run |
| --- | --- | ---: | ---: |
| `vmov_cmp` | flat | 0 | 0 |
| `vmov_cmp` | deep | 0 | 0 |
| `lock_detector` | flat | 1,284 | 1,284 |
| `lock_detector` | deep | 196 | 196 |
| `dll_top` | flat | 4,298 | 4,298 |
| `dll_top` | deep | 2,758 | 2,758 |

The first build of the redrawn sensor had 9 `LU.b` markers, three in each
half and three in `vm_bias_c`: the two cascode rows lay more than 20 µm from
a p+ substrate tap. Each row now has its own tap. The curated deck does not
model the `LU` rules, so `tests/test_vmov_cmp_mos.py` holds the tap reach,
and fails on a build without the two taps.

Every marker that remains matches one on the base by cell, rule and
geometry: all 1,284 and 196 in the detector, all 2,758 in the deep DLL run,
and in the flat DLL run 3,014 exactly and the 1,284 of `XLOCK` after its
0.08 µm move. None lies in the sensor. The detector and the DLL still fail
the native deck. The clean results above use the curated deck.

### Verification

[Supply ERC](../../erc/dll_top_erc_report.json) found one VDD island, one
VSS island and zero findings on this GDS, and `klt erc --check` accepts the
report. The findings-only command returns 4 because it omits antenna
grading. Top-level LVS pairs VDD and VSS by name.

```sh
scripts/klt.sh erc layout/dll_top/dll_top.gds layout/erc-supply-spec.json \
    --findings-only --omit-antenna-tables --format json > layout/erc/dll_top_erc_report.json
```

Three [extractions](../../dll_top/extract/README.md) of this GDS with klt
`0.10.19.dev53+gd9d4b096a466` gave identical SPICE (SHA-256
`256cc3f94200a75e58f9d77b2cc1be1cfe6700a01085ea2eb528457d089eea70`) with all
15 ports in schematic order, 1,284 devices and 683 nets. The extractor
dropped 96 marked dummy MOS devices, six more than before: two beside each
new cascode. Its 288 unconnected Metal1 boxes and the 412.5744 µm² of pads
on those dummies have an empty XOR, using the selection of the
[first start-up record](../20270101T084155Z/record.md#start-up-clear-553).

`manifests/evidence/item-2-layout.json` attests this GDS (klt 0.10.0, the
command in the header). `scripts/check-signoff.sh --write` regenerated the
signoff record and `scripts/check-signoff.sh` reports it fresh: 6 of 11 T1
items met, with items 2, 3, 4 and 11 on this GDS hash.

No simulation on this stream or its extraction is recorded. The redraw is
checked by DRC, LVS and ERC only: the sensor's threshold, its matching and
its noise on the drawn layout are not established, and lock and phase
performance remain unverified.
