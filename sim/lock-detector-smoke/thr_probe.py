#!/usr/bin/env python3
"""vmov_cmp trip-threshold probe (issue #542): make its deck and request, evaluate its envelope.

    thr_probe.py make OUT_DIR --dut NAME=NETLIST [--dut NAME=NETLIST ...] [--osdi-dir DIR]
    thr_probe.py evaluate OUT_DIR [--output NAME]

The sensor compares VCTRL's copy with a low-passed copy, so what trips it is the
lag across the filter. This probe measures that trip point directly. ``make``
takes the ``vmov_cmp`` subcircuit out of each named ``lock_detector`` export,
replaces its R-C low-pass (``XRL*``, ``XCL``) with an ideal source
``vsb = vsb0 + v(del)``, and puts one copy at each VCTRL bias (0.600, 0.750,
0.850, 0.895 and 1.000 V) in one deck, ``decks/thr.spice``. The request is a
settled ``.dc`` sweep of ``del`` from -8 to +8 mV in 20 uV steps at the
``sim/corners.json`` reduced set with typical passives. Per copy it reads the
two values of ``del`` at which ``STILL`` crosses half the corner supply (the
trip thresholds for a falling and a rising VCTRL), the two resistor drops
``vsah - vsa`` and ``vsa - vsal`` at ``del = 0``, and the sink's drain voltage
``vsal``. Nothing else in the subcircuit is touched, so a DUT whose filter is
not ``XRL*``/``XCL`` is refused.

``evaluate`` reads ``thr.envelope.json`` (the member report, moved there by
hand or by ``ramp_probe.py``-style collection), rejects it unless it simulated
the archived deck at each reduced-set corner exactly once and every reading
came back, and writes ``thresholds.json`` (never replacing a file) with one
record per DUT, corner and bias, plus each DUT's spread over bias per corner.

A settled sweep: it says where the comparators trip, not how fast. Typical
devices and passives, no mismatch. Simulated, never measured.
"""

import argparse
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ramp_probe as rp  # noqa: E402

BIASES = (0.600, 0.750, 0.850, 0.895, 1.000)
SWEEP = "Vdel -8m 8m 0.02m"
PORTS = "vsah vsa vsal del"
READINGS = ("thp", "thn", "irt", "irb", "vsal")
NAME = re.compile(r"[a-z][a-z0-9]*$")


def probe_subckt(name, netlist):
    """``vmov_cmp`` of NETLIST as ``vmov_<name>``: taps exposed, low-pass replaced by ``del``."""
    found = re.search(r"^\.subckt vmov_cmp VCTRL STILL VDD VSS\n.*?^\.ends$", netlist, re.S | re.M)
    if not found:
        raise ValueError(f"{name}: no '.subckt vmov_cmp VCTRL STILL VDD VSS' in the netlist")
    text = found.group(0).replace(
        ".subckt vmov_cmp VCTRL STILL VDD VSS",
        f".subckt vmov_{name} VCTRL STILL VDD VSS {PORTS}",
    )
    text, chain = re.subn(r"^XRL\d+ .*\n", "", text, flags=re.M)
    text, cap = re.subn(r"^XCL vsb VSS .*\n", "Edel vsb vsb0 del 0 1\n", text, flags=re.M)
    if chain == 0 or cap != 1 or "vsb0" not in text:
        raise ValueError(f"{name}: the low-pass is not the expected XRL*/XCL chain from vsb0 to vsb")
    return text


def leaf_subckts(netlist, body):
    """Every subcircuit BODY instantiates, copied from NETLIST (the sensor's logic leaves)."""
    out = []
    for cell in sorted(set(re.findall(r"^X\S+ .* (\w+)$", body, flags=re.M))):
        found = re.search(rf"^\.subckt {cell} .*?^\.ends$", netlist, re.S | re.M)
        if found:
            out.append(found.group(0))
    return out


def tag(name, bias):
    return f"{name}_{round(bias * 1000):04d}"


def deck(duts):
    """The probe deck for DUTS, an ordered {name: (path, netlist text)}."""
    lines = [
        "* vmov_cmp trip-threshold probe (issue #542). Not a design.",
        "* Each vmov_<name> is the vmov_cmp of the named export with its R-C low-pass replaced",
        "* by vsb = vsb0 + v(del); del is swept. One copy per VCTRL bias. STILL is unloaded.",
        "* Simulated, never measured.",
    ]
    leaves = {}
    for name, (path, netlist) in duts.items():
        digest = hashlib.sha256(netlist.encode("utf-8")).hexdigest()
        lines.append(f"* DUT {name}: {path} sha256 {digest}")
        body = probe_subckt(name, netlist)
        lines.append(body)
        for leaf in leaf_subckts(netlist, body):
            head = leaf.splitlines()[0]
            if leaves.setdefault(head, leaf) != leaf:
                raise ValueError(f"{name}: leaf cell differs between DUTs: {head}")
    lines.extend(leaves.values())
    lines += ["Vdd vdd 0 1.2", "Vdel del 0 0", "Bhalf half 0 V = 0.5*v(vdd)"]
    for name in duts:
        for bias in BIASES:
            t = tag(name, bias)
            lines += [
                f"Vc_{t} c_{t} 0 {bias:.3f}",
                f"X{t} c_{t} st_{t} vdd 0 h_{t} m_{t} l_{t} del vmov_{name}",
                f"Bx_{t} x_{t} 0 V = v(st_{t}) - v(half)",
                f"Bt_{t} dt_{t} 0 V = v(h_{t}) - v(m_{t})",
                f"Bb_{t} db_{t} 0 V = v(m_{t}) - v(l_{t})",
            ]
    return "\n".join(lines) + "\n"


def cards(names):
    """[(measurement name, .meas card)] for every DUT and bias."""
    out = []
    for name in names:
        for bias in BIASES:
            t = tag(name, bias)
            out += [
                (f"thp_{t}", f"when v(x_{t})=0 fall=1"),
                (f"thn_{t}", f"when v(x_{t})=0 rise=1"),
                (f"irt_{t}", f"find v(dt_{t}) at=0"),
                (f"irb_{t}", f"find v(db_{t}) at=0"),
                (f"vsal_{t}", f"find v(l_{t}) at=0"),
            ]
    return out


def request(names, osdi_dir):
    req = rp.request("flat", osdi_dir)
    req.update(
        _comment=[
            "vmov_cmp trip-threshold probe (issue #542): a diagnostic, NOT a graded spec result.",
            "Deck = decks/thr.spice: the vmov_cmp of each named export with its low-pass replaced by",
            "an ideal offset del, one copy per VCTRL bias. A settled .dc sweep of del. thp/thn are",
            "the values of del at which STILL crosses half the corner supply, irt/irb the resistor",
            "drops at del = 0. Submitted --backend batch --wait-for-capacity 600. Simulated, never",
            "measured. Regenerate: python3 -I sim/lock-detector-smoke/thr_probe.py make <new dir> --dut ...",
        ],
        netlist="../decks/thr.spice",
        analysis={"kind": "dc", "args": SWEEP},
        measurements=[
            {"name": name, "unit": "V", "spice": f".meas dc {name} {card}"}
            for name, card in cards(names)
        ],
    )
    return req


def make(out_dir, dut_args, osdi_dir):
    duts = {}
    for arg in dut_args:
        name, _, path = arg.partition("=")
        if not NAME.match(name) or not path or name in duts:
            raise ValueError(f"--dut {arg!r}: want NAME=NETLIST with a unique lower-case NAME")
        with open(path, encoding="utf-8") as fh:
            duts[name] = (path, fh.read())
    text = deck(duts)
    for sub, name, body in (
        ("decks", "thr.spice", text),
        ("requests", "thr.request.json", json.dumps(request(list(duts), osdi_dir), indent=2) + "\n"),
    ):
        os.makedirs(os.path.join(out_dir, sub), exist_ok=True)
        with open(os.path.join(out_dir, sub, name), "x", encoding="utf-8") as fh:
            fh.write(body)
    return 0


def deck_duts(text):
    """[(name, path, sha256)] from the deck's own DUT comment lines."""
    return re.findall(r"^\* DUT (\w+): (\S+) sha256 ([0-9a-f]{64})$", text, flags=re.M)


def evaluate(out_dir, output="thresholds.json"):
    target = os.path.join(out_dir, output)
    if os.path.lexists(target):
        raise FileExistsError(f"{target} exists; results are append-only (use --output)")
    with open(os.path.join(out_dir, "decks", "thr.spice"), "rb") as fh:
        raw = fh.read()
    with open(os.path.join(out_dir, "thr.envelope.json"), encoding="utf-8") as fh:
        env = json.load(fh)
    sim = env.get("environment") or {}
    if sim.get("netlist_sha256") != hashlib.sha256(raw).hexdigest():
        raise ValueError("envelope did not simulate the archived deck")
    duts = deck_duts(raw.decode("utf-8"))
    names = [name for name, _, _ in duts]
    if not names or raw.decode("utf-8") != deck_from_archive(raw.decode("utf-8"), names):
        raise ValueError("archived deck is not a probe deck of its own DUT list")
    expected = sorted(
        (u["process"]["name"], u["supply_v"]["Vdd"], u["temperature_c"]) for u in rp.corners()
    )
    corners = env.get("corners") or []
    actual = sorted((c["process"], c["supply_v"]["Vdd"], c["temperature_c"]) for c in corners)
    if actual != expected:
        raise ValueError("envelope does not have each reduced-set corner exactly once")
    wanted = [name for name, _ in cards(names)]
    records, spread = [], []
    for corner in corners:
        meas = {m["name"]: m for m in corner.get("measurements", [])}
        if sorted(meas) != sorted(wanted):
            raise ValueError(f"{corner.get('corner_id')}: missing or unexpected measurements")
        for name in names:
            per_bias = []
            for bias in BIASES:
                t = tag(name, bias)
                values = {k: meas[f"{k}_{t}"].get("value") for k in READINGS}
                if any(not isinstance(v, (int, float)) for v in values.values()):
                    raise ValueError(f"{corner.get('corner_id')} {t}: a reading did not come back")
                per_bias.append(values)
                records.append(
                    {
                        "dut": name,
                        "corner_id": corner.get("corner_id"),
                        "vctrl_v": bias,
                        "trip_vctrl_falling_v": values["thp"],
                        "trip_vctrl_rising_v": values["thn"],
                        "drop_upper_v": values["irt"],
                        "drop_lower_v": values["irb"],
                        "vsal_v": values["vsal"],
                    }
                )
            lo = min(min(v["thp"], -v["thn"]) for v in per_bias)
            hi = max(max(v["thp"], -v["thn"]) for v in per_bias)
            spread.append(
                {
                    "dut": name,
                    "corner_id": corner.get("corner_id"),
                    "trip_min_v": lo,
                    "trip_max_v": hi,
                    "trip_max_over_min": hi / lo,
                }
            )
    result = {
        "issue": 542,
        "job_id": (sim.get("remote") or {}).get("job_id"),
        "deck_sha256": sim.get("netlist_sha256"),
        "duts": [{"name": n, "netlist": p, "sha256": d} for n, p, d in duts],
        "sweep": SWEEP,
        "biases_v": list(BIASES),
        "records": records,
        "spread_over_bias": spread,
    }
    with open(target, "x", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1, sort_keys=True)
        fh.write("\n")
    return result


def deck_from_archive(text, names):
    """TEXT if its stimulus tail is the one ``deck`` writes for NAMES, else an empty string."""
    tail = ["Vdd vdd 0 1.2", "Vdel del 0 0", "Bhalf half 0 V = 0.5*v(vdd)"]
    for name in names:
        for bias in BIASES:
            t = tag(name, bias)
            tail += [
                f"Vc_{t} c_{t} 0 {bias:.3f}",
                f"X{t} c_{t} st_{t} vdd 0 h_{t} m_{t} l_{t} del vmov_{name}",
                f"Bx_{t} x_{t} 0 V = v(st_{t}) - v(half)",
                f"Bt_{t} dt_{t} 0 V = v(h_{t}) - v(m_{t})",
                f"Bb_{t} db_{t} 0 V = v(m_{t}) - v(l_{t})",
            ]
    return text if text.endswith("\n".join(tail) + "\n") else ""


def summary(result):
    """Markdown lines: trip thresholds in mV per DUT and corner, one column per bias."""
    head = " | ".join(f"{b:.3f} V" for b in result["biases_v"])
    lines = [
        f"| DUT | corner | reading (mV) | {head} | max / min over bias |",
        "|---|---|---|" + "---|" * len(result["biases_v"]) + "---|",
    ]
    spread = {(s["dut"], s["corner_id"]): s for s in result["spread_over_bias"]}
    seen = []
    for r in result["records"]:
        key = (r["dut"], r["corner_id"])
        if key not in seen:
            seen.append(key)
    for dut, corner in seen:
        rows = [r for r in result["records"] if (r["dut"], r["corner_id"]) == (dut, corner)]
        for label, field, sign in (
            ("trip, VCTRL falling", "trip_vctrl_falling_v", 1),
            ("trip, VCTRL rising", "trip_vctrl_rising_v", -1),
            ("upper resistor drop", "drop_upper_v", 1),
        ):
            cells = " | ".join(f"{sign * r[field] * 1e3:.3f}" for r in rows)
            ratio = (
                f"{spread[(dut, corner)]['trip_max_over_min']:.3f}"
                if field == "trip_vctrl_falling_v"
                else ""
            )
            lines.append(f"| `{dut}` | {corner} | {label} | {cells} | {ratio} |")
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("make", "evaluate"))
    ap.add_argument("out_dir")
    ap.add_argument("--dut", action="append", default=[], metavar="NAME=NETLIST")
    ap.add_argument("--osdi-dir", default=os.environ.get("SG13G2_OSDI_DIR"))
    ap.add_argument("--output", default="thresholds.json", help="evaluate: result file name")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "evaluate":
            print("\n".join(summary(evaluate(args.out_dir, args.output))))
            return 0
        if not args.osdi_dir:
            ap.error("no OSDI directory (--osdi-dir or SG13G2_OSDI_DIR)")
        if not args.dut:
            ap.error("make needs at least one --dut NAME=NETLIST")
        return make(args.out_dir, args.dut, args.osdi_dir)
    except (FileExistsError, KeyError, TypeError, ValueError) as err:
        print(f"thr_probe.py: FAIL -- {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
