#!/usr/bin/env bash
# Submit-only loop for the #477 probe units (issue #477). Re-running the same
# klt sim --submit-only command reuses the shard map under -o and submits only
# the shards not yet launched. Logs klt's own receipt per attempt.
set -u
cd "$(dirname "$0")/.." || exit 1
log=artifacts/submit-attempts.txt
deadline=$(( $(date +%s) + ${1:-4500} ))
tags="tt_s1 tt_s5b tt_s3 ff_s3 ff_s2"
while [ "$(date +%s)" -lt "$deadline" ]; do
  pending=0
  for tag in $tags; do
    if [ -f "artifacts/$tag.launched" ]; then continue; fi
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) attempt for $tag" >> "$log"
    klt sim "requests/$tag.request.json" --backend batch --wait-for-capacity 600 \
      --submit-only --format json -o "artifacts/$tag" > "artifacts/$tag.receipt.json" 2>> "$log"
    rc=$?
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) rc=$rc for $tag" >> "$log"
    if [ "$rc" -eq 0 ] && jq -e '.job_id' "artifacts/$tag.receipt.json" >/dev/null 2>&1; then
      date -u +%Y-%m-%dT%H:%M:%SZ > "artifacts/$tag.launched"
    else
      pending=$((pending + 1))
    fi
  done
  [ "$pending" -eq 0 ] && { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) all launched" >> "$log"; exit 0; }
  sleep 20
done
echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) deadline, $pending still pending" >> "$log"
exit 1
