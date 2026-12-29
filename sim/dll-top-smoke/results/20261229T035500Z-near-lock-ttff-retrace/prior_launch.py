"""Time the latest uniquely traced REF launch before each OVER rise (ff).

Usage: python3 -I prior_launch.py WAVEFORM_SHA256 COLLECTION_DIR > prior_launch.json

Uses `trace.py` beside this file for the loading and pairing, unchanged.
`launches_back` is 0 for the latest REF launch at or before the OVER rise, 1
for the one before it. This is a different quantity from trace.py's
`delay_at_over_rise_ns`, which is null when the latest launch is untraced.
"""

import hashlib
import importlib.util
import json
import sys
from bisect import bisect_right
from pathlib import Path

spec = importlib.util.spec_from_file_location("trace_", Path(__file__).with_name("trace.py"))
tr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tr)

result = {}
for line in Path(sys.argv[1]).read_text().splitlines():
    digest, rel = line.split()
    if "/mos_ff_" not in rel:
        continue
    path = Path(sys.argv[2]) / rel
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        sys.exit(f"hash mismatch: {path}")
    w = tr.load(path)
    t = w["time"]
    ref = tr.crossings(t, w["v(inn)"], 0.5)
    edges, _ = tr.follow(ref, [tr.crossings(t, w[f"v(tn{i})"], 0.5) for i in range(9)])
    delay = dict(edges)
    rows = []
    for x in tr.crossings(t, w["v(xdut.xdut.xsup.over)"], tr.VDD["mos_ff"] / 2):
        latest = k = bisect_right(ref, x) - 1
        while k >= 0 and ref[k] not in delay:
            k -= 1
        rows.append({
            "over_rise_ns": round(x * 1e9, 4),
            "delay_ns": round(delay[ref[k]] * 1e9, 4) if k >= 0 else None,
            "launches_back": latest - k if k >= 0 else None,
        })
    result[path.parent.name] = rows
json.dump(result, sys.stdout, indent=1)
print()
