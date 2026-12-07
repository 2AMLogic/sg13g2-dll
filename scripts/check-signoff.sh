#!/usr/bin/env bash
# Re-run the T1 signoff and byte-compare with the committed records.
#   scripts/check-signoff.sh          # check (CI)
#   scripts/check-signoff.sh --write  # regenerate the records
# `klt signoff --manifest` exits 0 (all met) or 3 (some unmet); both are clean runs.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
KLT=scripts/klt.sh
M=manifests
ITEM1=$M/evidence/item-1-design-sources.json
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
attest1()       { "$KLT" signoff --attest 1 --inventory $M/item-1-design-sources.json -o "$ITEM1" --format json >/dev/null; }
attest1_check() { "$KLT" signoff --attest 1 --inventory $M/item-1-design-sources.json --check "$ITEM1" --format json >"$tmp/s1.json"; }

if [ "${1:-}" = "--write" ]; then
  attest $M/evidence/item-10-repo-hygiene.json
  attest1 || { echo "klt signoff --attest 1 exited $? ($ITEM1 not regenerated)" >&2; exit 1; }
  grade  $M/sg13g2-dll.signoff.json
  exit 0
fi
attest "$tmp/e.json"; grade "$tmp/s.json"
rc=0
if ! attest1_check; then
  echo "DRIFT: $ITEM1 is stale; run scripts/check-signoff.sh --write and commit" >&2
  python3 -m json.tool "$tmp/s1.json" 2>&1 | head -40 >&2
  rc=1
fi
for p in "e.json $M/evidence/item-10-repo-hygiene.json" "s.json $M/sg13g2-dll.signoff.json"; do
  set -- $p
  if ! cmp -s "$tmp/$1" "$2"; then
    echo "DRIFT: $2 is stale; run scripts/check-signoff.sh --write and commit" >&2
    diff <(python3 -m json.tool "$tmp/$1") <(python3 -m json.tool "$2") >&2
    rc=1
  fi
done
[ $rc -eq 0 ] && echo "signoff records are fresh"
exit $rc
