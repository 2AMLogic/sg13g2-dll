# Block manifest and tier-verdict record

- `sg13g2-dll.json` — block manifest (`kind: analog`). The evidence map cites
  items 1, 2, 3, 4, 10 and 11. The [redraw](../layout/runs/20270101T131528Z/record.md)
  includes the #545 start-up clear and the decision 0035 movement sensor (#562).
  The layout attestation (2), curated DRC (3),
  [top-level LVS](../layout/dll_top/lvs_report.json) (4) and structural power
  delivery (11) all cite the same `dll_top.gds` hash. Item 11 pairs the
  [supply ERC report](../layout/erc/dll_top_erc_report.json) with the LVS
  match on VDD and VSS. `scripts/check-signoff.sh` rejects a cited LVS
  report whose layout or netlist has changed since the comparison.
  Evidence PRs add citations here and regenerate the record in the same diff.
- `sg13g2-dll.signoff.json` — verdict of record, output of
  `klt signoff --manifest manifests/sg13g2-dll.json --format json`.
- The T1 checklist the grader parses is not vendored: it is the copy the pinned
  klayout-tools wheel ships (see `scripts/klt.sh`). Read it at the pinned release
  tag: [`docs/design-evidence-tiers.md` at `v0.8.0`](https://github.com/2AMLogic/klayout-tools/blob/v0.8.0/docs/design-evidence-tiers.md).
  The record identifies which checklist graded the claim by
  `source_doc_content_hash` and `build.git_tag`.
- `item-10-inventory.json` — repo-hygiene inventory; `evidence/item-10-repo-hygiene.json`
  is its `klt signoff --attest 10` envelope, cited by the manifest under
  `evidence."10"` with the inventory's content hash pinned.
- `item-1-design-sources.json` — design-sources inventory: every schematic and
  symbol under `design/`, its generator, and the eleven netlists of
  `design/netlist.sh`, each with `design/netlist.sh --check --top <block>` as
  its freshness check; `evidence/item-1-design-sources.json` is its
  `klt signoff --attest 1` envelope, cited under `evidence."1"` the same way.
  `design/tools/item1_inventory.py` generates it from `design/` and the `BLOCKS`
  rows of `design/netlist.sh` and `check-signoff.sh --write` rewrites it, so
  never edit the JSON: add the cell or the row, then run `--write`. The same
  run sets `evidence."1".content_hash` to the hash of the inventory it just
  wrote (`scripts/pin_evidence.py`), so that pin is derived as well: never
  edit it by hand, and a design change that moves the inventory moves the pin
  with it.

The pin covers the records in this directory and nothing else.
`scripts/check-signoff.sh` and the layout checks use `scripts/klt.sh`, which runs
released klayout-tools 0.8.0 from PyPI (`klayout-tools==0.8.0`) in a throwaway
uv environment, so `klt signoff` grading is reproducible at a stated version.
The netlist export (`design/netlist.sh`) and the simulation benches do not go
through that wrapper — they run the `klt` on `PATH`. Only some bench runs record
which version that was (see `sim/README.md`); the netlist export records none,
because it strips klt's `** klt-netlist-inputs:` provenance header on purpose
(`design/NOTES.md`). CI (`.github/workflows/signoff.yml`) runs
`scripts/check-signoff.sh`; regenerate with `scripts/check-signoff.sh --write`.
Item 1's freshness checks re-export netlists, so they need xschem, klt and the
PDK: the inventory marks them `local_only`, `--write` runs them, and CI's check
carries their committed outcome while still re-hashing every inventoried file.
