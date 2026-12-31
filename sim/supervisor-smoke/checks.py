"""Stage and report the supervisor #195 checks at one frequency over the three
reduced-set corners.

The 1 GHz tt bench (decks/sup_body.spice, requests/sup.request.json, run.sh)
is unchanged. This generator restates that bench's stimulus with every time in
units of the REF period T and every amplitude a unit source scaled by v(vdd),
so the same checks run at the other row-2 frequencies and at the other
reduced-set corners (#478):

  0-25 T    d = 0.8 T, no fault, EN rises at 3 T: RST must release
  25-50 T   d = 1.8 T, inside (1.5 T, 2 T): over-delay must assert RST
  50 T-     d = 0.8 T and the loop model pulls VCTRL to the low rail: the
            16-cycle time-out must assert RST. d_mask0 and d_mask_timeout
            time the next REFM rise after power-up and time-out release.

The request carries no `.meas` card: a file-scope `when v(rst)=<val>` card
cannot follow `corners.supply_v`, so the half-rail crossings of RST, REFM and
the time-out counter are recorded as crossing series and `report` derives the
six checks from them. The loop model's 20 kohm and 0.05 pF are kept at their
absolute values, so the VCTRL decay is one 1 ns time constant at every
frequency. The gates are the 1 GHz tt limits restated in units of T: smoke
gates, not spec numbers.
"""

import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import supervisor_grid  # noqa: E402

EDGE_PS = 30.0
OSDI = ["psp103.osdi", "psp103_nqs.osdi", "r3_cmc.osdi", "mosvar.osdi"]
# Gates in units of T: the committed 1 GHz tt limits.
GATES = {
    "t_release0": (3.1, 6.0),
    "t_over": (25.0, 28.5),
    "t_release_over": (50.0, 55.0),
    "t_timeout": (66.0, 90.0),
    "d_mask0": (0.3, 2.0),
    "d_mask_timeout": (0.3, 2.0),
}
HALF = {"frac_of": "Vdd", "fraction": 0.5}


def num(value):
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def case_name(f0_ghz):
    return f"f{round(f0_ghz * 1000):04d}"


def body(t_ns):
    half = t_ns / 2
    width = half - EDGE_PS / 1000
    pulse = f"PULSE(0 1 {{d}}n 30p 30p {num(width)}n {num(t_ns)}n)"

    def delayed(delay_ns):
        return pulse.format(d=num(half + delay_ns))

    return [
        f"* supervisor #195 checks body (issue #478): T = {num(t_ns)} ns over ss, tt and ff.",
        "* Every time of decks/sup_body.spice restated in units of T; amplitudes follow v(vdd).",
        "Vdd vdd 0 1.2",
        f"Vck ck 0 {delayed(0)}",
        f"Vtn18 tn18 0 {delayed(1.8 * t_ns)}",
        f"Vtn08 tn08 0 {delayed(0.8 * t_ns)}",
        f"Vth18 th18 0 {delayed(0.9 * t_ns)}",
        f"Vth08 th08 0 {delayed(0.4 * t_ns)}",
        f"Ven_u enr 0 PWL(0 0 {num(3 * t_ns)}n 0 {num(3.1 * t_ns)}n 1)",
        f"Vlp lp 0 PWL(0 0.6 {num(50 * t_ns)}n 0.6 {num(50.1 * t_ns)}n 0.02)",
        "Bref ref 0 V = v(vdd)*v(ck)",
        f"Bsa sa 0 V = u(time-{num(25 * t_ns)}n)*(1-u(time-{num(50 * t_ns)}n))",
        "Btapn tapn 0 V = v(vdd)*(v(sa)*v(tn18) + (1-v(sa))*v(tn08))",
        "Btaph taph 0 V = v(vdd)*(v(sa)*v(th18) + (1-v(sa))*v(th08))",
        "Ben en 0 V = v(vdd)*v(enr)",
        "Rlp lp vctrl 20k",
        "Cl vctrl 0 0.05p",
        "XDUT ref tapn taph en vctrl refm rst vdd 0 supervisor",
        "Cm refm 0 4f",
    ]


def measurements():
    out = []
    for name, signal, edge in (
        ("rst_rise", "v(rst)", "rise"),
        ("rst_fall", "v(rst)", "fall"),
        ("refm_rise", "v(refm)", "rise"),
        ("to_rise", "v(xdut.pt)", "rise"),
    ):
        out.append(
            {
                "name": name,
                "unit": "s",
                "crossings": {"signal": signal, "level": HALF, "edge": edge, "max": 400},
            }
        )
    return out


def write(path, text):
    # Append-only: an existing deck or request is kept only if it is identical.
    if path.exists():
        if path.read_text() == text:
            return
        raise SystemExit(f"checks.py: {path} exists with other content; results are append-only.")
    path.write_text(text)


def stage(out, osdi, f0_ghz):
    name = case_name(f0_ghz)
    deck_path = out / "decks" / f"checks-{name}.spice"
    request_path = out / "requests" / f"checks-{name}.request.json"
    for path in (deck_path, request_path):
        path.parent.mkdir(parents=True, exist_ok=True)
    t_ns = 1 / f0_ghz
    export = (HERE.parents[1] / "design/netlist/supervisor.spice").read_text()
    write(deck_path, export + "\n" + "\n".join(body(t_ns)) + "\n")
    units = supervisor_grid.reduced_units()
    names = [unit["process"]["name"] for unit in units]
    names[-2:] = [" and ".join(names[-2:])]
    request = {
        "_comment": [
            f"supervisor #195 checks (issue #478) at {f0_ghz:g} GHz over {', '.join(names)}, one unit each. "
            "The stimulus is decks/sup_body.spice with every time in units of T. No .meas card: "
            "checks.py report derives the six gates from the half-rail crossing series, against "
            "the committed 1 GHz tt limits restated in units of T. Smoke gates, not spec numbers. "
            "Simulated, never measured.",
        ],
        "engine": "ngspice",
        "netlist": f"../decks/checks-{name}.spice",
        "netlist_source": "schematic",
        "models": {
            "pdk": "ihp-sg13g2",
            "lib": "libs.tech/ngspice/models/cornerMOSlv.lib",
        },
        "analysis": {"kind": "tran", "args": f"10p {num(100 * t_ns)}n"},
        "measurements": measurements(),
        "options": {
            "osdi_preload": [str(osdi / model) for model in OSDI],
            "stage_model_inputs": True,
            "keep_artifacts": True,
            "timeout_s": 1200,
            "ngspice_init": ["set num_threads=1"],
        },
        "batch": {"job_timeout_s": 2400},
        "corners": {"units": units},
    }
    write(request_path, json.dumps(request, indent=2) + "\n")
    return name


def first_after(series, t):
    for value in series:
        if value > t:
            return value
    return None


def mask_delay(falls, refm):
    """Time from the power-up RST fall to the next REFM rise, in seconds."""
    if not falls:
        return None
    target = first_after(refm, falls[0])
    return target - falls[0] if target is not None else None


def timeout_sequence(t_ns, rises, falls, to):
    """(assertion, release, flags): the RST pulse that answers the low-rail TO.

    The stimulus pulls VCTRL low at 50 T, so the event is the one TO rise after
    that. RST must be low there (its last edge a fall), and the one RST rise
    that follows is the time-out assertion; the next fall is its release. flags
    maps a gate to why its edge is missing or cannot be attributed.
    """

    def unresolved(reason):
        return None, None, {"t_timeout": reason, "d_mask_timeout": reason}

    events = [x for x in to if x > 50 * t_ns * 1e-9]
    if not events:
        return unresolved("missing: no TO rise after 50 T")
    if len(events) > 1:
        return unresolved(f"ambiguous: {len(events)} TO rises after 50 T")
    event = events[0]
    before = sorted([(x, "rise") for x in rises if x <= event] + [(x, "fall") for x in falls if x <= event])
    if not before or before[-1][1] != "fall":
        return unresolved("ambiguous: RST not low at the TO rise")
    after = [x for x in rises if x > event]
    if not after:
        return unresolved("missing: no RST rise after TO")
    if len(after) > 1:
        return unresolved(f"ambiguous: {len(after)} RST rises after TO")
    release = first_after(falls, after[0])
    if release is None:
        return after[0], None, {"d_mask_timeout": "missing: no RST fall after the time-out assertion"}
    return after[0], release, {}


def derive(t_ns, rises, falls, refm, to):
    """(six checks, flags) from the RST rise and fall, REFM rise and TO rise series."""
    t = t_ns * 1e-9
    assertion, release, flags = timeout_sequence(t_ns, rises, falls, to)
    target = None if release is None else first_after(refm, release)
    if release is not None and target is None:
        flags["d_mask_timeout"] = "missing: no REFM rise after the time-out release"
    derived = {
        "t_release0": falls[0] if falls else None,
        "t_over": first_after(rises, 20 * t),
        "t_release_over": first_after(falls, 40 * t),
        "t_timeout": assertion,
        "d_mask0": mask_delay(falls, refm),
        "d_mask_timeout": None if target is None else target - release,
    }
    return derived, flags


def grade(t_ns, derived, flags=None):
    """A missing event fails a completed trace. An unusable trace or an ambiguous
    sequence has no grade."""
    rows = []
    values = dict.fromkeys(GATES) if derived is None else derived
    for name, value in values.items():
        low, high = GATES[name]
        low, high = low * t_ns * 1e-9, high * t_ns * 1e-9
        if derived is None:
            status = "ungraded"
        elif (flags or {}).get(name, "").startswith("ambiguous"):
            status = "ambiguous"
        else:
            status = "pass" if value is not None and low <= value <= high else "fail"
        rows.append((name, value, low, high, status))
    return rows


def series(corner, name):
    """Return None for an unusable measurement and [] for a valid trace with no edges."""
    for measurement in corner.get("measurements", []):
        if measurement.get("name") != name:
            continue
        crossings = measurement.get("crossings") or {}
        times = crossings.get("times")
        if measurement.get("status") != "pass" or crossings.get("truncated"):
            return None
        if not isinstance(times, list) or not all(
            type(t) in (int, float) and math.isfinite(t) for t in times
        ):
            return None
        if any(a >= b for a, b in zip(times, times[1:])):
            return None
        return times
    return None


def corner_report(corner, f0_ghz):
    """(header, rows, facts) for one corner's six checks."""
    t_ns = 1 / f0_ghz
    rises, falls, refm, to = (series(corner, n) for n in ("rst_rise", "rst_fall", "refm_rise", "to_rise"))
    derived, flags = None, {}
    if corner.get("status") == "pass" and None not in (rises, falls, refm, to):
        derived, flags = derive(t_ns, rises, falls, refm, to)
    grades = grade(t_ns, derived, flags)
    rows = []
    for name, value, low, high, status in grades:
        gate = GATES[name]
        if value is not None:
            shown = f"{value * 1e9:.4f}"
        elif name in flags:
            shown = flags[name]
        elif status == "ungraded":
            shown = "unavailable"
        else:
            shown = "no event"
        rows.append(
            f"| {name} | {gate[0]:g}–{gate[1]:g} | [{low * 1e9:.4f}, {high * 1e9:.4f}] | {shown} | {status} |"
        )
    facts = {
        "corner_id": corner["corner_id"],
        "status": corner.get("status"),
        "runtime_s": corner.get("runtime_s"),
        "diagnostics": [d.get("code") for d in corner.get("diagnostics", [])],
        "rst_rise_s": rises,
        "rst_fall_s": falls,
        "to_rise_s": to,
        "derived_s": derived,
        "gates_s": {k: [v[0] * t_ns * 1e-9, v[1] * t_ns * 1e-9] for k, v in GATES.items()},
    }
    # Preserve the archived facts format for complete traces. Where a time is
    # absent, spell out whether the edge failed its gate or the trace was unusable.
    if derived is None or None in derived.values():
        facts["gate_status"] = {name: status for name, _, _, _, status in grades}

    if flags:
        facts["sequence_flags"] = flags

    def ns(times):
        return "unavailable" if times is None else [round(x * 1e9, 3) for x in times]

    header = (
        f"corner {corner['corner_id']}, status {corner.get('status')}, runtime {corner.get('runtime_s')} s. "
        f"RST rises at {ns(rises)} ns and falls at "
        f"{ns(falls)} ns; the time-out output TO rises at "
        f"{ns(to)} ns."
    )
    return header, rows, facts


def report(out, f0_ghz):
    """(markdown, facts) for the six checks at one frequency, every corner of the envelope."""
    name = case_name(f0_ghz)
    env = json.loads((out / f"checks-{name}.envelope.json").read_text())
    lines = [
        f"### {f0_ghz:g} GHz, T = {1 / f0_ghz:.4f} ns",
        "",
        f"Envelope status {env.get('status')}. Gates are the committed 1 GHz tt limits restated in units of T.",
        "",
        "| check | gate (T) | gate (ns) | value (ns) | status |",
        "|---|---|---|---:|---|",
    ]
    facts = []
    for corner in env["corners"]:
        header, rows, fact = corner_report(corner, f0_ghz)
        lines += [f"**{header}**", "", *rows, ""]
        facts.append(fact)
    return "\n".join(lines), facts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("stage", "report", "facts"):
        p = sub.add_parser(command)
        p.add_argument("out", type=Path, help="evidence directory (append-only)")
        p.add_argument("--f0-ghz", type=float, default=1.0, help="REF frequency")
        if command == "stage":
            p.add_argument("osdi", type=Path, help="installed SG13G2 OSDI directory")
    args = parser.parse_args()
    if args.command == "stage":
        print(stage(args.out, args.osdi.resolve(), args.f0_ghz))
    elif args.command == "report":
        print(report(args.out, args.f0_ghz)[0])
    else:
        facts = {}
        for path in sorted(args.out.glob("checks-f*.envelope.json")):
            mhz = path.name[len("checks-f") : -len(".envelope.json")]
            facts[mhz] = report(args.out, int(mhz) / 1000)[1]
        print(json.dumps(facts, indent=2))
