#!/usr/bin/env bash
# Attach to every launched #477 probe job that has no envelope yet, until
# all five envelopes exist (issue #477). Each attach waits for its job.
set -u
cd "$(dirname "$0")/.." || exit 1
deadline=$(( $(date +%s) + ${1:-5400} ))
while [ "$(date +%s)" -lt "$deadline" ]; do
  missing=0
  for tag in tt_s1 tt_s5b tt_s3 ff_s3 ff_s2; do
    [ -f "artifacts/$tag.launched" ] || { missing=$((missing + 1)); continue; }
    [ -f "$tag.envelope.json" ] && continue
    job=$(jq -er '.job_id' "artifacts/$tag.receipt.json") || { missing=$((missing + 1)); continue; }
    if [ -f "artifacts/$tag.attaching" ] && kill -0 "$(cat "artifacts/$tag.attaching")" 2>/dev/null; then continue; fi
    ( klt sim "requests/$tag.request.json" --backend batch --attach "$job" \
        -o "artifacts/$tag" --report-out "$tag.envelope.json" > "artifacts/$tag.attach.log" 2>&1; echo $? > "artifacts/$tag.attach.rc" ) &
    echo $! > "artifacts/$tag.attaching"
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) attaching $tag to $job" >> artifacts/attach-attempts.txt
  done
  n=$(ls tt_s1.envelope.json tt_s5b.envelope.json tt_s3.envelope.json ff_s3.envelope.json ff_s2.envelope.json 2>/dev/null | wc -l)
  [ "$n" -eq 5 ] && { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) all five collected" >> artifacts/attach-attempts.txt; exit 0; }
  sleep 30
done
exit 1
