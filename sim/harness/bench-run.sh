# Source me:  source sim/harness/bench-run.sh
#
# Shared runner for the DLL row benches (issue #28). A bench's run.sh sources
# this file and calls `bench_main "<bench dir>"`.
#
# Builds the bench's grid requests through sim/harness/dllbench.py and
# gridspec.py, submits each through `klt sim` (the host daemon's KLT_SIM_BACKEND
# routes multi-unit requests to the batch fleet; there is NO local fallback, a
# failed submit fails the run), then grades the envelopes into record.md.
# Nothing here launches ngspice.
#
# Env: BENCH_DUT        DUT descriptor (default sim/dut/dll_top.json, the item-1 netlist;
#                       sim/standin/dut.json is the behavioural stand-in)
#      BENCH_F0_HZ      column frequency: 1e9 target (default), 5e8 fallback, 2e9 stretch
#      BENCH_TOL        phase tolerance as a fraction of T (default 0.02)
#      BENCH_PMAX_MW    power limit (default 5)
#      BENCH_BACKEND    override klt's own routing (default: unset)
#      BENCH_CAPACITY_WAIT_S   wait for fleet capacity (default 900)
#      BENCH_MAX_JOBS   cap on the fleet jobs of a split grid that are in flight at once
#                       (default: none; a DUT with a per-unit bound is split to one unit per job)
#      BENCH_MAX_UNITS  with a DUT that carries a per-unit bound, a grid above this many units
#                       (default 60) is refused before the first submit unless BENCH_CONFIRM_UNITS
#                       names the grid's exact unit count: each unit is a fleet job of tens of
#                       minutes (false-lock on dll_top is 1575)
#      BENCH_CONFIRM_UNITS=<n>  the acknowledgement BENCH_MAX_UNITS asks for
#      BENCH_RESULTS_DIR       default <bench>/results/<UTC stamp>
#      BENCH_BUILD_ONLY=1      build the requests, submit nothing
#      BENCH_REDUCED_SET=1     fast-iteration form: the reduced_set corners of sim/corners.json
#                       at f0, from the bench's reduced_states. Never a recorded spec result.
# Exit: 0 pass; 1 harness fault (diagnostic, missing envelope, axis not applied,
#       or a corner the simulator ERRORED on); 2 a grid over BENCH_MAX_UNITS
#       without BENCH_CONFIRM_UNITS, nothing submitted; 3 missing prerequisite;
#       6 harness fine but no pass verdict -- a corner FAILED its limits, or the
#       row is NOT GRADED on this DUT; record.md says which.
# shellcheck shell=bash

_BENCH_HARNESS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

bench_main() {
  local bench="$1"
  bench="$(cd "${bench}" && pwd)"
  # shellcheck source=/dev/null
  source "${_BENCH_HARNESS_DIR}/preflight.sh"
  sim_preflight
  local stamp out rc=0 tag req
  local reduced=()
  [[ -z "${BENCH_REDUCED_SET:-}" ]] || reduced=(--reduced-set)
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  out="${BENCH_RESULTS_DIR:-${bench}/results/${stamp}}"
  python3 -I "${_BENCH_HARNESS_DIR}/dllbench.py" build "${bench}" "${out}" \
      --dut "${BENCH_DUT:-${_BENCH_HARNESS_DIR}/../dut/dll_top.json}" "${reduced[@]}" \
      --f0 "${BENCH_F0_HZ:-1e9}" --tol "${BENCH_TOL:-0.02}" --pmax-mw "${BENCH_PMAX_MW:-5}" \
      --osdi-dir "${SG13G2_OSDI_DIR}" || exit $?
  if [[ -n "${BENCH_BUILD_ONLY:-}" ]]; then
    echo "run.sh: requests built in ${out} (BENCH_BUILD_ONLY, nothing submitted)" >&2
    return 0
  fi
  # An expensive grid is a deliberate act: with a per-unit bound every unit is
  # its own fleet job, so a large one is refused before the first submit.
  local grid_units bound
  read -r grid_units bound < <(python3 -I "${_BENCH_HARNESS_DIR}/dllbench.py" units "${out}")
  if [[ "${bound}" != "-" && "${grid_units}" -gt "${BENCH_MAX_UNITS:-60}" && "${BENCH_CONFIRM_UNITS:-}" != "${grid_units}" ]]; then
    echo "run.sh: REFUSED -- ${grid_units} units at up to ${bound} s each is ${grid_units} fleet jobs." >&2
    echo "run.sh: set BENCH_CONFIRM_UNITS=${grid_units} to submit them, BENCH_REDUCED_SET=1 for the fast-iteration form, or BENCH_BUILD_ONLY=1 to build only." >&2
    return 2
  fi
  local backend=()
  [[ -z "${BENCH_BACKEND:-}" ]] || backend=(--backend "${BENCH_BACKEND}")
  [[ -z "${BENCH_MAX_JOBS:-}" ]] || backend+=(--max-concurrent-jobs "${BENCH_MAX_JOBS}")
  for req in "${out}"/requests/*.request.json; do
    tag="$(basename "${req}" .request.json)"
    sim_submit "${out}" "${tag}" "${req}" \
        "${backend[@]}" --wait-for-capacity "${BENCH_CAPACITY_WAIT_S:-900}" || rc=$?
  done
  python3 -I "${_BENCH_HARNESS_DIR}/dllbench.py" grade "${bench}" "${out}" || rc=$?
  if [[ ${rc} -ne 0 ]]; then
    echo "run.sh: exit ${rc} -- see ${out}/record.md" >&2
    return "${rc}"
  fi
  echo "run.sh: PASS -- ${out}/record.md" >&2
}
