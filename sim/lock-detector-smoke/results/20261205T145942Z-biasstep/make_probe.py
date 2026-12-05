#!/usr/bin/env python3
"""Generate the vmov_cmp VCTRL step-probe decks and requests at candidate in-lock VCTRL biases
(issue #276).

    python3 -I make_probe.py [OUT_DIR]            write OUT_DIR/decks and OUT_DIR/requests
    python3 -I make_probe.py OUT_DIR --check      exit 3 if a file there differs from a fresh copy

OUT_DIR defaults to the directory holding this script. Each deck is the archived 0.600 V probe
(../20261124T024845Z-stepprobe/decks/vmov_step.spice): its netlist head is kept byte for byte and
its whole VCTRL waveform, one edge every 100 ns from 100 ns, is translated to a new centre. The
body then continues the waveform from 1400 ns with twelve more edges of +1/-1, +2/-2 and +4/-4 mV
(same 200 ps edge and 100 ns spacing) and adds an XGN section: a second copy of the sensor driving
`nand3_lv` as `lock_detector` wires `XGN`, with the other two inputs tied to `vdd`. Each request
keeps the archived cards for the twelve archived edges, the archived options and the archived
corner definitions, and adds the appended edges and the XGN nodes.
"""

import json
import os
import sys

TAGS = ("0600", "0783", "0850", "0895", "1000")
CENTRE_MV = {"0600": 6000, "0783": 7830, "0850": 8500, "0895": 8950, "1000": 10000}
ARCHIVED_STEPS = 12
HEAD_LINES = 196
TRAN_END_NS = 2600
EDGES = [
    (1, 3), (2, -3), (3, -3), (4, 3),
    (5, 5), (6, -5), (7, -5), (8, 5),
    (9, 8), (10, -8), (11, -8), (12, 8),
    (13, 1), (14, -1), (15, -1), (16, 1),
    (17, 2), (18, -2), (19, -2), (20, 2),
    (21, 4), (22, -4), (23, -4), (24, 4),
]


def step_onset_ns(index):
    return 100 * index + (100 if index > ARCHIVED_STEPS else 0)


def step_tag(index, size):
    return "s%02d_%s%dmV" % (index, "up" if size > 0 else "dn", abs(size))


def volts(tenths_of_mv, first=False):
    if first and tenths_of_mv == 6000:
        return "0.6"
    return "%.4f" % (tenths_of_mv / 10000.0)


def nanos(t):
    return "0" if t == 0 else "%gn" % t


def pwl(centre):
    level = centre
    points = [(0, centre)]
    for index, size in EDGES:
        onset = step_onset_ns(index)
        points += [(onset, level), (onset + 0.2, level + 10 * size)]
        level += 10 * size
        if index == ARCHIVED_STEPS:
            points.append((onset + 100, level))
    if level != centre:
        raise SystemExit("make_probe: the edge sequence does not return to the centre")
    points.append((TRAN_END_NS, centre))
    body = " ".join("%s %s" % (nanos(t), volts(v, i == 0)) for i, (t, v) in enumerate(points))
    return "PWL(" + body + ")"


def deck(tag, reference_deck):
    centre = CENTRE_MV[tag]
    with open(reference_deck, encoding="utf-8") as fh:
        all_lines = fh.readlines()
    head = all_lines[:HEAD_LINES]
    if len(head) != HEAD_LINES or head[-2].strip() != ".ends" or head[-1] != "\n":
        raise SystemExit("make_probe: the archived deck no longer has %d netlist head lines" % HEAD_LINES)
    centre_v = volts(centre)
    lines = head + [
        "\n",
        "* vmov_cmp VCTRL step probe body at VCTRL centre %s V (issue #276). Not a design.\n" % centre_v,
        "* Deck = the archived 0.600 V step probe (results/20261124T024845Z-stepprobe/decks/vmov_step.spice):\n",
        "* its netlist head, then this body. The VCTRL waveform is the archived one (one edge every 100 ns\n",
        "* from 100 ns: +3, -3, -3, +3, +5, -5, -5, +5, +8, -8, -8, +8 mV) translated to this centre, then\n",
        "* continued from 1400 ns with +1, -1, -1, +1, +2, -2, -2, +2, +4, -4, -4, +4 mV at the same 200 ps\n",
        "* edge and 100 ns spacing; the sequence returns to the centre (.tran 20p 2600n).\n",
        "* XDUT: vmov_cmp alone, STILL loaded with 20 fF as in the archived probe; read over the 60 ns after\n",
        "* each edge. XGN section: XDUTG, a second copy of the sensor, drives XGN (nand3_lv) as\n",
        "* lock_detector wires it (XGN s1 s2_n still bad) with s1 and s2_n at vdd, so lock qualification is\n",
        "* enabled; XGI (inv_lv -> good) loads bad as in lock_detector and XIR adds the srlatch R-input load.\n",
        "Vdd vdd 0 1.2\n",
        "Vctrl vctrl 0 %s\n" % pwl(centre),
        "Cl still 0 20f\n",
        "Bhalf half 0 V = 0.5*v(vdd)\n",
        "XDUT vctrl still vdd 0 vmov_cmp\n",
        "XDUTG vctrl stillg vdd 0 vmov_cmp\n",
        "XGN vdd vdd stillg badg vdd 0 nand3_lv\n",
        "XGI badg goodg vdd 0 inv_lv\n",
        "XIR badg rbg vdd 0 inv_lv\n",
    ]
    return "".join(lines)


def meas(name, card, unit="V"):
    return {"name": name, "spice": ".meas tran %s %s" % (name, card), "unit": unit}


def crossings(name, signal, onset_ns):
    return {
        "name": name,
        "crossings": {
            "signal": signal,
            "level": {"frac_of": "Vdd", "fraction": 0.5},
            "edge": "either",
            "from": "%dn" % (onset_ns + 1),
            "to": "%dn" % (onset_ns + 95),
            "max": 16,
        },
    }


def measurements():
    out = [
        meas("still_quiet_95n", "find v(still) at=95n"),
        meas("stillg_quiet_95n", "find v(stillg) at=95n"),
        meas("badg_quiet_95n", "find v(badg) at=95n"),
        meas("goodg_quiet_95n", "find v(goodg) at=95n"),
    ]
    for index, size in EDGES:
        tag = step_tag(index, size)
        onset = step_onset_ns(index)
        lo, hi = onset + 1, onset + 60
        out += [
            meas("still_min_" + tag, "min v(still) from=%dn to=%dn" % (lo, hi)),
            meas("still_end_s%02d" % index, "find v(still) at=%dn" % (onset + 95)),
            meas("stillg_min_" + tag, "min v(stillg) from=%dn to=%dn" % (lo, hi)),
            meas("badg_max_" + tag, "max v(badg) from=%dn to=%dn" % (lo, hi)),
            meas("badg_end_s%02d" % index, "find v(badg) at=%dn" % (onset + 95)),
            meas("goodg_min_" + tag, "min v(goodg) from=%dn to=%dn" % (lo, hi)),
            crossings("still_x50_" + tag, "v(still)", onset),
            crossings("badg_x50_" + tag, "v(badg)", onset),
        ]
    return out


def request(tag, reference_request):
    with open(reference_request, encoding="utf-8") as fh:
        req = json.load(fh)
    req["_comment"] = [
        "vmov_cmp VCTRL step probe at candidate in-lock VCTRL biases, issue #276: the archived 0.600 V probe "
        "(results/20261124T024845Z-stepprobe/requests/vmov_step.request.json) with its whole VCTRL waveform "
        "translated to the centre named by the deck, at the tt/ss/ff reduced-set corners with the bench "
        "passive sections as in the archived probe.",
        "Not a graded spec result; simulated, never measured. Edges 1-12 are the archived +-3/+-5/+-8 mV "
        "sequence and their still cards are the archived cards; edges 13-24 append +1/-1, +2/-2 and +4/-4 mV "
        "from 1400 ns. The XGN section (nodes stillg, badg, goodg) exercises lock_detector's XGN nand3_lv "
        "with its other inputs enabling lock qualification; each x50 entry lists the times v(still) or "
        "v(badg) crosses half the corner's rail from 1 to 95 ns after the edge begins.",
    ]
    req["netlist"] = "../decks/vmov_step_%s.spice" % tag
    req["analysis"]["args"] = "20p %dn" % TRAN_END_NS
    archived = req["measurements"]
    req["measurements"] = measurements()
    if len(archived) != 1 + 2 * ARCHIVED_STEPS:
        raise SystemExit("make_probe: the archived request no longer has %d cards" % (1 + 2 * ARCHIVED_STEPS))
    regenerated = {m["name"]: m for m in req["measurements"]}
    for entry in archived:
        if regenerated.get(entry["name"]) != entry:
            raise SystemExit("make_probe: archived card %s was not reproduced" % entry["name"])
    req["options"]["timeout_s"] = 600
    return json.dumps(req, indent=2)


def generate(reference_dir):
    files = {}
    for tag in TAGS:
        files[os.path.join("decks", "vmov_step_%s.spice" % tag)] = deck(
            tag, os.path.join(reference_dir, "decks", "vmov_step.spice"))
        files[os.path.join("requests", "vmov_step_%s.request.json" % tag)] = request(
            tag, os.path.join(reference_dir, "requests", "vmov_step.request.json"))
    return files


def main(argv):
    check = "--check" in argv[1:]
    args = [a for a in argv[1:] if a != "--check"]
    if len(args) > 1:
        raise SystemExit(__doc__)
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = args[0] if args else here
    files = generate(os.path.join(here, "..", "20261124T024845Z-stepprobe"))
    stale = []
    for rel, text in sorted(files.items()):
        path = os.path.join(out_dir, rel)
        if check:
            try:
                with open(path, encoding="utf-8") as fh:
                    current = fh.read()
            except OSError:
                current = None
            if current != text:
                stale.append(rel)
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
    if not check:
        print("make_probe: wrote %d decks and requests to %s" % (len(files), out_dir))
        return 0
    for rel in stale:
        print("make_probe: %s differs from a fresh generation" % rel)
    print("make_probe: %s" % ("stale" if stale else "ok"))
    return 3 if stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
