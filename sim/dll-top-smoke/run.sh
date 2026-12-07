#!/usr/bin/env bash
# run.sh -- dll_top smoke bench (issue #58): the closed-loop start-up of the
# committed design/netlist/dll_top.spice at 1 GHz, over the reduced_set corners
# of sim/corners.json (read by the harness, never restated here). One `klt sim`
# request (3 units -> batch fleet; NO local fallback: a failed submit fails the
# run). The gates are in summarize.py. Results are simulated, never measured,
# and append-only.
#
#   design/netlist.sh && sim/dll-top-smoke/run.sh
#
# Env: DT_BACKEND          backend override. Leave unset for the fleet; `local`
#                         is for a ONE-corner debug probe (pass DT_CORNERS too)
#      DT_CORNERS          comma list of reduced_set sections to run (default all);
#                         an empty value is refused, not read as all
#      DT_CAPACITY_WAIT_S  wait for fleet capacity (default 600)
#      DT_RESULTS_DIR      results directory for this invocation
# Exit: 0 every gate passed at every corner, 3 missing prerequisite,
#       6 a gate failed, 1 a harness fault (record.md says which).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SIM_DIR="$(cd "${HERE}/.." && pwd)"
DESIGN_DIR="$(cd "${SIM_DIR}/../design" && pwd)"
# shellcheck source=/dev/null
source "${SIM_DIR}/harness/preflight.sh"
sim_preflight
"${DESIGN_DIR}/netlist.sh" --check

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="${DT_RESULTS_DIR:-${HERE}/results/${STAMP}}"
sim_stage_inputs "${HERE}" "${OUT}" requests
{ cat "${DESIGN_DIR}/netlist/dll_top.spice"; cat "${HERE}/decks/dll_body.spice"; } \
    > "${OUT}/decks/dll_1GHz.spice"
# the corner source itself, so a result directory still states what it ran at
cp "${SIM_DIR}/corners.json" "${OUT}/"

# Corners: the reduced set's own entries (never restated here), as one units
# list in one request -- gridspec stays the one reader of sim/corners.json --
# with the passive sections every corner of this design needs added beside each
# MOS section (the rppd ladder and low-pass, the MIM loop capacitor), per
# sim/corners.json whose corner axes are MOS x supply x temperature only.
#
# DT_CORNERS: unset or `all` selects every reduced_set corner (the bare flag);
# any other value, an empty one included, is forwarded as the quoted section
# list, so an empty value fails before submission (gridspec exits 2 and writes
# nothing) rather than being read as `all`.
PASSIVES_ARGS=(--reduced-set-passives)
if [[ -n "${DT_CORNERS+set}" && "${DT_CORNERS}" != "all" ]]; then
  PASSIVES_ARGS=("--reduced-set-passives=${DT_CORNERS}")
fi
python3 -I "${SIM_DIR}/harness/gridspec.py" "${OUT}/requests/dll.base.request.json" \
    -o "${OUT}/requests/dll.request.json" "${PASSIVES_ARGS[@]}"

# The fleet's capacity wait applies to batch submits only (klt refuses it with
# another backend); a local one-corner probe runs at once.
BACKEND_ARGS=()
CAPACITY_ARGS=(--wait-for-capacity "${DT_CAPACITY_WAIT_S:-600}")
if [[ -n "${DT_BACKEND:-}" ]]; then
  BACKEND_ARGS=(--backend "${DT_BACKEND}")
  [[ "${DT_BACKEND}" != "local" ]] || CAPACITY_ARGS=()
fi
rc=0
sim_submit "${OUT}" dll "${OUT}/requests/dll.request.json" \
    "${BACKEND_ARGS[@]}" "${CAPACITY_ARGS[@]}" || rc=$?
python3 -I "${HERE}/summarize.py" "${OUT}" "${rc}" || exit $?
echo "run.sh: PASS -- ${OUT}/record.md" >&2
