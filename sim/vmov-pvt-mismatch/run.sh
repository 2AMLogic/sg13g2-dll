#!/usr/bin/env bash
# Stage a fresh campaign phase, preserve every submit outcome, then account for the draws.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$here/../harness/preflight.sh"
mode="${1:?usage: run.sh MODE NEW_DIRECTORY [LIMITING_JSON | ORIGINAL_MC_DIRECTORY]}"
out="${2:?missing new result directory}"
stage_args=()
evaluate_args=()
backend=(--backend batch --wait-for-capacity 600)
case "$mode" in
  smoke) backend=(--backend local) ;;
  nominal) evaluate_args=(--limiting-output "$out/limiting.json") ;;
  passive)
    if [[ -n "${3:-}" ]]; then stage_args=(--limiting "$3"); fi
    ;;
  repeat) evaluate_args=(--repeat-of "${3:?repeat needs the original mismatch run directory}") ;;
  mismatch|control) ;;
  *) echo "unknown characterization mode: $mode" >&2; exit 2 ;;
esac
sim_preflight
python3 -I "$here/probe.py" "$mode" "$out" "${stage_args[@]}"
rc=0
for request in "$out"/requests/*.json; do
  tag="$(basename "$request" .json)"
  sim_submit "$out" "$tag" "$request" "${backend[@]}" || rc=$?
done
python3 -I "$here/evaluate.py" "$out" "${evaluate_args[@]}" > "$out/evaluation.json" || rc=$?
exit "$rc"
