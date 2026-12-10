#!/usr/bin/env bash
# run.sh -- #357 delay-closure probe: candidate delay cells, open loop, REF -> tap delay vs VCTRL,
# at the reduced_set corners (one `klt sim` request, 3 units -> batch fleet, no local fallback).
# Simulated, never measured; results are append-only under results/<UTC stamp>/.
#   design/netlist.sh && sim/delay-closure/run.sh [candidates.json]
# Env: DC_CAPACITY_WAIT_S (default 600), DC_RESULTS_DIR
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SIM_DIR="$(cd "${HERE}/.." && pwd)"
DESIGN_DIR="$(cd "${SIM_DIR}/../design" && pwd)"
# shellcheck source=/dev/null
source "${SIM_DIR}/harness/preflight.sh"
sim_preflight
"${DESIGN_DIR}/netlist.sh" --check
CANDS="${1:-${HERE}/candidates.json}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="${DC_RESULTS_DIR:-${HERE}/results/${STAMP}}"
mkdir -p "${OUT}/decks" "${OUT}/requests"
[[ ! -e "${OUT}/record.md" ]] || { echo "run.sh: FAIL -- ${OUT} exists; results are append-only." >&2; exit 3; }
cp "${CANDS}" "${OUT}/candidates.json"
cp "${SIM_DIR}/corners.json" "${OUT}/"
python3 -I "${HERE}/make_deck.py" "${DESIGN_DIR}/netlist/dll_top.spice" "${CANDS}" \
    "${OUT}/decks/closure.spice" "${OUT}/requests/closure.base.request.json" \
    "${SIM_DIR}/dll-top-smoke/requests/dll.base.request.json"
sed -i "s#@OSDI_DIR@#${SG13G2_OSDI_DIR}#g; s#\"netlist\": \"[^\"]*\"#\"netlist\": \"../decks/closure.spice\"#" \
    "${OUT}/requests/closure.base.request.json"
python3 -I "${SIM_DIR}/harness/gridspec.py" "${OUT}/requests/closure.base.request.json" \
    -o "${OUT}/requests/closure.request.json" --reduced-set-passives
rc=0
sim_submit "${OUT}" closure "${OUT}/requests/closure.request.json" --wait-for-capacity "${DC_CAPACITY_WAIT_S:-600}" || rc=$?
python3 -I "${HERE}/summarize.py" "${OUT}" "${rc}" || exit $?
