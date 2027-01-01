# layout run record 20270101T035854Z

- repo HEAD: 4a90aba53c2139dd6b4dbe6662454ea5a87c4616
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
vmov_cmp gds=2e678135531ebc799a591025213a56e915aa4a16332017c26fb5dcc080e6664c drc=clean lvs=match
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
win_det gds=e99d2fc08e62f105329425f9bdbf0f1e62a729f8b1130560b1c9bc7729b03057 drc=clean lvs=match
pfd gds=f34e49f9b2b962b2749cf5345173e38e2043a5fd84f456e8a1c1e8bb900a9265 drc=clean lvs=match
rail_cmp gds=829fd70066960d7e77f8da1678ab8a9f24d0105baa292664e9f1f5d00e92c3e9 drc=clean lvs=match
supervisor gds=796e6998849d8829cde92e823a86b7bb08a453f52d8883999c5fa9659890cf13 drc=clean lvs=match
lock_detector gds=7961246e36ca8d1bab7d4a14c044dbe979aba1565dd9638288f5df0550d03542 drc=clean lvs=match
tap_buffer gds=2e94b0ad958417e35bd8a12ecb6e26e95472f97d7c6ff3238733aee330dac95e drc=clean lvs=match
delay_cell gds=1ab9bd1060ac11b973e717f1323ec5a3ce548350ad957f130b1db1373c2ca356 drc=clean lvs=match
delay_line gds=fcb656ecba6755b6e136849bb16861ea8641d22b22244c399a027a9095013ca6 drc=clean lvs=match
vbp_gen gds=f11c3948a590f15f6689b11a2ce7467479bd6d849eb7bdcd8632620f19057b25 drc=clean lvs=match
dll_top gds=a00b05e452185a9e58b1952155f28d1ec5c832d8b1d5d2a3a9d4e3bfb509043d drc=clean lvs=match

## Movement sensor resistor checks (PR #548)

The sensor uses the SG13G2 `res_array` generator from `klayout-tools==0.10.9`
for the threshold, bias and low-pass resistors. The check used IHP-Open-PDK
v0.3.0 and KLayout 0.30.12. After `layout/build.sh` generates the parts,
run the native deck for each stream. For example:

```sh
uv run --with klayout==0.30.13 python3 \
    "$PDK_ROOT/ihp-sg13g2/libs.tech/klayout/tech/drc/run_drc.py" \
    --path layout/vmov_cmp/parts/vm_threshold.gds --no_density
```

| Stream under `layout/vmov_cmp/` | `pSD.n` | `Rppd.b` | `Sal.c` | `Sal.e` | Total markers |
| --- | ---: | ---: | ---: | ---: | ---: |
| `parts/vm_threshold.gds` | 8 → 0 | 8 → 0 | 4 → 0 | 4 → 0 | 24 → 0 |
| `parts/vm_rk.gds` | 24 → 0 | 24 → 0 | 12 → 0 | 12 → 0 | 72 → 0 |
| `parts/vm_rs.gds` | 24 → 0 | 24 → 0 | 12 → 0 | 12 → 0 | 72 → 0 |
| `parts/vm_res.gds` | 20 → 0 | 20 → 0 | 10 → 0 | 10 → 0 | 60 → 0 |
| `vmov_cmp.gds` | 84 → 0 | 84 → 0 | 42 → 0 | 42 → 0 | 564 → 312 |

The baseline is the reviewed head `0668fc25d385dfc954d144617364bfc899d4ba2d`.
The 312 remaining native markers in the assembly match the baseline counts
of 67 `Act.c`, 185 `Gat.c` and 60 `pSD.i`. The curated DRC result is `clean`.

The geometry regression covers all 21 resistors. Its mask check fails on
all 21 resistors in the baseline stream. LVS matches with `rppd` L/W and
`cap_cmim` A/P enabled. Separately changing `XRTA` length to 5 µm, `XRK1`
width to 0.7 µm or `XCL` to 20 × 20 µm in the reference produces a
`device.property` error each time.

Top-level supply ERC finds one island per rail and zero findings. Two
extractions with the recorded extractor produce byte-identical SPICE
(sha256 `d2d7ba5ddd649a6ba96d8751bc5234d2e6fdb00c2526089f9f7a44aa3fabb6aa`)
with all 15 ports in schematic order. `scripts/check-signoff.sh` passes and
6 of 11 T1 items grade `met`. Lock and phase performance remain unverified
on this extraction.
