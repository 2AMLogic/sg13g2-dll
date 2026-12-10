#!/usr/bin/env bash
# layout/build.sh -- rebuild every cell layout, verify the committed GDS
# streams (and flat LVS references) reproduce byte-for-byte, refresh the
# committed klt drc / klt lvs envelopes, and append a run record under
# layout/runs/ (issue #190; the logic leaves and the PFD, issue #366; the
# supervisor, issue #379; the delay line, issue #365; vmov_cmp, issue #377; the lock detector, issue #378; vbp_gen, issue #411; the dll_top assembly, issue #367).
#
# Usage (from anywhere; the script locates the repo root itself):
#   layout/build.sh            rebuild + verify + refresh envelopes
#   layout/build.sh --record   also append the run record
#   LAYOUT_REGEN=1 layout/build.sh   accept a deliberate stream change
#
# Environment: PDK / PDK_ROOT default to ihp-sg13g2 / ~/share/pdk (the same
# resolution sim/pdk.json pins). klt comes from scripts/klt.sh (pinned
# klayout-tools==0.8.0); the wiring pass pins klayout==0.30.13, the engine
# version the pinned klt resolves in this fleet environment.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"
cd "$ROOT"

export PDK="${PDK:-ihp-sg13g2}"
export PDK_ROOT="${PDK_ROOT:-$HOME/share/pdk}"
KLT="${KLT:-scripts/klt.sh}"
GEN="${GEN:-uv run --with klayout==0.30.13 python3}"
# Dependency order: a Block (pfd, delay_line) reads the committed streams of
# the leaves it instantiates, so every leaf is rebuilt first. The #190 cells
# stay first so their streams are unchanged witnesses of the shared flow.
CELLS="loop_filter cp_bias cp
       inv_lv vmov_cmp inv2x_lv inv4x_lv nand2_lv nand2x_lv nand3_lv
       edgedet srlatch srlatch_buf dffr_lv timeout_cnt refmask win_det
       pfd rail_cmp supervisor
       lock_detector
       tap_buffer delay_cell delay_line
       vbp_gen"

record=0
[ "${1:-}" = "--record" ] && record=1

json_from_stdout() {  # strip any uvx install notices before the first '{'
    python3 -c 'import sys; s=sys.stdin.read(); sys.stdout.write(s[s.index("{"):])'
}

# Per-cell run-summary rows, kept in this process's memory: concurrent builds
# never share or delete each other's summary, and a plain build writes
# nothing under layout/runs/.
SUMMARY=()
SCRATCH=""
cleanup() { rm -f ${SCRATCH:+"$SCRATCH"}; }
trap 'cleanup' EXIT

# publish_report <cell> <name> <expected-status> <cmd...>
# Stage the klt envelope in a temp file beside its destination and replace the
# committed report only after the pipeline succeeded, the JSON parses and the
# status is the expected one. On any failure the previous copy is untouched.
publish_report() {
    local cell=$1 name=$2 want=$3; shift 3
    local dest="layout/$cell/${name}_report.json" status
    SCRATCH=$(mktemp "$dest.XXXXXX")
    "$@" 2>/dev/null | json_from_stdout > "$SCRATCH" \
        || { echo "FAIL: $name command failed" >&2; exit 1; }
    # Validate inside Python so the decoded value is compared exactly (shell
    # command substitution would strip a trailing newline from the verdict),
    # and give the validated file the destination's mode before the rename.
    status=$(python3 -c '
import json, os, stat, sys
scratch, want, dest = sys.argv[1:4]
try:
    status = json.load(open(scratch))["status"]
except Exception:
    sys.exit(2)
sys.stderr.write("  %s: %r\n" % (os.path.basename(dest), status))
if not isinstance(status, str) or status != want:
    sys.exit(1)
mode = stat.S_IMODE(os.stat(dest).st_mode) if os.path.exists(dest) else 0o644
os.chmod(scratch, mode)
print(status)
' "$SCRATCH" "$want" "$dest") || {
        rc=$?
        if [ "$rc" = 2 ]; then echo "FAIL: $name report is not valid JSON" >&2
        else echo "FAIL: $name status is not exactly '$want'" >&2; fi
        exit 1
    }
    mv -f "$SCRATCH" "$dest"
    SCRATCH=""
    REPORT_STATUS=$status
}

# verify_reproduces <file> <label>: a committed file must rebuild byte-for-
# byte (LAYOUT_REGEN=1 accepts a deliberate change); an uncommitted one just
# reports its hash.
verify_reproduces() {
    local file=$1 label=$2 built committed
    built=$(sha256sum "$file" | cut -d' ' -f1)
    if git ls-files --error-unmatch "$file" >/dev/null 2>&1; then
        committed=$(git show "HEAD:$file" | sha256sum | cut -d' ' -f1)
        if [ "$built" != "$committed" ] && [ "${LAYOUT_REGEN:-0}" = 1 ]; then
            echo "  $label changed vs HEAD (LAYOUT_REGEN=1; commit it): $built"
        elif [ "$built" != "$committed" ]; then
            echo "FAIL: $file drifted from HEAD" >&2
            echo "  committed $committed" >&2
            echo "  rebuilt   $built" >&2
            exit 1
        else
            echo "  $label reproduces HEAD (sha256 $built)"
        fi
    else
        echo "  $label not yet committed (sha256 $built)"
    fi
}

for cell in $CELLS; do
    echo "== $cell"
    $GEN "layout/$cell/generate.py" >/dev/null

    # A clean-clone rebuild must reproduce each committed stream. Compare
    # against HEAD when the stream is committed; record the fresh hash either
    # way so a first run doubles as the provenance record. A composite leaf
    # also writes its flat LVS reference (layout/flatref.py); it is checked
    # the same way.
    verify_reproduces "layout/$cell/$cell.gds" gds
    if [ -f "layout/$cell/lvs_reference.spice" ]; then
        verify_reproduces "layout/$cell/lvs_reference.spice" "flat lvs reference"
    fi

    $GEN layout/check_psd.py "layout/$cell/$cell.gds"

    publish_report "$cell" drc clean "$KLT" drc --deck sg13g2 --format json "layout/$cell/$cell.gds"
    drc_status=$REPORT_STATUS
    publish_report "$cell" lvs match "$KLT" lvs "layout/$cell/lvs_request.json" --format json
    lvs_status=$REPORT_STATUS

    built=$(sha256sum "layout/$cell/$cell.gds" | cut -d' ' -f1)
    SUMMARY+=("$cell gds=$built drc=$drc_status lvs=$lvs_status")
done

# The top-level assembly (issue #367): placed from the committed netlist and
# the streams built above, so it comes last. Its stream must reproduce like
# every cell's; its DRC envelope (issue #26) must be 'clean' and its LVS
# envelope (issue #27) must be 'match'.
echo "== dll_top"
$GEN layout/dll_top/generate.py >/dev/null
verify_reproduces layout/dll_top/dll_top.gds gds
built=$(sha256sum layout/dll_top/dll_top.gds | cut -d' ' -f1)
publish_report dll_top drc clean "$KLT" drc --deck sg13g2 --format json layout/dll_top/dll_top.gds
drc_status=$REPORT_STATUS
publish_report dll_top lvs match "$KLT" lvs layout/dll_top/lvs_request.json --format json
SUMMARY+=("dll_top gds=$built drc=$drc_status lvs=$REPORT_STATUS")

if [ "$record" = 1 ]; then
    stamp=$(date -u +%Y%m%dT%H%M%SZ)
    dir="layout/runs/$stamp"
    mkdir -p "$dir"
    klt_ver=$("$KLT" version 2>/dev/null | head -1)
    {
        echo "# layout run record $stamp"
        echo
        echo "- repo HEAD: $(git rev-parse HEAD)"
        echo "- klt: $klt_ver (scripts/klt.sh pin)"
        echo "- klayout (wiring): 0.30.13 (\`uv run --with klayout==0.30.13\`)"
        echo "- item-2 attestation (manifests/evidence/item-2-layout.json): klt 0.10.0,"
        echo "  \`uvx --from klayout-tools==0.10.0 klt signoff --attest 2 --input layout/dll_top/dll_top.gds"
        echo "  --generator layout/build.sh --regenerated-hash sha256:<dll_top gds below>\`; the pinned"
        echo "  scripts/klt.sh (0.8.0) grades it but cannot generate it (issue #367)"
        echo "- PDK: $PDK (fetched:0.3.0, sim/pdk.json; root resolved by klt pdk find)"
        echo
        echo "Per-cell evidence: the committed drc_report.json / lvs_report.json"
        echo "next to each GDS are this run's envelopes; the sha256 below binds"
        echo "them to the stream that produced them."
        echo
        printf '%s\n' "${SUMMARY[@]}"
    } > "$dir/record.md"
    echo "run record: $dir/record.md"
fi

echo "OK"
