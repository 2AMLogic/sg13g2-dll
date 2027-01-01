#!/usr/bin/env bash
# Re-run the T1 signoff and byte-compare with the committed records.
#   scripts/check-signoff.sh          # check (CI)
#   scripts/check-signoff.sh --write  # regenerate the records and the item-1 pin
# `klt signoff --manifest` exits 0 (all met) or 3 (some unmet); both are clean runs.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
ROOT=$PWD
KLT=scripts/klt.sh
M=manifests
ITEM1=$M/evidence/item-1-design-sources.json
INV1=$M/item-1-design-sources.json
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT

run() { # $1=out ; rest = klt args
  local out=$1; shift
  "$KLT" "$@" > "$out"; local rc=$?
  if [ "$rc" -ne 0 ] && [ "$rc" -ne 3 ]; then echo "klt $* exited $rc" >&2; exit 1; fi
}
attest() { run "$1" signoff --attest 10 --inventory $M/item-10-inventory.json --format json; }
grade()  { run "$1" signoff --manifest $M/sg13g2-dll.json --format json; }
# T1 item 1's freshness checks re-export each netlist, so they need xschem, klt
# and the PDK: they run under --write only. The inventory marks them local_only,
# so CI's --check carries their committed outcome and still fails on any change
# to an inventoried file (every source and netlist is re-hashed).
attest1()       { "$KLT" signoff --attest 1 --inventory "$INV1" -o "$ITEM1" --format json >/dev/null; }
attest1_check() { "$KLT" signoff --attest 1 --inventory "$INV1" --check "$ITEM1" --format json >"$tmp/s1.json"; }
# The inventory is derived from design/ and the BLOCKS rows of design/netlist.sh
# (design/tools/item1_inventory.py), never edited: --write rewrites it, and the
# check byte-compares it like the records below, so a design source nothing
# lists fails here instead of passing unattested.
inventory1() { python3 -I design/tools/item1_inventory.py >"$tmp/i1.json"; }
# Signoff grades a cited LVS report by its verdict and GDS hash. It does not
# notice that the schematic export moved after the comparison, so ask klt lvs.
# Report paths are relative to the report's own directory.
lvs_fresh() {
  local report reports bad=0
  reports="$(python3 -I -c '
import json, sys
for entry in json.load(open(sys.argv[1]))["evidence"].values():
    for ref in entry if isinstance(entry, list) else [entry]:
        if ref["file"].endswith("lvs_report.json"):
            print(ref["file"])' "$M/sg13g2-dll.json" | sort -u)" || return 1
  for report in $reports; do
    if ! (cd "$(dirname "$report")" && "$ROOT/$KLT" lvs --check "$(basename "$report")") >"$tmp/lvs.txt" 2>&1; then
      echo "DRIFT: $report no longer describes its layout and netlist; rerun LVS, or withdraw the citation from $M/sg13g2-dll.json" >&2
      cat "$tmp/lvs.txt" >&2
      bad=1
    fi
  done
  return $bad
}
pin1()      { python3 -I scripts/pin_evidence.py "$M/sg13g2-dll.json" 1 "$INV1"; }

if [ "${1:-}" = "--write" ]; then
  lvs_fresh || exit 1
  attest $M/evidence/item-10-repo-hygiene.json
  inventory1 || { echo "design/tools/item1_inventory.py exited $? ($INV1 not regenerated)" >&2; exit 1; }
  cp "$tmp/i1.json" "$INV1"
  attest1 || { echo "klt signoff --attest 1 exited $? ($ITEM1 not regenerated)" >&2; exit 1; }
  pin1 || { echo "scripts/pin_evidence.py exited $? ($M/sg13g2-dll.json not re-pinned)" >&2; exit 1; }
  grade  $M/sg13g2-dll.signoff.json
  exit 0
fi
attest "$tmp/e.json"; grade "$tmp/s.json"
inventory1 || { echo "design/tools/item1_inventory.py exited $? ($INV1 not generated)" >&2; exit 1; }
rc=0
lvs_fresh || rc=1
if ! attest1_check; then
  echo "DRIFT: $ITEM1 is stale; run scripts/check-signoff.sh --write and commit" >&2
  python3 -m json.tool "$tmp/s1.json" 2>&1 | head -40 >&2
  rc=1
fi
for p in "i1.json $INV1" "e.json $M/evidence/item-10-repo-hygiene.json" "s.json $M/sg13g2-dll.signoff.json"; do
  set -- $p
  if ! cmp -s "$tmp/$1" "$2"; then
    echo "DRIFT: $2 is stale; run scripts/check-signoff.sh --write and commit" >&2
    diff <(python3 -m json.tool "$tmp/$1") <(python3 -m json.tool "$2") >&2
    rc=1
  fi
done
[ $rc -eq 0 ] && echo "signoff records are fresh"
exit $rc
