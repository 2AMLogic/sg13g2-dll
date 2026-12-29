"""Stage #389's pin-lead refinement from the archived tap-buffer deck and requests."""

import argparse
import json
import shutil
from pathlib import Path

ARCHIVE = Path(__file__).resolve().parent / "results/20261210T233500Z-tapbuf-setup"


def stage(out, osdi_dir):
    out.mkdir(parents=True, exist_ok=False)
    shutil.copytree(ARCHIVE / "decks", out / "decks")
    requests = out / "requests"
    requests.mkdir()

    # VLEAD is in ns. Separate the fractional nominal points because the
    # runner formats this axis to three decimal places in its corner IDs.
    cases = [
        ("ss-below", "fine", "mos_ss", [264.02]),
        ("ss-above", "fine", "mos_ss", [264.12]),
        # 265 ps replays an archived point on every draw. The other leads
        # fill the source intervals containing the 18 unresolved pin targets.
        ("ss-mc", "mc", "mos_ss_mismatch",
         [254, 257, 258, 259, 261, 262, 263, 264, 265, 266, 267, 268]),
        ("ss-control", "mc", "mos_ss", [260, 270]),
        ("sf", "fine", "mos_sf", range(100, 351, 10)),
    ]
    for name, template, process, source_ps in cases:
        original = ARCHIVE / "requests" / f"setup_tapbuf_ss_{template}.request.json"
        request = json.loads(original.read_text())
        del request["_comment"]
        request["corners"]["process"] = [process]
        request["corners"]["supply_v"] = {
            "Vdd": [1.08] * len(source_ps),
            "VLEAD": [ps / 1000 for ps in source_ps],
        }
        # A successful low capture can have no b_up rise. Its settled
        # voltage and the two pin crossings are the scoring measurements.
        request["measurements"] = [m for m in request["measurements"] if m["name"] != "t_bup_r"]
        options = request["options"]
        options["osdi_preload"] = [str(osdi_dir.resolve() / Path(p).name) for p in options["osdi_preload"]]
        options["timeout_s"] = 30
        request["backend"] = "batch"
        request["batch"] = {"max_units_per_job": 96, "capacity_wait_s": 600}
        (requests / f"{name}.request.json").write_text(json.dumps(request, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new run directory for the deck and requests")
    parser.add_argument("--osdi-dir", type=Path, required=True, help="OSDI directory of the pinned SG13G2 install")
    args = parser.parse_args()
    stage(args.out, args.osdi_dir)
