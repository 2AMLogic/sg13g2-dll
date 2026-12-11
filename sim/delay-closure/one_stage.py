#!/usr/bin/env python3
"""Stage the first option-d schematic and its 1 GHz fleet requests in a fresh directory."""
import json
import os
import shutil
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIM = HERE.parent
DESIGN = SIM.parent / "design"
sys.path[:0] = [str(DESIGN / "tools"), str(SIM / "harness"), str(HERE)]
from cells import CELLS
from gridspec import reduced_set_units
from make_deck import CYCLE, subckt_block
from mksch import Cell

# Consumer, pin, public tap, private branch, lumped route C in fF. #434 gives
# the total by tap. In the absence of a branch extraction, split T8 equally.
BRANCHES = [
    ("XSUP", "TAPH", "T4", "t4_sup", 96),
    ("XPFD", "FB",   "T8", "t8_pfd", 51),
    ("XSUP", "TAPN", "T8", "t8_sup", 51),
    ("XLOCK", "TAPN", "T8", "t8_lock", 51),
]


def export_candidate(out):
    """Render the two changed schematics and export their actual hierarchy."""
    design = out / "design"
    design.mkdir()
    for pattern in ("*.sch", "*.sym", "xschemrc"):
        for src in DESIGN.glob(pattern):
            shutil.copyfile(src, design / src.name)

    cell = Cell("delay_cell", "IN:i:l VBP:i:l VBN:i:l OUT:o:r VDD:io:t VSS:io:b",
                "option d, one inverting stage with the 0020 widths")
    cell.mos("MPH1", "p", "6u", "0.13u", D="nh1", G="VBP", S="VDD", B="VDD")
    cell.mos("MP1", "p", "1u", "0.13u", D="OUT", G="IN", S="nh1", B="VDD")
    cell.mos("MN1", "n", "0.5u", "0.13u", D="OUT", G="IN", S="nt1", B="VSS")
    cell.mos("MNT1", "n", "3u", "0.13u", D="nt1", G="VBN", S="VSS", B="VSS")
    (design / "delay_cell.sch").write_text(cell.schematic({}))

    library = {c.name: c for c in CELLS}
    top = deepcopy(library["dll_top"])
    pins = {name: connections for _, name, _, connections in top.items}
    for consumer, pin, tap, branch, _ in BRANCHES:
        if pins[consumer][pin] != tap:
            raise ValueError(f"expected {consumer}.{pin} on {tap}")
        pins[consumer][pin] = branch
        top.sub("XB_" + branch, "tap_buffer", IN=tap, OUT=branch, VDD="VDD", VSS="VSS")
    (design / "dll_top.sch").write_text(top.schematic(library))
    with (design / "xschemrc").open("a") as rc:
        rc.write("\nset XSCHEM_TMP_DIR [file dirname [info script]]\n")
    netlist = out / "dll_top.spice"
    subprocess.run(["klt", "netlist", design / "dll_top.sch", "--block", "--relative-paths", "--rcfile",
                    design / "xschemrc", "-o", netlist], check=True)
    return netlist.read_text()


def write_request(out, name, deck, measurements, analysis, units, timeout):
    smoke = SIM / "dll-top-smoke/requests/dll.base.request.json"
    req = json.loads(smoke.read_text().replace("@OSDI_DIR@", os.environ["SG13G2_OSDI_DIR"]))
    req.pop("_comment")
    req.update(netlist=name + ".spice", backend="batch", measurements=measurements,
               analysis=analysis, corners={"units": units})
    req["options"]["timeout_s"] = timeout
    (out / req["netlist"]).write_text(deck)
    (out / (name + ".request.json")).write_text(json.dumps(req, indent=2) + "\n")


def stage(out):
    out.mkdir(parents=True, exist_ok=False)
    netlist = export_candidate(out)
    top = subckt_block(netlist, "dll_top")
    # Use the exported XDL, XVBP and all four buffered branches. Omit the
    # control circuitry for the same open-loop boundary as decision 0022.
    branch_cards = [line for line in top.splitlines() if line.startswith("XB_")]
    if len(branch_cards) != len(BRANCHES):
        raise ValueError("missing exported branch buffer")
    deck = ["* Option d, open loop with real vbp_gen",
            *(subckt_block(netlist, name) for name in
              ("vbp_ota", "vbp_gen", "delay_cell", "tap_buffer", "delay_line")),
            *(line for line in top.splitlines() if line.startswith(("XDL ", "XVBP "))),
            *branch_cards, "Vss vss 0 0", "Vdd vdd 0 1.2", "Vc vctrl 0 1.2",
            "Vck ckr 0 PULSE(0 1 1n 100p 100p 400p 1n)", "Bref ref 0 V=v(vdd)*v(ckr)",
            "Brefn refn 0 V=v(ref)/v(vdd)"]
    measures = []
    for signal in [f"t{k}" for k in range(9)] + [b for _, _, _, b, _ in BRANCHES]:
        odd = signal in ("t1", "t3", "t5", "t7")
        deck.append(f"Bn_{signal} n_{signal} 0 V=v({signal})/v(vdd)")
        for launch, target in (("rise", "fall" if odd else "rise"), ("fall", "rise" if odd else "fall")):
            name = f"{launch}_{signal}"
            measures.append({"name": name, "unit": "s", "optional": True,
                             "spice": f".meas tran {name} trig v(refn) val=0.5 {launch}={CYCLE} "
                                      f"targ v(n_{signal}) val=0.5 {target}={CYCLE}"})
    deck.extend(f"Cl{k} t{k} 0 20f" for k in range(9))
    deck.extend(f"C_{b} {b} 0 {cap}f" for _, _, _, b, cap in BRANCHES)
    corners = reduced_set_units(SIM / "corners.json")["units"]
    grid = []
    for corner in corners:
        rail = round(1000 * corner["supply_v"]["Vdd"])
        # Include both exact 100 mV margin endpoints and the reset rail.
        for mv in sorted({*range(100, rail - 100, 50), rail - 100, rail}):
            grid.append({**corner, "supply_v": {**corner["supply_v"], "Vc": mv / 1000}})
    write_request(out, "open", "\n".join(deck) + "\n", measures,
                  {"kind": "tran", "args": "20p 7n"}, grid, 50)

    smoke = SIM / "dll-top-smoke"
    req = json.loads((smoke / "requests/dll.base.request.json").read_text())
    body = (smoke / "decks/dll_body.spice").read_text()
    caps = [f"C_{b} xdut.{b} 0 {cap}f" for _, _, _, b, cap in BRANCHES]
    write_request(out, "smoke", netlist + "\n" + body + "\n" + "\n".join(caps) + "\n",
                  req["measurements"], req["analysis"], corners, req["options"]["timeout_s"])


if __name__ == "__main__":
    stage(Path(sys.argv[1]).resolve())
