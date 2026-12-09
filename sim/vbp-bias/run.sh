#!/usr/bin/env bash
# run.sh -- vbp_gen DC transfer (issue #356): VBP against VDD - VCTRL over the sweep interval of
# spec/decisions/0021-delay-line-pmos-head-bias.md, at the reduced_set corners of sim/corners.json
# (read by the harness, never restated here). One `klt sim` request (3 units -> batch fleet; NO
# local fallback: a failed submit fails the run). Simulated, never measured; results append-only.
#
#   design/netlist.sh && sim/vbp-bias/run.sh
#
# Env: VB_BACKEND, VB_CAPACITY_WAIT_S (default 600), VB_RESULTS_DIR
# Exit: 0 pass, 3 missing prerequisite, 6 a criterion failed or the run is NOT-RUN.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SIM_DIR="$(cd "${HERE}/.." && pwd)"
DESIGN_DIR="$(cd "${SIM_DIR}/../design" && pwd)"
# shellcheck source=/dev/null
source "${SIM_DIR}/harness/preflight.sh"
sim_preflight
"${DESIGN_DIR}/netlist.sh" --check

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="${VB_RESULTS_DIR:-${HERE}/results/${STAMP}}"
sim_stage_inputs "${HERE}" "${OUT}" requests
{ cat "${DESIGN_DIR}/netlist/vbp_gen.spice"; cat "${HERE}/decks/vbp_body.spice"; } > "${OUT}/decks/vbp_bench.spice"
# the corner source itself, so a result directory still states what it ran at
cp "${SIM_DIR}/corners.json" "${OUT}/"
# corners from sim/corners.json reduced_set, with the passive sections the cell's rppd resistors
# and MIM capacitor need beside each MOS section
python3 -I "${SIM_DIR}/harness/gridspec.py" "${OUT}/requests/vbp.base.request.json" \
    -o "${OUT}/requests/vbp.request.json" --reduced-set-passives

BACKEND_ARGS=()
CAPACITY_ARGS=(--wait-for-capacity "${VB_CAPACITY_WAIT_S:-600}")
if [[ -n "${VB_BACKEND:-}" ]]; then
  BACKEND_ARGS=(--backend "${VB_BACKEND}")
  [[ "${VB_BACKEND}" != "local" ]] || CAPACITY_ARGS=()
fi
rc=0
sim_submit "${OUT}" vbp "${OUT}/requests/vbp.request.json" \
    "${BACKEND_ARGS[@]}" "${CAPACITY_ARGS[@]}" || rc=$?
python3 -I "${HERE}/summarize.py" "${OUT}" "${rc}" || exit $?
echo "run.sh: PASS -- ${OUT}/record.md" >&2
