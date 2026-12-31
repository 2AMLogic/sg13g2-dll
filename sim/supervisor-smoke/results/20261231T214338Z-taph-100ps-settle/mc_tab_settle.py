"""Pool the original grid, the #509 baseline reports and the settling run at 100 ps.

All identity, seed, PVT and cross-build checks are those of the archived #389
reducer (mc_tab.py), which always reads the original grid first. Run with
`python3 -I mc_tab_settle.py` from any directory.

Crossing precision: the reports give each crossing to six significant digits,
so a TAPH fall near 1.4 ns is resolved to 0.01 ps (+/-0.005 ps). The REF rise
is the ideal source edge at 1.515 ns. A pin lead printed as 100.00 ps decides
nothing; 100.01 ps is above 100 ps and 99.99 ps is below it.
"""

from collections import Counter
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent
GRID_DIR = RESULTS / "20261210T233500Z-tapbuf-setup"
BASE = RESULTS / "20261229T193656Z-taph-100ps"
sys.path.insert(0, str(GRID_DIR))
import mc_tab


def complete_leads(path, tmp):
    """Return `path`, or a copy without the source leads that have unrun units.

    Same rule as mc_tab_509.py: the baseline's mm_a shard 0 never launched, and
    its three source leads are rerun in full in mm_d.
    """
    report = json.loads(path.read_text())
    unrun = {u["supply_v"]["VLEAD"] for u in report["corners"] if u.get("engine_exit_code") is None}
    if not unrun:
        return path
    if path.parent.name != "setup_tapbuf_mm_a":
        raise ValueError(f"{path}: has units that never ran")
    report["corners"] = [u for u in report["corners"] if u["supply_v"]["VLEAD"] not in unrun]
    report["corner_count"] = len(report["corners"])
    builds = {s["worker_environment"]["simulator"]["binary_sha256"]
              for s in report["environment"]["remote"]["fleet"] if s}
    if len(builds) != 1:
        raise ValueError(f"{path}: collected shards ran different ngspice builds: {builds}")
    report["environment"]["engine_build"] = {"binary_sha256": builds.pop()}
    out = Path(tmp) / f"{path.parent.name}.json"
    out.write_text(json.dumps(report))
    return out


def main():
    with tempfile.TemporaryDirectory() as tmp:
        paths = [complete_leads(p, tmp) for p in sorted(BASE.glob("out/setup_tapbuf_mm_*/report.json"))]
        paths.append(HERE / "out/settle/report.json")
        draws, missing_replays = mc_tab.read_draws([mc_tab.ARCHIVE, *paths])
    if missing_replays:
        raise ValueError(f"cross-build replay unverified for {missing_replays}")
    counts = Counter()
    print("draw  last stale-high (ps)  first low-capture (ps)  width (ps)  at 100 ps")
    for index, points in sorted(draws.items()):
        last_fail, first_pass, result = mc_tab.bracket(points)
        counts[result] += 1
        print(f"{index:4}  {last_fail:20.2f}  {first_pass:22.2f}  {first_pass - last_fail:10.2f}  {result}")
    print(f"At 100 ps ({len(draws)} draws, seed 20261211, simulated): {counts['fail']} fail, "
          f"{counts['pass']} pass, {counts['unresolved']} unresolved")


if __name__ == "__main__":
    main()
