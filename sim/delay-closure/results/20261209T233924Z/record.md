# delay-closure record (#357)

Simulated, never measured. Open loop: VBN = VCTRL from an ideal source, VBP from the committed `vbp_gen`, REF 1 GHz 50 % duty 100 ps edges, 20 fF on every tap, delay read at REF's rising edge #3 at VDD/2. Reduced corner set only (spec/decisions/0001): a diagnostic, not a recorded spec result.

Device area of the delay line (9 cells + 9 tap buffers, sum W x L, schematic estimate, not layout):

| candidate | cell edits | area (um^2) |
|---|---|---|
| base_0020 | `{}` | 30.71 |
| st10_tapL | `{"delay_cell": {"XMPH1": "10u", "XMPH2": "10u", "XMNT1": "5u", "XMNT2": "5u"}, "tap_buffer": {"XMP1": "0.3u", "XMN1": "0.15u", "XMP2": "1.5u", "XMN2": "0.75u"}}` | 41.77 |
| core0p5x_st10_tapL | `{"delay_cell": {"XMP1": "0.5u", "XMP2": "0.5u", "XMN1": "0.25u", "XMN2": "0.25u", "XMPH1": "10u", "XMPH2": "10u", "XMNT1": "5u", "XMNT2": "5u"}, "tap_buffer": {"XMP1": "0.3u", "XMN1": "0.15u", "XMP2": "1.5u", "XMN2": "0.75u"}}` | 40.01 |
| core0p3x_st10_tapXL | `{"delay_cell": {"XMP1": "0.3u", "XMP2": "0.3u", "XMN1": "0.15u", "XMN2": "0.15u", "XMPH1": "10u", "XMPH2": "10u", "XMNT1": "5u", "XMNT2": "5u"}, "tap_buffer": {"XMP1": "0.3u", "XMN1": "0.15u", "XMP2": "0.8u", "XMN2": "0.4u"}}` | 38.08 |
| INFO_st20_tapL_beyond_0004_limit | `{"delay_cell": {"XMPH1": "20u", "XMPH2": "20u", "XMNT1": "10u", "XMNT2": "10u"}, "tap_buffer": {"XMP1": "0.3u", "XMN1": "0.15u", "XMP2": "1.5u", "XMN2": "0.75u"}}` | 76.87 |
| INFO_core0p5x_st20_tapL_beyond_0004_limit | `{"delay_cell": {"XMP1": "0.5u", "XMP2": "0.5u", "XMN1": "0.25u", "XMN2": "0.25u", "XMPH1": "20u", "XMPH2": "20u", "XMNT1": "10u", "XMNT2": "10u"}, "tap_buffer": {"XMP1": "0.3u", "XMN1": "0.15u", "XMP2": "1.5u", "XMN2": "0.75u"}}` | 75.11 |

## mos_tt/1.200V/27C

| candidate | d8 @ Vc=1.20 | d8 @ Vc=1.08 | d8 @ Vc=0.96 | d8 @ Vc=0.84 | d8 @ Vc=0.72 | d8 @ Vc=0.60 | d8 @ Vc=0.48 | min d8 (ns) | < 0.833 | Vc at 1.000 ns | in margin |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base_0020 | 0.718 | 0.724 | 0.739 | 0.772 | 0.853 | 1.181 | n/a | n/a | n/a | n/a | n/a |
| st10_tapL | 0.654 | 0.656 | 0.662 | 0.680 | 0.718 | 0.855 | 1.642 | 0.654 | yes | 0.578 V | yes |
| core0p5x_st10_tapL | 0.656 | 0.658 | 0.660 | 0.668 | 0.690 | 0.748 | 1.088 | 0.656 | yes | 0.511 V | yes |
| core0p3x_st10_tapXL | 0.614 | 0.615 | 0.617 | 0.624 | 0.640 | 0.672 | 0.839 | 0.614 | yes | none | no |
| INFO_st20_tapL_beyond_0004_limit | 0.635 | 0.636 | 0.641 | 0.651 | 0.673 | 0.756 | 1.102 | 0.635 | yes | 0.515 V | yes |
| INFO_core0p5x_st20_tapL_beyond_0004_limit | 0.647 | 0.647 | 0.650 | 0.655 | 0.665 | 0.702 | 0.849 | 0.647 | yes | none | no |

Bounded step K4 proxy (limit 0.1; larger CP current 11.07 uA at this corner, 1 pF):

| candidate | Vc pair (V) | K_dl (ns/V) | K4 |
|---|---|---|---|
| base_0020 | 0.60-0.72 | 2.736 | 0.0303 PASS |
| st10_tapL | 0.60-0.72 | 1.142 | 0.0126 PASS |
| core0p5x_st10_tapL | 0.48-0.60 | 2.839 | 0.0314 PASS |
| core0p3x_st10_tapXL | 0.48-0.60 | 1.390 | 0.0154 PASS |
| INFO_st20_tapL_beyond_0004_limit | 0.48-0.60 | 2.883 | 0.0319 PASS |
| INFO_core0p5x_st20_tapL_beyond_0004_limit | 0.48-0.60 | 1.225 | 0.0136 PASS |

Mean tap step, (T8 - T0)/8, ps, at each Vc:

| candidate | Vc=1.20 | Vc=1.08 | Vc=0.96 | Vc=0.84 | Vc=0.72 | Vc=0.60 | Vc=0.48 |
|---|---|---|---|---|---|---|---|
| base_0020 | 71.9 | 72.6 | 74.5 | 78.6 | 88.7 | 129.7 | n/a |
| st10_tapL | 65.4 | 65.7 | 66.4 | 68.7 | 73.5 | 90.6 | 188.9 |
| core0p5x_st10_tapL | 65.8 | 65.9 | 66.3 | 67.2 | 69.9 | 77.2 | 119.8 |
| core0p3x_st10_tapXL | 58.8 | 58.9 | 59.2 | 60.0 | 62.0 | 66.0 | 86.9 |
| INFO_st20_tapL_beyond_0004_limit | 63.1 | 63.2 | 63.8 | 65.1 | 67.9 | 78.2 | 121.4 |
| INFO_core0p5x_st20_tapL_beyond_0004_limit | 64.5 | 64.6 | 64.9 | 65.6 | 66.8 | 71.4 | 89.8 |

## mos_ss/1.080V/125C

| candidate | d8 @ Vc=1.08 | d8 @ Vc=0.97 | d8 @ Vc=0.86 | d8 @ Vc=0.76 | d8 @ Vc=0.65 | d8 @ Vc=0.54 | d8 @ Vc=0.43 | min d8 (ns) | < 0.833 | Vc at 1.000 ns | in margin |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base_0020 | 1.132 | 1.142 | 1.166 | 1.229 | 1.402 | 2.073 | n/a | n/a | n/a | n/a | n/a |
| st10_tapL | 1.021 | 1.026 | 1.039 | 1.071 | 1.152 | 1.454 | n/a | n/a | n/a | n/a | n/a |
| core0p5x_st10_tapL | 1.038 | 1.041 | 1.048 | 1.065 | 1.105 | 1.237 | 1.772 | 1.038 | no | none | no |
| core0p3x_st10_tapXL | 0.981 | 0.983 | 0.987 | 0.997 | 1.021 | 1.097 | 1.431 | 0.981 | no | 0.743 V | yes |
| INFO_st20_tapL_beyond_0004_limit | 0.991 | 0.994 | 1.002 | 1.022 | 1.075 | 1.261 | 2.797 | 0.991 | no | 0.888 V | yes |
| INFO_core0p5x_st20_tapL_beyond_0004_limit | 1.022 | 1.023 | 1.027 | 1.038 | 1.065 | 1.149 | 1.409 | 1.022 | no | none | no |

Bounded step K4 proxy (limit 0.1; larger CP current 6.44 uA at this corner, 1 pF):

| candidate | Vc pair (V) | K_dl (ns/V) | K4 |
|---|---|---|---|
| base_0020 | 0.97-1.08 | 0.091 | 0.0006 PASS |
| st10_tapL | 0.97-1.08 | 0.050 | 0.0003 PASS |
| core0p5x_st10_tapL | 0.97-1.08 | 0.027 | 0.0002 PASS |
| core0p3x_st10_tapXL | 0.76-0.86 | 0.091 | 0.0006 PASS |
| INFO_st20_tapL_beyond_0004_limit | 0.86-0.97 | 0.068 | 0.0004 PASS |
| INFO_core0p5x_st20_tapL_beyond_0004_limit | 0.97-1.08 | 0.014 | 0.0001 PASS |

Mean tap step, (T8 - T0)/8, ps, at each Vc:

| candidate | Vc=1.08 | Vc=0.97 | Vc=0.86 | Vc=0.76 | Vc=0.65 | Vc=0.54 | Vc=0.43 |
|---|---|---|---|---|---|---|---|
| base_0020 | 114.1 | 115.3 | 118.4 | 126.2 | 147.8 | 231.8 | n/a |
| st10_tapL | 103.3 | 103.9 | 105.6 | 109.6 | 119.6 | 157.4 | n/a |
| core0p5x_st10_tapL | 105.5 | 105.8 | 106.6 | 108.8 | 113.8 | 130.3 | 197.1 |
| core0p3x_st10_tapXL | 96.2 | 96.5 | 97.1 | 98.3 | 101.3 | 110.8 | 152.5 |
| INFO_st20_tapL_beyond_0004_limit | 99.6 | 100.0 | 100.9 | 103.5 | 110.1 | 133.3 | 325.3 |
| INFO_core0p5x_st20_tapL_beyond_0004_limit | 103.4 | 103.6 | 104.1 | 105.5 | 108.8 | 119.3 | 151.8 |

## mos_ff/1.320V/-40C

| candidate | d8 @ Vc=1.32 | d8 @ Vc=1.19 | d8 @ Vc=1.06 | d8 @ Vc=0.92 | d8 @ Vc=0.79 | d8 @ Vc=0.66 | d8 @ Vc=0.53 | min d8 (ns) | < 0.833 | Vc at 1.000 ns | in margin |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base_0020 | 0.490 | 0.493 | 0.500 | 0.517 | 0.551 | 0.673 | 1.362 | 0.490 | yes | 0.597 V | yes |
| st10_tapL | 0.449 | 0.450 | 0.453 | 0.463 | 0.479 | 0.529 | 0.823 | 0.449 | yes | none | no |
| core0p5x_st10_tapL | 0.447 | 0.448 | 0.449 | 0.452 | 0.460 | 0.482 | 0.594 | 0.447 | yes | none | no |
| core0p3x_st10_tapXL | 0.416 | 0.416 | 0.417 | 0.417 | 0.419 | 0.430 | 0.486 | 0.416 | yes | none | no |
| INFO_st20_tapL_beyond_0004_limit | 0.436 | 0.438 | 0.442 | 0.447 | 0.453 | 0.483 | 0.619 | 0.436 | yes | none | no |
| INFO_core0p5x_st20_tapL_beyond_0004_limit | 0.438 | 0.439 | 0.441 | 0.445 | 0.449 | 0.460 | 0.515 | 0.438 | yes | none | no |

Bounded step K4 proxy (limit 0.1; larger CP current 18.55 uA at this corner, 1 pF):

| candidate | Vc pair (V) | K_dl (ns/V) | K4 |
|---|---|---|---|
| base_0020 | 0.53-0.66 | 5.220 | 0.0968 PASS |
| st10_tapL | 0.53-0.66 | 2.228 | 0.0413 PASS |
| core0p5x_st10_tapL | 0.53-0.66 | 0.846 | 0.0157 PASS |
| core0p3x_st10_tapXL | 0.53-0.66 | 0.430 | 0.0080 PASS |
| INFO_st20_tapL_beyond_0004_limit | 0.53-0.66 | 1.032 | 0.0191 PASS |
| INFO_core0p5x_st20_tapL_beyond_0004_limit | 0.53-0.66 | 0.417 | 0.0077 PASS |

Mean tap step, (T8 - T0)/8, ps, at each Vc:

| candidate | Vc=1.32 | Vc=1.19 | Vc=1.06 | Vc=0.92 | Vc=0.79 | Vc=0.66 | Vc=0.53 |
|---|---|---|---|---|---|---|---|
| base_0020 | 48.5 | 48.9 | 49.8 | 51.9 | 56.1 | 71.4 | 157.5 |
| st10_tapL | 44.6 | 44.7 | 45.1 | 46.4 | 48.3 | 54.6 | 91.4 |
| core0p5x_st10_tapL | 44.3 | 44.4 | 44.6 | 44.9 | 45.9 | 48.7 | 62.7 |
| core0p3x_st10_tapXL | 39.7 | 39.7 | 39.7 | 39.8 | 40.1 | 41.4 | 48.5 |
| INFO_st20_tapL_beyond_0004_limit | 43.0 | 43.1 | 43.7 | 44.3 | 45.1 | 48.8 | 65.8 |
| INFO_core0p5x_st20_tapL_beyond_0004_limit | 43.2 | 43.3 | 43.6 | 44.1 | 44.6 | 45.9 | 52.8 |

