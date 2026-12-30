#!/usr/bin/env bash
# Attach to every launched #477 TAPH-offset sweep job that has no envelope
# yet (issue #477). Each attach waits for its job.
set -u
cd "$(dirname "$0")/.." || exit 1
deadline=$(( $(date +%s) + ${1:-5400} ))
while [ "$(date +%s)" -lt "$deadline" ]; do
  for tag in sweep-tt sweep-ff; do
    [ -f "artifacts/$tag.launched" ] || continue
    [ -f "$tag.envelope.json" ] && continue
    if [ -f "artifacts/$tag.attaching" ] && kill -0 "$(cat "artifacts/$tag.attaching")" 2>/dev/null; then continue; fi
    job=$(jq -er '.job_id' "artifacts/$tag.receipt.json") || continue
    ( klt sim "requests/$tag.json" --backend batch --attach "$job" \
        -o "artifacts/$tag" --report-out "$tag.envelope.json" > "artifacts/$tag.attach.log" 2>&1; echo $? > "artifacts/$tag.attach.rc" ) &
    echo $! > "artifacts/$tag.attaching"
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) attaching $tag to $job" >> artifacts/attach-attempts.txt
  done
  n=$(ls sweep-tt.envelope.json sweep-ff.envelope.json 2>/dev/null | wc -l)
  [ "$n" -eq 2 ] && { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) both collected" >> artifacts/attach-attempts.txt; exit 0; }
  sleep 30
done
exit 1
