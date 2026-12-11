#!/usr/bin/env bash
# run.sh -- post-layout Monte Carlo spacing bench (see README.md). Requests go through
# `klt sim` monte_carlo; no local fallback, and a failed submit fails the run.
# Env: MCSPACING_CAPACITY_WAIT_S (default 600), MCSPACING_MAX_JOBS, MCSPACING_RESULTS_DIR, MCSPACING_BUILD_ONLY=1,
#      MCSPACING_CONFIRM_UNITS=<n> (a grid above 60 units is refused without it),
#      MCSPACING_MC_N=<n> (draws per corner; default the bench's), MCSPACING_MC_CORNERS=<tag,tag> (default every
#      corner of bench.json), MCSPACING_MC_NO_CONTROL=1 (no negative control). A one-draw probe of the tt corner is
#      MCSPACING_MC_N=1 MCSPACING_MC_CORNERS=tt MCSPACING_MC_NO_CONTROL=1.
#      MCSPACING_DELAY_RANGE=1 runs the open-loop delay-range probe instead (delay_range.py; see README.md), with the
#      schematic DUT beside it as a control: MCSPACING_DELAY_RANGE_CORNERS=<section,section> (default all three),
#      MCSPACING_DELAY_RANGE_NO_CONTROL=1 (no control).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
H="${HERE}/../harness"
# shellcheck source=/dev/null
source "${H}/preflight.sh"
sim_preflight
out="${MCSPACING_RESULTS_DIR:-${HERE}/results/$(date -u +%Y%m%dT%H%M%SZ)}"
if [[ -n "${MCSPACING_DELAY_RANGE:-}" ]]; then
  dr=()
  [[ -z "${MCSPACING_DELAY_RANGE_CORNERS:-}" ]] || dr+=(--corners "${MCSPACING_DELAY_RANGE_CORNERS}")
  [[ -z "${MCSPACING_DELAY_RANGE_NO_CONTROL:-}" ]] || dr+=(--no-control)
  python3 -I "${HERE}/delay_range.py" build "${HERE}" "${out}" "${HERE}/dut.json" "${H}/../dut/dll_top.json" \
      --osdi-dir "${SG13G2_OSDI_DIR}" "${dr[@]}"
  if [[ -n "${MCSPACING_BUILD_ONLY:-}" ]]; then
    echo "run.sh: delay-range requests built in ${out} (MCSPACING_BUILD_ONLY, nothing submitted)" >&2
    exit 0
  fi
  rc=0
  for req in "${out}"/requests/*.request.json; do
    tag="$(basename "${req}" .request.json)"
    sim_submit "${out}" "${tag}" "${req}" --backend batch --wait-for-capacity "${MCSPACING_CAPACITY_WAIT_S:-600}" || rc=$?
  done
  python3 -I "${HERE}/delay_range.py" summarize "${out}" || rc=$?
  exit "${rc}"
fi
mc=()
[[ -z "${MCSPACING_MC_N:-}" ]] || mc+=(--mc-n "${MCSPACING_MC_N}")
[[ -z "${MCSPACING_MC_CORNERS:-}" ]] || mc+=(--mc-corners "${MCSPACING_MC_CORNERS}")
[[ -z "${MCSPACING_MC_NO_CONTROL:-}" ]] || mc+=(--mc-no-control)
python3 -I "${H}/dllbench.py" build "${HERE}" "${out}" --dut "${HERE}/dut.json" \
    --f0 1e9 --tol 0.02 --pmax-mw 5 --osdi-dir "${SG13G2_OSDI_DIR}" "${mc[@]}"
if [[ -n "${MCSPACING_BUILD_ONLY:-}" ]]; then
  echo "run.sh: requests built in ${out} (MCSPACING_BUILD_ONLY, nothing submitted)" >&2
  exit 0
fi
units="$(python3 -I - "${out}" <<'PY'
import json, sys, glob
t = 0
for p in glob.glob(sys.argv[1] + "/requests/*.request.json"):
    t += json.load(open(p))["monte_carlo"]["n"]
print(t)
PY
)"
if [[ "${units}" -gt 60 && "${MCSPACING_CONFIRM_UNITS:-}" != "${units}" ]]; then
  echo "run.sh: REFUSED -- ${units} extracted-netlist units (each tens of minutes or more on the fleet). Set MCSPACING_CONFIRM_UNITS=${units}." >&2
  exit 2
fi
backend=(--backend batch)
[[ -z "${MCSPACING_MAX_JOBS:-}" ]] || backend+=(--max-concurrent-jobs "${MCSPACING_MAX_JOBS}")
rc=0
for req in "${out}"/requests/*.request.json; do
  tag="$(basename "${req}" .request.json)"
  sim_submit "${out}" "${tag}" "${req}" "${backend[@]}" --wait-for-capacity "${MCSPACING_CAPACITY_WAIT_S:-600}" || rc=$?
done
python3 -I "${HERE}/summarize.py" "${out}" || rc=$?
exit "${rc}"
