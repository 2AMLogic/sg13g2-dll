"""Reduce the #509 mismatch reports with the archived #389 reducer (mc_tab.py).

One report (mm_a) is a partial collection: its shard 0 never launched. A source
lead at which any of its units never ran is dropped whole from that report; the
same leads are rerun in full in mm_d. Every check in mc_tab.py still applies to
what is left. The pre-#509 refinement reports are not pooled: their worker
ngspice build shares no source lead with the original grid.
"""

import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ARCHIVE_DIR = HERE.parent / "20261210T233500Z-tapbuf-setup"
sys.path.insert(0, str(ARCHIVE_DIR))
import mc_tab


def complete_leads(path, tmp):
    """Return `path`, or a copy without the source leads that have unrun units."""
    report = json.loads(path.read_text())
    unrun = {u["supply_v"]["VLEAD"] for u in report["corners"] if u.get("engine_exit_code") is None}
    if not unrun:
        return path
    report["corners"] = [u for u in report["corners"] if u["supply_v"]["VLEAD"] not in unrun]
    print(f"{path.parent.name}: dropped incomplete source lead(s) (ns) {sorted(unrun)}")
    report["corner_count"] = len(report["corners"])  # rollup of what is left
    # The merged envelope records no build once a shard is missing; take it from
    # the collected shards' own records, which must agree.
    builds = {s["worker_environment"]["simulator"]["binary_sha256"]
              for s in report["environment"]["remote"]["fleet"] if s}
    if len(builds) != 1:
        raise ValueError(f"{path}: collected shards ran different ngspice builds: {builds}")
    report["environment"]["engine_build"] = {"binary_sha256": builds.pop()}
    out = Path(tmp) / f"{path.parent.name}.json"
    out.write_text(json.dumps(report))
    return out


with tempfile.TemporaryDirectory() as tmp:
    paths = [complete_leads(p, tmp) for p in sorted(HERE.glob("out/setup_tapbuf_mm_*/report.json"))]
    sys.argv = ["mc_tab.py", *map(str, paths)]
    mc_tab.main()
