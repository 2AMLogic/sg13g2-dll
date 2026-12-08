# layout — cell GDS with per-cell klt drc / klt lvs

Two landings share this directory and one flow. Issue #190's deliverable,
the repo's first physical layouts: `cp`, `cp_bias` and `loop_filter`, the
three cells whose schematics the pending delay-tap ruling (#58) cannot
change. Issue #366 (T1 item 2, slice 2 of #25): the thirteen logic leaves of
the PFD, supervisor and lock detector and the PFD block itself. Each cell
directory holds a re-runnable generator and the GDS it writes; every result
below is machine-checked, not asserted.

```
layout/
  common.py                 shared flow: klt gen part runner, placement,
                            interconnect primitives, body ties, collision
                            self-check; the standard-cell Leaf, the gate
                            plans and the Block assembler (issue #366)
  flatref.py                flat per-cell LVS references for composite leaves
  matched.py                the matched-pair rule (pure Python, unit-tested)
  build.sh                  rebuild every cell in dependency order, verify
                            each committed stream reproduces byte-for-byte,
                            refresh the committed envelopes, append a
                            layout/runs/ record
  loop_filter/
    generate.py             one cap_array unit + the two pin labels
    loop_filter.gds         committed, deterministic stream
    drc_report.json         committed klt drc envelope (status: clean)
    lvs_request.json        committed klt lvs request
    lvs_report.json         committed klt lvs envelope (status: match)
  cp_bias/                  same shape, 6 devices in 3 matched blocks
  cp/                       same shape, 24 devices in 14 matched blocks
  inv_lv/ ... win_det/      same shape per logic leaf (issue #366); the
                            composite leaves also carry lvs_reference.spice
  pfd/                      the PFD block, same shape
  rail_cmp/                 the supervisor's rail comparator (issue #376): 24 rppd
                            ladder + two OTAs + inverter chains + NAND, same
                            shape plus lvs_reference.spice; see below
  supervisor/               the supervisor block (issue #379): rail_cmp, win_det,
                            the logic leaves and the XMRST pull-up assembled
                            with common.Block, same shape; see below
  tests/                    stdlib unit tests (build.sh, flatref, matched,
                            the committed rail_cmp and supervisor streams)
  runs/<timestamp>/record.md  append-only run records from build.sh
```

Not here: `lock_detector` and its analog cell `vmov_cmp` (follow-ups of
#366; `rail_cmp` landed with #376 and `supervisor` with #379, sections
below), `dll_top` assembly (#367), the delay
line and tap buffers (#365, #25) — items 2/3/4 of the block manifest grade
`dll_top`, which stays with #25/#26/#27. **Extraction and post-layout
grading are not in #366 either**: every number below is a DRC/LVS verdict
on a drawn stream, never a simulated or measured figure.

## Flow

Two ingredients per cell, both committed and re-runnable:

1. **Device footprints: `klt gen`** (pinned `klt 0.8.0` via `scripts/klt.sh`,
   PDK `ihp-sg13g2` per `sim/pdk.json`). Every `sg13_lv_*` MOS is a
   `mos_array` block (matched units, dummy columns each end where the cell
   has an in-cell match, `gate_contact` so gates land on Metal1 pads); the
   loop filter's `cap_cmim` is one `cap_array` unit
   (`num=1, plate_w_um=26, plate_h_um=26`). Requests are in each
   `generate.py`; each run also drops the generator report under
   `parts/` (gitignored, regenerated).
2. **Interconnect, body ties, pin labels: `klayout.db`** (pinned
   `klayout==0.30.13`), drawn by `layout/common.py` under each
   `generate.py`'s net-by-net plan. Routing model: every horizontal run is
   a Metal2 track at a net-unique y; every vertical connection is a Metal1
   pad stub or channel run; the two layers cross freely and join only at
   drawn Via1s, so two routed nets can never short by construction, and a
   collision self-check plus `klt drc` verify it anyway. The self-check
   compares different nets in the `m1_v` ledger (vertical overlap > 0.30 µm)
   and the Metal2 track ledger; the directly drawn body-tie pads are outside
   the ledger, so DRC is their check.
   Body ties: one p+ substrate island ties every nfet body to VSS, and each
   pfet block's NWell gets an n+ island tied to VDD (the curated deck
   derives taps from the nSD/pSD implant markers), so LVS reports
   `body_verification: verified`, not just "unchecked", on all three cells.
   That `verified` rests on the **klt deck's** nSD/pSD convention, not the
   PDK's: in the pinned PDK `nSD.drawing` (7/0) is `valid=false` and IHP's
   own runset treats n+ as the default (`nactiv_con = activ - gatpoly -
   (psd | nsd_block)`), so IHP's reference cells draw no 7/0. The 7/0 on the
   n-well ties is drawn for the deck; under IHP's derivation those ties
   resolve as n+ only because pSD does not cover them.
3. **pSD enclosure for pfets and substrate ties.** The pinned
   `klt gen mos_array` omits the sg13g2 pfet implant. The PDK derives P+
   source/drain as `(activ - gatpoly) & psd`. In `common.py`, each pfet
   block occupies its own NWell. `_draw_psd` encloses all its Activ,
   including dummies, by 0.18 µm (`pSD.c`). It grows and shrinks the
   implant by 0.155 µm to fill gaps below the 0.31 µm spacing limit
   (`pSD.b`). This produces one continuous implant per well. The NWell
   extends at least 0.40 µm beyond the pfet Activ, and the p+ substrate
   tie has its own 0.03 µm implant enclosure (`pSD.c1`).

   `build.sh` runs `layout/check_psd.py` on each written GDS. It checks
   both enclosures and the pSD clearance to nfet Activ (0.18 µm) and n+
   well ties (0.03 µm). All four checks found zero area in violation in
   both MOS cells. The implant encloses 206.920 µm² of pfet Activ across
   seven wells in `cp` and 42.808 µm² across two wells in `cp_bias`.

Rebuild everything and append a run record:

```bash
layout/build.sh --record
```

## Logic leaves and the PFD (issue #366)

The logic cells use the same two ingredients with a different floorplan,
`common.Leaf`, drawn by each leaf's `generate.py` from a device list read
off `design/netlist/*.spice`:

- **Device footprints** are `klt gen mos_array` blocks without dummies: a
  logic gate has no in-cell match to protect. One block per gate per
  flavor, its units in the same order in both rows, so the pull-down and
  the pull-up of one input share a column. `common.inv` / `nand2` / `nand3`
  / `dffr` are the placement recipes; a composite leaf (`edgedet`,
  `srlatch`, `srlatch_buf`, `dffr_lv`, `timeout_cnt`, `refmask`, `win_det`)
  is drawn flat as its list of gates, the way `cp` is drawn flat.
- **Floorplan**: the nfet row sits at y = 0 with its gate tabs up; the pfet
  row is the same block mirrored (gate tabs down) above a channel of Metal2
  tracks; one full-width track per signal net, then the VSS rail under the
  nfet stack nodes, and the VDD rail over the n+ well ties. Every
  connection is one straight vertical Metal1 stub from a pad to its net's
  track, with one Via1 where they meet: sources leave on the side away from
  the gate tab (nfet down, pfet up) and are 0.30 µm wide; drains leaving on
  the tab side run beside the 0.42 µm gate pad with a foot over their own
  pad; series-stack nodes join below the row. The channel order is chosen
  so an nfet-side stub and a pfet-side stub of different nets in one
  column never overlap (the pfet-side net's track lies above), and
  `Cell.check` verifies every Metal1 pair. The body ties are `cp`'s: one
  p+ island per leaf for the nfets, one n+ island above each pfet block
  (under `check_psd.py` as for every cell). A gate tied to a rail (a DFF
  with `CLRB=VDD`) reaches the rail through a channel track linked to it in
  the leaf's margin.
- **Leaf margins**: every track and rail spans the full leaf width and the
  `MARGIN` bands hold no Metal1 except the leaf's own rail-link columns.
  That is the pin interface a block uses.

`common.Block` assembles a block from built leaf streams (the PFD). The
leaves are placed in one row with their VDD rails on one line — each leaf's
VDD rail is a full-width track, so the block's rail runs through all of
them — and every signal net is one Metal2 track above the row, reached
from each leaf pin by one Metal1 stub in a leaf access column (`ACCESS_X`
from either edge), with a Via1 on the pin's own track and on the net's.
The block's VSS rail runs under the row with one drop per leaf. A leaf's
labels name nets *inside* the leaf, so the block copies each leaf without
its labels and labels only its own pins (klayout-tools#9298 below). A flat
cell that is not a Leaf (`rail_cmp`) joins a Block through explicit riser
columns instead of the access columns (the supervisor, below).

**The PFD's matched pairs.** `pfd/generate.py` places `XED_UP`, `XLU`, the
reset NAND and inverter, then `XLD` and `XED_DN` as `mirror_child` of `XLU`
and `XED_UP` about the block's axis: the same child cell (the leaf's own
committed stream) under the mirrored transform, so the UP and DN paths see
the same geometry. `check_mirror_pair` asserts it twice — on the placement
(transforms mirrored to the dbu) and on the drawn stream (every layer's
shapes in the UP active area equal the DN area's after mirroring) — and
`layout/tests/test_matched.py` exercises the failing case: an `XED_DN`
one dbu off, unmirrored, shifted, redrawn as another cell, or mirrored
about the wrong axis each raise.

**Flat LVS references.** klt lvs extracts every layout flat, so a leaf
whose subckt instantiates other subckts can only be compared against a
flattened reference; and in klt 0.8.0 `flatten_reference` runs before
`reference.top` is resolved, which removes any non-root subcircuit
(klayout-tools#9297). A leaf whose subckt is a root of its committed
netlist is compared directly (`pfd.spice` for the PFD-local cells,
`supervisor.spice` for `nand3_lv`, `reference.top` selecting the subckt;
`pfd` itself flattens like `cp`). A composite leaf compares against
`lvs_reference.spice` beside its GDS: `layout/flatref.py` inlines that
subckt of the committed netlist into one flat `.subckt`, the generator
rewrites it on every run, and `build.sh` checks it reproduces HEAD like
the stream. `layout/tests/test_matched.py` pins the flattener's output on
a small hierarchy, and `test_build.py` covers the drift gate.

A clean-clone rebuild reproduces each committed stream's sha256
byte-for-byte (GDS timestamps are disabled at write; the per-cell sha256
values are in `runs/<latest>/record.md` and in each run record). If a
rebuild ever disagrees with the committed stream, `build.sh` exits non-zero
rather than committing drift silently.

## rail_cmp (issue #376)

`design/netlist/supervisor.spice` `rail_cmp`, drawn flat by
`rail_cmp/generate.py` from the same two ingredients:

- **Ladder**: one `klt gen res_array` row (`flavor rppd`, 24 units 0.5 x 8 um,
  `series=true`, 9.34 um pitch, about 224 um): the 23 joints are `refh`,
  `lad1..lad21`, `refl`, each dropped by its own Metal1 stub to its own
  Metal2 track and labelled; the two ends drop to VDD / VSS tracks.
  `layout/tests/test_rail_cmp.py` checks the 23 taps sit on 23 distinct tracks.
- **OTAs**: every matched pair (followers, current sources, input pair,
  mirror load, switches, mirror) is one `mos_array` row with a dummy column
  at each end; each tail device sits between its pair's sources. One row,
  one orientation: gate tracks above, source/drain tracks below, channel
  columns in the gaps link a net's two tracks.
- **Digital**: the six inverters and the NAND are one `common.Leaf`
  (`rail_cmp/parts/rail_dig.gds`, regenerated, gitignored), placed as a child
  cell with its rails joined to this cell's.
- **LVS**: the subckt instantiates `inv_lv`/`nand2_lv`, so it compares against
  `rail_cmp/lvs_reference.spice` (`layout/flatref.py`). The `rppd` parameters
  (R, L, W) are not compared by klt 0.8.0 (`device.geometry_not_compared`,
  `device.placeholder_value` warnings in the envelope); this is a DRC/LVS verdict
  on a drawn stream, not extraction or post-layout grading.

## supervisor (issue #379)

`design/netlist/supervisor.spice` `supervisor`, assembled by
`supervisor/generate.py` with `common.Block` from the committed streams of
its leaves, as the PFD is: `rail_cmp`, `win_det`, `timeout_cnt`, `refmask`,
`edgedet`, `srlatch`, `nand3_lv`, two `nand2_lv` and five `inv_lv`, in one
VDD-aligned row about 768 x 101 um (the leaves hang from the VDD line to
their own depths; the counter is the deepest at 86 um). The 21 signal nets
are Metal2 tracks above the row. The block has no matched pairs, so the
PFD's mirror and equal-wiring rules do not apply to it.

- **rail_cmp under the row**: a flat cell, not a Leaf, so `Block.child`
  takes an explicit `dy` and `risers` for it. It sits at the left end with
  its ladder's top track 0.30 um under the block's VDD rail. Its connected
  pins (VCTRL, NHI, NEAR) rise from their own tracks through Metal1-free
  columns of the cell to the block's tracks; its own VDD spine and bottom
  VSS track are extended to the block's rails the same way. `Block.child`
  checks each riser column against the cell's Metal1 and the via onto the
  pin's track when the cell is placed. NLO is a single-pin net in the
  schematic and is left unconnected, as the PFD's `up_qb`/`dn_qb` are.
- **XMRST**, the VCTRL reset pull-up (20 x 0.13 um pfet), is one `klt gen
  mos_array` block drawn in the block, mirrored like a Leaf's pfet row:
  the source rises to the VDD rail, the drain to the VCTRL track, the gate
  down to a jog track and up a riser column to the RSTB track
  (`Block.track_reach` makes both tracks reach it). Its n+ well tie rises
  to the VDD rail, so LVS reports its body `verified` like every other
  pfet's. `layout/tests/test_supervisor.py` checks the committed stream
  labels exactly the subckt's pins and that the tie's Metal1 pad carries a
  Via1 onto the VDD rail.
- **LVS**: `supervisor.spice` read directly with
  `options.flatten_reference: true` (the subckt instantiates the leaves and
  is its netlist's root, as `pfd` is).
- **Disclosures**: DRC `coverage.layers_in_stream_without_rules` is
  `10/25` (pin labels), `28/0`, `111/0`, `128/0` (the ladder resistor's
  SalBlock / EXTBlock / PolyRes, as in `rail_cmp`'s stream) and `99/50`
  (dummy columns); `rules_skipped` is the `cp` list above, same deck hash. LVS
  warnings, none affecting the verdict: `topology.flattened` (11 circuits
  collapsed into 1) and `rail_cmp`'s two `rppd` notes
  (`device.geometry_not_compared`, `device.placeholder_value`).

## Reuse check (issue #190 "Before drawing")

Per the workspace reuse rule, checked before drawing, outcome recorded
here (not in `reuse.lock.json`, whose entries track *topology* reuse from
`2AMLogic/sg13g2-pll` and are unchanged by this issue — no block changes
`adopting`/`kept` status here):

- `2AMLogic/sg13g2-pll` `layout/bin/` (flow, pinned at the `reuse.lock.json`
  commit `83e59fe`): **taken** — the device-footprint half of its flow
  (`klt gen mos_array`/`cap_array` per device group, exactly its
  `pll_layout.py` grouping) is what this repo runs. **Not taken**: its
  `klt gen-compose` composition is placement-only, and the router cannot
  bus multi-pin nets across same-row blocks — cross-confirmed with a
  minimal two-device sg13g2 repro on
  [klayout-tools#1962](https://github.com/2AMLogic/klayout-tools/issues/1962#issuecomment-7055580984)
  (the #199 same-facing-port limitation also applies). Interconnect is
  therefore hand-drawn, as below.
- **Issue #366 (the PFD and the logic leaves), checked before drawing:**
  `2AMLogic/sg13g2-pll` at the `reuse.lock.json` commit `83e59fe` holds a
  placement-only `compose.pfd` over its own PFD's footprints (`pfd_nfet
  w2/w4 l0.5`, `pfd_pfet w5/w10 l0.5`: a different device set, since the
  topology adopted here was redrawn on this design's cells, decision 0006),
  no routed or verified cell — nothing to take beyond the footprint flow
  above. The layout follows `design/pfd.sch` (decision 0006: adopted and
  redrawn, no second PFD sized), and its device set is the netlist's.
- **Issue #379 (the supervisor block), checked before drawing:**
  `2AMLogic/sg13g2-pll` at the same commit holds no supervisor at all (a
  PLL needs no false-lock supervisor; nothing under `design/` or `layout/`
  names one), so there is nothing to take: the block is this design's own
  (decisions 0005 and 0008), assembled from its committed leaf streams with
  `common.Block` as the PFD is.
- `2AMLogic/sg13g2-bandgap` `layout/` (per-cell directory shape): **taken**
  — this directory mirrors its `layout/<cell>/{generate.py,<cell>.gds,
  drc_report.json,lvs_request.json,lvs_report.json}` convention, and its
  klayout.db construction pattern (hand-drawn interconnect + implant-marker
  body-tie islands over the curated sg13g2 deck) is the pattern
  `layout/common.py` implements. No code is copied: the bandgap draws its
  own device footprints (its issue pre-dates sg13g2 `klt gen` support);
  here the footprints come from `klt gen` and only interconnect is
  hand-drawn.

## Results (committed envelopes, re-runnable)

| cell | devices | klt drc (`--deck sg13g2`) | klt lvs reference and result |
| --- | --- | --- | --- |
| `loop_filter` | 1 `cap_cmim` | **clean** (0 violations) | `loop_filter.spice` — **match**, nets 2/2, devices 1/1, pins 2/2 |
| `cp_bias` | 6 (3 nfet, 3 pfet) | **clean** (0 violations) | `cp_bias.spice` — **match**, nets 6/6, devices 6/6, pins 6/6 |
| `cp` | 24 (12 nfet, 12 pfet) | **clean** (0 violations) | `cp.spice` (flattened) — **match**, nets 20/20, devices 24/24, pins 9/9 |
| `inv_lv` | 2 | **clean** | `pfd.spice` `INV_LV` — **match**, 4/4 nets, 2/2 devices, 4/4 pins |
| `inv2x_lv` | 2 | **clean** | `pfd.spice` `INV2X_LV` — **match**, 4/4, 2/2, 4/4 |
| `inv4x_lv` | 2 | **clean** | `pfd.spice` `INV4X_LV` — **match**, 4/4, 2/2, 4/4 |
| `nand2_lv` | 4 | **clean** | `pfd.spice` `NAND2_LV` — **match**, 6/6, 4/4, 5/5 |
| `nand2x_lv` | 4 | **clean** | `pfd.spice` `NAND2X_LV` — **match**, 6/6, 4/4, 5/5 |
| `nand3_lv` | 6 | **clean** | `supervisor.spice` `NAND3_LV` — **match**, 8/8, 6/6, 6/6 |
| `edgedet` | 12 | **clean** | `lvs_reference.spice` — **match**, 9/9, 12/12, 4/4 |
| `srlatch` | 12 | **clean** | `lvs_reference.spice` — **match**, 10/10, 12/12, 6/6 |
| `srlatch_buf` | 14 | **clean** | `lvs_reference.spice` — **match**, 11/11, 14/14, 7/7 |
| `dffr_lv` | 44 | **clean** | `lvs_reference.spice` — **match**, 27/27, 44/44, 7/7 |
| `timeout_cnt` | 220 | **clean** | `lvs_reference.spice` — **match**, 114/114, 220/220, 5/5 |
| `refmask` | 52 | **clean** | `lvs_reference.spice` — **match**, 30/30, 52/52, 5/5 |
| `win_det` | 142 | **clean** | `lvs_reference.spice` — **match**, 76/76, 142/142, 6/6 |
| `pfd` | 58 (2 × `edgedet`, 2 × `srlatch_buf`, `nand2x_lv`, `inv4x_lv`) | **clean** | `pfd.spice` (flattened) — **match**, 33/33, 58/58, 6/6 |
| `supervisor` | 521 (`rail_cmp` with 24 `rppd`, `win_det` 142, `timeout_cnt` 220, `refmask` 52, `edgedet`, `srlatch`, `nand3_lv`, 2 × `nand2_lv`, 5 × `inv_lv`, `XMRST`) | **clean** | `supervisor.spice` (flattened) — **match**, 279/279, 521/521, 9/9 |

Every row: nets / devices / pins matched on both sides, `body_verification:
verified`. LVS references are the committed schematic netlists read directly
(`reference.form: "subckt-call"`, `reference.deck: "sg13g2"`, the PDK
device calls converted by klt) or, for the composite leaves, the flat
reference derived from them; a hierarchical root (`cp`, `pfd`) sets
`options.flatten_reference: true`, disclosed by the report as
`topology.flattened`. Netlist commits the layouts were checked against:
`loop_filter.spice` at `fcb2d9b` (2026-10-27), `cp_bias.spice` and
`cp.spice` at `1c48a42` (2026-11-06), `pfd.spice` at `886bdc5` (2026-11-23),
`supervisor.spice` at `bd438f7` (2026-11-15). `cp` itself is still **`adopting`**
in `reuse.lock.json` (its remaining gate is charge-per-pulse grading, per `reuse.lock.json`):
if a later ruling changes a CP device size, re-run `layout/build.sh` — the
generators, not the streams, are the source of truth.

**`cp`'s stream changed once in #366.** `Part.pad_d` derived a drain pad's
x from the gate length; for `l < 0.28 µm` the generator pads the S/D metal
clear of the gate, which puts the pad 0.12 µm further right. `cp`'s four
`l = 0.13` blocks (`cp_in`, `cp_ip`, `cp_lns`, `cp_lps`) drew their drain
stubs on the derived position — still on the pad, so the old stream was
clean and matched — and now centre them on the real pad. The stream was
regenerated with `LAYOUT_REGEN=1 layout/build.sh` and re-verified; `cp_bias`
and `loop_filter` (no such block) are byte-identical to #190.

### Disclosures required by issue #190

Each cell's committed `drc_report.json` / `lvs_report.json` carry these
fields verbatim; quoted here as required. The deck is identical across all
runs: `sg13g2`, deck content hash
`sha256:1c95db40596afc5412e216009bcf0b775d1d74895b32738447eccbc76336dd15` (the
curated deck shipped in the pinned klt 0.8.0), run with the default
`curated` engine.

**DRC `coverage.layers_in_stream_without_rules`** — layers present in each
stream that no curated rule reads:

- `loop_filter`: `67/25` (Metal5 pin/label purpose), `126/25` (TopMetal1
  pin/label purpose), `129/0` (Vmim — the cap's plate via; the deck reads
  it for extraction/device recognition, and enforces its enclosure rules
  only in MIM contexts this stream's shapes satisfy)
- `cp_bias`, `cp`: `10/25` (Metal2 pin/label purpose — the pin labels),
  `99/50` (the deck's own extraction-only dummy-device marker that
  `mos_array` dummy columns carry; deliberately rule-free by design, see
  the deck's `dummy=(99,50)` comment)

**DRC `coverage.deck_scope`** (same for all three cells — section groups
the curated sg13g2 deck transcribes from IHP-Open-PDK v0.3.0):
`Act, Cnt, Gat, M1, M2, M3, M4, M5, MIM, NW, TM1, TM2, TV1, TV2, V1, V2,
V3, V4, pSD`.

**pSD rule coverage.** In klt 0.8.0, the `pSD` group checks
`psd.width.1`, `psd.space.1` and `psd.area.1`. The deck source lists
the omitted rules in two groups.

> `pSD.c`/`c1`/`d`/`d1` (enclosure/separation vs Activ/NWell/PWell) and
> `pSD.e`/`f`/`g`/`h` (abutted-tie rules).

These rules are absent from `coverage.rules_skipped` even when the stream
contains pSD. The enclosure and clearance measurements above come from the
stream check. The abutted-tie rules remain outside its scope. [Pinned deck source](https://github.com/2AMLogic/klayout-tools/blob/v0.8.0/src/klayout_tools/decks/sg13g2.py#L972-L983)

**DRC `coverage.rules_skipped`** — rules the deck did not evaluate because
their subject layers are absent from that stream:

- `cp_bias`, `cp` (identical lists; the streams draw no Metal3+ / MIM /
  TopMetal): `metal2.enclosing.via2.1`, `metal3.enclosing.via3.1`, `metal3.space.1`, `metal3.width.1`, `metal4.enclosing.via4.1`, `metal4.space.1`, `metal4.width.1`, `metal5.enclosing.mim.1`, `metal5.enclosing.topvia1.1`, `metal5.space.1`, `metal5.width.1`, `mim.enclosing.topvia1.1`, `topmetal1.enclosing.topvia1.1`, `topmetal1.enclosing.topvia2.1`, `topmetal1.space.1`, `topmetal1.width.1`, `topmetal2.enclosing.topvia2.1`, `topmetal2.space.1`, `topmetal2.width.1`, `topvia1.space.1`, `topvia1.width.1`, `topvia2.space.1`, `topvia2.width.1`, `via2.space.1`, `via2.width.1`, `via3.space.1`, `via3.width.1`, `via4.space.1`, `via4.width.1`
- `loop_filter` (a MIM-only stream: the cp list above — minus
  `metal5.enclosing.mim.1`, which its MIM stack *does* trigger — plus
  every FEOL/low-metal rule its stream lacks): additionally
  `activ.enclosing.cont.1`, `activ.space.1`, `activ.width.1`, `cont.space.1`, `cont.width.1`, `gatpoly.enclosing.cont.1`, `gatpoly.separation.activ.1`, `gatpoly.space.1`, `gatpoly.width.1`, `metal1.enclosing.via1.1`, `metal1.space.1`, `metal1.width.1`, `metal2.space.1`, `metal2.width.1`, `nwell.enclosing.nactiv.1`, `nwell.enclosing.nactiv.dig.1`, `nwell.enclosing.nactiv.hv.1`, `nwell.enclosing.pactiv.1`, `nwell.enclosing.pactiv.dig.1`, `nwell.enclosing.pactiv.hv.1`, `nwell.space.1`, `nwell.space.nactiv.1`, `nwell.space.nactiv.dig.1`, `nwell.space.nactiv.hv.1`, `nwell.space.pactiv.1`, `nwell.space.pactiv.dig.1`, `nwell.space.pactiv.hv.1`, `nwell.width.1`, `psd.area.1`, `psd.space.1`, `psd.width.1`, `via1.space.1`, `via1.width.1`

**Generator `drc_hints` (all 17 MOS part reports)**: `sd_implant_present:
false`, note "family 'sg13g2' declares no S/D implant role ('pplus') for
flavor 'pfet' -- no implant mask was drawn". The nfets are unaffected
(n+ is the default); the pfet pSD is drawn by `common.py` as described
above, not by the generator.

**LVS `power_connectivity.status`**: `unchecked` on all three cells — the
documented, expected value for a `subckt-call` reference, whose netlist
carries its own power/ground pins and nets that take part in the ordinary
compare ("this check exists to cover the signal-only `gate-level-verilog`
form"). No power connectivity is left unverified by this.

**LVS `body_verification.status`**: `verified` on every cell — the
drawn p+/n+ body-tie islands resolve every MOS body to a named rail.

**Disclosures of the #366 cells** (identical in all fourteen reports): DRC
`coverage.layers_in_stream_without_rules` is `10/25` only (the pin labels;
no dummies, so no `99/50`), `coverage.rules_skipped` is the `cp` list above
(the streams draw no Metal3+ / MIM / TopMetal), same deck hash. The
`mos_array` `drc_hints` carry the `sd_implant_present: false` note; the
pfet pSD is drawn by `common.py` and checked by `check_psd.py` as for
`cp`. LVS `power_connectivity.status` is `unchecked` for the same reason
as above. Further LVS warnings, none affecting a verdict: `nand3_lv` — the
deck's routine "device class has no counterpart and no devices" note for
`RPPD`, because `supervisor.spice` also carries `rail_cmp`'s resistor
cards; `pfd` — `topology.flattened` (8 circuits collapsed into 1).

Further LVS disclosures the reports carry (all `severity: warning`, none
affect the verdict): `loop_filter` — `device.geometry_not_compared` (the
capacitor class's `A`/`P` are KLayout-secondary, so the match is topology
pairing; the drawn plate is 26×26 µm by construction) and
`device.placeholder_value` (the converted reference's `C` is the literal `0`
placeholder, excluded on both sides); `cp` — `topology.flattened`
(`flatten_reference`), plus the deck's routine "device class has no
counterpart and no devices" notes for classes the layout does not use.

### Matching structure and dead metal

`cp`'s UP/DN leg matching (the schematic-level rule issue #190 names): each
leg's mirror pair (`cp_leg_p` M1/M2, `cp_leg_n` M1/M2) is one matched
`mos_array` with a dummy column at each end, and the switch pairs
(`XXSWO`/`XXSWD`) likewise; the two legs are separate but identical blocks.
`cp_bias`'s mirror stack (MN0/MN3/MN4, MP0/MP3) is matched the same way;
`MR` (the Iref device) and the single-device buffer blocks (`MNT`, `MPT`,
`MCN`, `MCP`) have no in-cell match partner and draw no dummies. The
`mos_array` dummy columns are covered by the deck's `99/50` dummy marker,
so `klt extract` drops them as devices (`dummy_devices_dropped` in each
LVS report's underlying extraction); their unconnected S/D pads remain as
**dead metal**, which `klt extract` discloses in its `dead_metal[]` list —
known, deliberate, and invisible to both verdicts.

## Friction filed

Gaps hit while standing this flow up, filed per the friction protocol
(generic tool description, cross-confirmed on the existing open tracker
issue rather than duplicating):
[klayout-tools#1962 (comment)](https://github.com/2AMLogic/klayout-tools/issues/1962#issuecomment-7055580984)
— `klt gen-compose` cannot bus multi-pin nets across same-row blocks even
with per-net routing planes and waypoints, which is why interconnect is
hand-drawn here rather than composed.

Two more from #366, both reproduced on a two-inverter chain (klt 0.8.0):

- [klayout-tools#9297](https://github.com/2AMLogic/klayout-tools/issues/9297)
  — `klt lvs` applies `flatten_reference` before resolving `reference.top`,
  so a non-root subcircuit of a library netlist can be compared neither
  with flattening (its top is gone) nor without it (the layout extracts
  flat). Worked around here with `flatref.py`.
- [klayout-tools#9298](https://github.com/2AMLogic/klayout-tools/issues/9298)
  — pin labels inside child cells are gathered into the top circuit and
  promote an internal net to a top-level pin, and a hierarchical layout
  extracts flat regardless. Worked around here with label-free leaf copies
  in `Block`.

Second gap, found in review of the first version of this PR: the generator
draws no pfet S/D implant and the curated deck passes its implant-derived
rules vacuously when none is drawn, so a PMOS-less layout was DRC `clean`
and LVS `match` —
[klayout-tools#7531](https://github.com/2AMLogic/klayout-tools/issues/7531).
`layout/check_psd.py` is the interim derived-region check.

A separate deck gap allows coincident pSD and Activ edges inside NWell to
pass curated DRC with zero enclosure. A three-rectangle reproducer and an
enclosed control are documented upstream. [klayout-tools#7640](https://github.com/2AMLogic/klayout-tools/issues/7640)

From #379, hit while tying XMRST's well: on the pinned klt 0.8.0 a Via1
that lands on no Metal1 at all passes `klt drc` **clean** (the stub had
stopped short of its via; only LVS caught the open, as an unverified body
and a split net). Known and fixed upstream after the 0.8.0 cut
(klayout-tools#6065, in v0.10.0); cross-confirmed on the tracker with a
three-shape reproduction rather than duplicated:
[klayout-tools#5916 (comment)](https://github.com/2AMLogic/klayout-tools/issues/5916#issuecomment-7520872021).
Until the pin moves, LVS — not DRC — is the check for an orphan via here.

## What #366 leaves open

Of the #366 follow-ups, `rail_cmp` landed with #376 and `supervisor` with
#379 (sections above); `vmov_cmp` (5 `rppd` units and a 20 × 20 µm MiM) and
`lock_detector` remain. They are not blocked by the pinned klt: one `klt gen res_array` unit with
`flavor: rppd` (`length_um: 8`, `width_um: 0.5`) draws DRC `clean` and
LVS-matches its `X.. n1 n2 VSS rppd w=0.5u l=8u m=1 b=0` card (3/3 nets,
1/1 device, 3/3 pins, body `verified`; only the resistor class's routine
"secondary parameters not compared" and "placeholder value" warnings). They
need their own placement style (mirrors, followers, a tapped ladder), not
the standard-cell `Leaf`. #367 (`dll_top` assembly) waits on them.
