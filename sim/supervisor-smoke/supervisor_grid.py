"""Reduced-set requests for the supervisor phase sweep and #195 checks."""

import sys
from pathlib import Path

SIM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIM / "harness"))
import gridspec  # noqa: E402


def reduced_units():
    units = gridspec.load_reduced_set(SIM / "corners.json")["units"]
    resistor = next(p for p in gridspec.PASSIVES if p["section"] == "res_typ")
    for unit in units:
        section = unit["process"]
        # The supervisor uses the typical resistor model and short corner IDs.
        process = gridspec.process_bundle(section, [resistor])
        process["name"] = section.removeprefix("mos_")
        unit["process"] = process

    # Preserve the archived request order without filtering new grid entries.
    order = {"ss": 0, "tt": 1, "ff": 2}
    return sorted(units, key=lambda unit: order.get(unit["process"]["name"], len(order)))
