#!/usr/bin/env bash
# run.sh -- post-layout Monte Carlo spacing bench (see README.md). Requests go through
# `klt sim` monte_carlo; no local fallback, and a failed submit fails the run.
# Env: MCSPACING_CAPACITY_WAIT_S (default 600), MCSPACING_MAX_JOBS, MCSPACING_RESULTS_DIR, MCSPACING_BUILD_ONLY=1,
#      MCSPACING_CONFIRM_UNITS=<n> (a grid above 60 units is refused without it).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
H="${HERE}/../harness"
# shellcheck source=/dev/null
source "${H}/preflight.sh"
sim_preflight
out="${MCSPACING_RESULTS_DIR:-${HERE}/results/$(date -u +%Y%m%dT%H%M%SZ)}"
python3 -I "${H}/dllbench.py" build "${HERE}" "${out}" --dut "${HERE}/dut.json" \
    --f0 1e9 --tol 0.02 --pmax-mw 5 --osdi-dir "${SG13G2_OSDI_DIR}"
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
backend=()
[[ -z "${MCSPACING_MAX_JOBS:-}" ]] || backend+=(--max-concurrent-jobs "${MCSPACING_MAX_JOBS}")
rc=0
for req in "${out}"/requests/*.request.json; do
  tag="$(basename "${req}" .request.json)"
  tag="${tag#f100_}"
  sim_submit "${out}" "f100_${tag}" "${req}" "${backend[@]}" --wait-for-capacity "${MCSPACING_CAPACITY_WAIT_S:-600}" || rc=$?
done
python3 -I "${HERE}/summarize.py" "${out}" || rc=$?
exit "${rc}"
