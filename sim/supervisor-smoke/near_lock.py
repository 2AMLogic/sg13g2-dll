"""Stage the supervisor near-lock ordered phase sweep. With OUT and OSDI,
stage the original 1 GHz ss request. With --f0-ghz, stage all three
reduced-set corners at the requested frequency.

The single-corner sweep reproduces the 0023 procedure with half-picosecond
tap breakpoints. The frequency sweep (#478) moves TAPN and TAPH together on
a finer grid. Its ideal sources are unit-amplitude PWLs scaled by the supply
through B-sources, as in decks/sup_body.spice.
"""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import near_lock_ss  # noqa: E402

PERIODS = 10
FIRST_PERIODS = 14
WINDOW = (7, 9)
FIRST_WINDOW = (11, 13)
EDGE_PS = 30.0
TSTEP_PS = 2.0
# TAPN phase grid in units of T. The step is at most 0.005 T, the resolution of
# the archived ss 1 GHz sweep, and 0.800 T is a grid point.
STEP = 0.004
LOW, HIGH = 0.752, 1.000
CONTROL = 1.8
NODES = {
    "bup": "xdut.xwin.b_up",
    "aup": "xdut.xwin.a_up",
    "adnn": "xdut.xwin.a_dn_n",
    "over": "xdut.over",
    "set": "xdut.set",
    "rst": "rst",
}
TYPICAL_RES = {"lib": "libs.tech/ngspice/models/cornerRES.lib", "section": "res_typ"}
UNITS = [
    {
        "process": {"name": "ss", "sections": ["mos_ss", TYPICAL_RES]},
        "temperature_c": 125,
        "supply_v": {"Vdd": 1.08},
    },
    {
        "process": {"name": "tt", "sections": ["mos_tt", TYPICAL_RES]},
        "temperature_c": 27,
        "supply_v": {"Vdd": 1.2},
    },
    {
        "process": {"name": "ff", "sections": ["mos_ff", TYPICAL_RES]},
        "temperature_c": -40,
        "supply_v": {"Vdd": 1.32},
    },
]
OSDI = ["psp103.osdi", "psp103_nqs.osdi", "r3_cmc.osdi", "mosvar.osdi"]
CORNERS = {"ss": ("mos_ss", 1.08, 125), "tt": ("mos_tt", 1.2, 27), "ff": ("mos_ff", 1.32, -40)}


def phases():
    n = round((HIGH - LOW) / STEP)
    return [round(LOW + k * STEP, 6) for k in range(n + 1)] + [CONTROL]


def period_ps(f0_ghz):
    return 1e12 / (f0_ghz * 1e9)


def num(value):
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def case_name(f0_ghz):
    return f"f{round(f0_ghz * 1000):04d}"


def layout():
    phases_ = phases()
    starts = []
    start = 0
    for index in range(len(phases_)):
        starts.append(start)
        start += FIRST_PERIODS if index == 0 else PERIODS
    return phases_, starts, start


def windows(f0_ghz):
    phases_, starts, total = layout()
    period = period_ps(f0_ghz)
    table = []
    for index, phase in enumerate(phases_):
        first, last = FIRST_WINDOW if index == 0 else WINDOW
        base = starts[index]
        table.append((phase, (base + first) * period, (base + last) * period))
    return table, total * period


def unit_pwl(node, divisor, f0_ghz):
    # Each output edge comes from one identifiable REF edge. In particular,
    # changing the delay cannot make a mux glitch between different clocks.
    phases_, starts, _ = layout()
    period = period_ps(f0_ghz)
    lines = [f"V{node} {node} 0 PWL(0 0"]
    for index, phase in enumerate(phases_):
        delay = phase * period
        count = FIRST_PERIODS if index == 0 else PERIODS
        for cycle in range(starts[index], starts[index] + count):
            t = period / 2 + cycle * period + delay / divisor
            # One femtosecond resolution keeps every breakpoint of a non-integer
            # period exact to well below the transient step.
            lines.append(
                f"+ {num(t)}p 0 {num(t + EDGE_PS)}p 1 "
                f"{num(t + period / 2)}p 1 {num(t + period / 2 + EDGE_PS)}p 0"
            )
    lines[-1] += ")"
    return "\n".join(lines)


def deck_lines(f0_ghz):
    period = period_ps(f0_ghz)
    return [
        f"* #478. {f0_ghz:g} GHz launch clock over ss, tt and ff; bias, loads and EN as the #211 probe.",
        "Vdd vdd 0 1.08",
        f"Vref_u ref_u 0 PULSE(0 1 {num(period / 2)}p 30p 30p "
        f"{num(period / 2 - EDGE_PS)}p {num(period)}p)",
        unit_pwl("tapn_u", 1, f0_ghz),
        unit_pwl("taph_u", 2, f0_ghz),
        "Ven_u en_u 0 PWL(0 0 3n 0 3.1n 1)",
        "Bref ref 0 V = v(vdd)*v(ref_u)",
        "Btapn tapn 0 V = v(vdd)*v(tapn_u)",
        "Btaph taph 0 V = v(vdd)*v(taph_u)",
        "Ben en 0 V = v(vdd)*v(en_u)",
        "Vlp lp 0 0.6",
        "Rlp lp vctrl 20k",
        "Cl vctrl 0 0.05p",
        "XDUT ref tapn taph en vctrl refm rst vdd 0 supervisor",
        "Cm refm 0 4f",
    ]


def request_dict(out, osdi, f0_ghz):
    period = period_ps(f0_ghz)
    name = case_name(f0_ghz)
    table, total_ps = windows(f0_ghz)
    first_begin, _ = table[0][1], table[0][2]
    measurements = []

    def ns(ps):
        return f"{ps / 1000:.4f}n"

    for phase, begin, end in table:
        window = f"from={ns(begin)} to={ns(end)}"
        for tag, node in NODES.items():
            for op in ("min", "max"):
                measurements.append(
                    {
                        "name": f"{tag}_{round(phase * 1000)}_{op}",
                        "spice": f".meas tran {tag}_{round(phase * 1000)}_{op} {op} v({node}) {window}",
                        "unit": "V",
                    }
                )
    measurements.append(
        {
            "name": "pt_peak",
            "spice": f".meas tran pt_peak max v(xdut.pt) from={ns(first_begin)} to={ns(total_ps - period)}",
            "unit": "V",
        }
    )
    for tag, node in NODES.items():
        measurements.append(
            {
                "name": f"{tag}_cross",
                "unit": "s",
                "crossings": {
                    "signal": f"v({node})",
                    "level": {"frac_of": "Vdd", "fraction": 0.5},
                    "edge": "either",
                    "from": ns(first_begin),
                    "max": 400,
                },
            }
        )
    return {
        "_comment": [
            f"#478 ordered phase sweep, {f0_ghz:g} GHz, one transient per reduced-set corner "
            "(ss / 1.080 V / 125 C, tt / 1.200 V / 27 C, ff / 1.320 V / -40 C). No spec grades.",
            "Ideal sources are unit-amplitude PWLs scaled by v(vdd): the supply corner sets every "
            "amplitude through one source.",
        ],
        "engine": "ngspice",
        "netlist": f"../decks/sweep-{name}.spice",
        "netlist_source": "schematic",
        "models": {
            "pdk": "ihp-sg13g2",
            "lib": "libs.tech/ngspice/models/cornerMOSlv.lib",
        },
        "analysis": {"kind": "tran", "args": f"2p {num(total_ps / 1000)}n"},
        "measurements": measurements,
        "options": {
            "osdi_preload": [str(osdi / model) for model in OSDI],
            "stage_model_inputs": True,
            "keep_artifacts": True,
            "timeout_s": 3400,
            "ngspice_init": ["set num_threads=1"],
        },
        "batch": {"image_profile": "simlong", "job_timeout_s": 4200},
        "corners": {"units": UNITS},
    }


def write(path, text):
    # Append-only: an existing deck or request is kept only if it is identical.
    if path.exists():
        if path.read_text() == text:
            return
        raise SystemExit(f"near_lock.py: {path} exists with other content; results are append-only.")
    path.write_text(text)


def stage(out, osdi, f0_ghz=None):
    if f0_ghz is None:
        return near_lock_ss.stage(out, osdi)
    name = case_name(f0_ghz)
    deck_path = out / "decks" / f"sweep-{name}.spice"
    request_path = out / "requests" / f"sweep-{name}.request.json"
    for path in (deck_path, request_path):
        path.parent.mkdir(parents=True, exist_ok=True)
    export = (HERE.parents[1] / "design/netlist/supervisor.spice").read_text()
    write(deck_path, export + "\n" + "\n".join(deck_lines(f0_ghz)) + "\n")
    write(request_path, json.dumps(request_dict(out, osdi, f0_ghz), indent=2) + "\n")
    return name


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="evidence directory (append-only)")
    parser.add_argument("osdi", type=Path, help="installed SG13G2 OSDI directory")
    parser.add_argument("--f0-ghz", type=float, help="stage the three-corner sweep at this REF frequency")
    args = parser.parse_args()
    name = stage(args.out, args.osdi.resolve(), args.f0_ghz)
    if name is not None:
        print(name)
