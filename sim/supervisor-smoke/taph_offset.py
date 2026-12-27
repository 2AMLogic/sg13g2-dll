"""Stage the TAPH-offset near-lock sweep (issue #477). Run klt sim on the
emitted request.

The closed-loop probe (sim/dll-top-smoke, results 20261227T180000Z) shows
T4 arriving about 69 ps after half the REF-to-T8 delay, because T0 itself
arrives about 144 ps after REF. This sweep moves only that offset: ideal
30 ps taps as in sim/supervisor-smoke/near_lock.py, TAPN at d and TAPH at
d/2 + OFFSET, on the committed supervisor at tt and ff. Each offset is swept
over the same delays in one transient per corner, ten periods per delay
with an idle tap launch between offset blocks.
"""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE / "results/20261210T201000Z-near-lock"
# Delay of each launched TAPN edge, in ps. TAPH follows at delay / 2 + offset.
DELAYS = [700, 750, 800, 850, 900, 950, 1000, 1800]
OFFSETS = [0, 72]
PERIODS = 10
OFFSET_GAP_PERIODS = 1
CORNERS = {
    "tt": {"sections": ["mos_tt"], "temperature_c": 27, "vdd": 1.2},
    "ff": {"sections": ["mos_ff"], "temperature_c": -40, "vdd": 1.32},
}
NODES = {
    "bup": "xdut.xwin.b_up",
    "aup": "xdut.xwin.a_up",
    "adnn": "xdut.xwin.a_dn_n",
    "over": "xdut.over",
    "set": "xdut.set",
    "rst": "rst",
}


def segments():
    for block, offset in enumerate(OFFSETS):
        first_cycle = block * (len(DELAYS) * PERIODS + OFFSET_GAP_PERIODS)
        for index, delay in enumerate(DELAYS):
            yield first_cycle + index * PERIODS, offset, delay


def tap_source(node, vdd, kind):
    """kind 'tapn' delays by d, 'taph' by d / 2 + offset. Each output edge
    comes from one identifiable REF edge."""
    lines = [f"V{node} {node} 0 PWL(0 0"]
    previous_end = 0
    for start_cycle, offset, delay in segments():
        lead = delay if kind == "tapn" else delay / 2 + offset
        for cycle in range(start_cycle, start_cycle + PERIODS):
            t = 500 + cycle * 1000 + lead
            if t <= previous_end:
                raise ValueError(f"{node}: PWL pulse at {t:g} ps overlaps the previous pulse")
            previous_end = t + 530
            lines.append(
                f"+ {t:.1f}p 0 {t + 30:.1f}p {vdd:g} {t + 500:.1f}p {vdd:g} {t + 530:.1f}p 0"
            )
    lines[-1] += ")"
    return "\n".join(lines)


def stage(out, osdi):
    out.mkdir(parents=True, exist_ok=False)
    (out / "decks").mkdir()
    (out / "requests").mkdir()
    export = (HERE.parents[1] / "design/netlist/supervisor.spice").read_text()
    request = json.loads((ARCHIVE / "requests/sweep.json").read_text())
    request["_comment"] = [
        "#477 TAPH-offset sweep: ideal 30 ps taps, TAPH at d/2 + offset, one",
        "transient per corner (tt, ff). No spec grades. Simulated, never measured.",
    ]
    request["netlist"] = "../decks/sweep.spice"
    request["options"]["osdi_preload"] = [
        str(osdi / Path(path).name) for path in request["options"]["osdi_preload"]
    ]
    plateaus = list(segments())
    request["analysis"]["args"] = f"2p {plateaus[-1][0] + PERIODS}n"
    request["options"]["timeout_s"] = 1800
    units = []
    for name, corner in CORNERS.items():
        vdd = corner["vdd"]
        deck = "\n".join(
            [
                f"* #477. Same 1 GHz launch clock, bias, loads and EN as the #211 probe, at {name}.",
                f"Vdd vdd 0 {vdd:g}",
                f"Vref ref 0 PULSE(0 {vdd:g} 0.5n 30p 30p 0.47n 1n)",
                tap_source("tapn", vdd, "tapn"),
                tap_source("taph", vdd, "taph"),
                f"Ven en 0 PWL(0 0 3n 0 3.1n {vdd:g})",
                f"Vlp lp 0 {0.5 * vdd:g}",
                "Rlp lp vctrl 20k",
                "Cl vctrl 0 0.05p",
                "XDUT ref tapn taph en vctrl refm rst vdd 0 supervisor",
                "Cm refm 0 4f",
            ]
        )
        (out / f"decks/sweep-{name}.spice").write_text(export + "\n" + deck + "\n")
        req = json.loads(json.dumps(request))
        req["netlist"] = f"../decks/sweep-{name}.spice"
        req["corners"] = {
            "process": [
                {
                    "name": name,
                    "sections": [
                        corner["sections"][0],
                        {"lib": "libs.tech/ngspice/models/cornerRES.lib", "section": "res_typ"},
                    ],
                }
            ],
            "temperature_c": [corner["temperature_c"]],
            "supply_v": {"Vdd": [vdd]},
        }
        measurements = []
        for start_cycle, offset, delay in plateaus:
            window = f"from={start_cycle + 7}n to={start_cycle + 9}n"
            for tag, node in NODES.items():
                for op in ("min", "max"):
                    measurements.append(
                        {"name": f"o{offset}_d{delay}_{tag}_{op}", "spice": f".meas tran o{offset}_d{delay}_{tag}_{op} {op} v({node}) {window}", "unit": "V"}
                    )
        req["measurements"] = measurements
        req["options"]["save_vectors"] = ["v(ref)", "v(tapn)", "v(taph)", *(f"v({n})" for n in NODES.values())]
        req["options"]["waveforms"] = True
        (out / f"requests/sweep-{name}.json").write_text(json.dumps(req, indent=2) + "\n")
        units.append(name)
    (out / "manifest.json").write_text(
        json.dumps(
            {
                "sweep": "issue #477 TAPH-offset sweep (sim/supervisor-smoke/taph_offset.py)",
                "delays_ps": DELAYS,
                "offsets_ps": OFFSETS,
                "periods_per_delay": PERIODS,
                "idle_tap_launches_between_offsets": OFFSET_GAP_PERIODS,
                "corners": CORNERS,
                "supervisor_export_sha256": __import__("hashlib").sha256(export.encode()).hexdigest(),
                "template": "results/20261210T201000Z-near-lock (requests/sweep.json)",
            },
            indent=2,
        )
        + "\n"
    )
    return units


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path, help="new evidence directory")
    parser.add_argument("osdi", type=Path, help="installed SG13G2 OSDI directory")
    args = parser.parse_args()
    print("staged", *stage(args.out, args.osdi.resolve()))
