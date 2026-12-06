#!/usr/bin/env python3
"""Generate the vmov_cmp VCTRL step-probe decks and requests at candidate in-lock VCTRL biases
on the #340 sensor (issue #346: the #276 probe repeated on the revised interface).

    python3 -I make_probe.py [OUT_DIR]            write OUT_DIR/decks and OUT_DIR/requests
    python3 -I make_probe.py OUT_DIR --check      exit 3 if a file there differs from a fresh copy

OUT_DIR defaults to the directory holding this script. The #276 probe is ../20261205T145942Z-biasstep/
(pre-#340 sensor, `main` @ `b0f5060`). For each centre its deck and request are regenerated with
that archive's own make_probe.py and compared with the committed files, then:

- The deck's netlist head (the pre-#340 design/netlist/lock_detector.spice) is replaced by the
  committed #340 netlist, design/netlist/lock_detector.spice, checked by sha256, and the comment
  block is rewritten for this run. The stimulus is the archived body, byte for byte: VCTRL quiet at
  the centre, one edge every 100 ns from 100 ns (+3, -3, -3, +3, +5, -5, -5, +5, +8, -8, -8, +8 mV,
  then from 1400 ns +1, -1, -1, +1, +2, -2, -2, +2, +4, -4, -4, +4 mV, 200 ps edges; the sequence
  returns to the centre; .tran 20p 2600n); XDUT, vmov_cmp alone with 20 fF on STILL; and the XGN
  section, a second sensor copy driving nand3_lv as lock_detector wires XGN, with XGI (inv_lv ->
  good) and the srlatch R-input inverter load on its output.
- The request keeps every card, the options, the analysis and the corner definitions of the
  archive. Only its comment and the OSDI paths change, the latter to the bench's portable
  `@OSDI_DIR@` placeholder.
"""

import hashlib
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ARCHIVE = os.path.join("..", "20261205T145942Z-biasstep")
REFERENCE = os.path.join("..", "20261124T024845Z-stepprobe")
NETLIST = os.path.join("..", "..", "..", "..", "design", "netlist", "lock_detector.spice")
NETLIST_SHA256 = "1ee0e3e6da1f4f9f94c22eff667975d307bca933349aa9bc46d785347508de36"
PRE340_SHA256 = "5bb219ec885d7159f3b736f7d31b9fd43408bd1713161f5583974dbaebf9f627"
OSDI = ("psp103.osdi", "psp103_nqs.osdi", "r3_cmc.osdi", "mosvar.osdi")
VDD_CARD = "Vdd vdd 0 1.2\n"
COMMENT = [
    "vmov_cmp VCTRL step probe at candidate in-lock VCTRL biases on the #340 sensor, issue #346: the #276 probe "
    "(results/20261205T145942Z-biasstep) with its netlist head replaced by the committed #340 "
    "design/netlist/lock_detector.spice and its stimulus, cards, options and corners unchanged, at the tt/ss/ff "
    "reduced-set corners with the bench passive sections as in the archived probe.",
    "Not a graded spec result; simulated, never measured. Edges 1-12 are the archived +-3/+-5/+-8 mV "
    "sequence and their still cards are the archived cards; edges 13-24 append +1/-1, +2/-2 and +4/-4 mV "
    "from 1400 ns. The XGN section (nodes stillg, badg, goodg) exercises lock_detector's XGN nand3_lv "
    "with its other inputs enabling lock qualification; each x50 entry lists the times v(still) or "
    "v(badg) crosses half the corner's rail from 1 to 95 ns after the edge begins.",
]


def load_probe276():
    spec = importlib.util.spec_from_file_location("biasstep276", os.path.join(HERE, ARCHIVE, "make_probe.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


probe276 = load_probe276()
TAGS = probe276.TAGS


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def netlist():
    text = read(os.path.join(HERE, NETLIST))
    if sha256(text) != NETLIST_SHA256:
        raise SystemExit("make_probe: design/netlist/lock_detector.spice is not the #340 netlist (sha256 %s...)"
                         % NETLIST_SHA256[:8])
    return text


def archived(rel, tag, regenerate):
    """A committed file of the #276 archive, checked against a fresh generation by its own script."""
    path = os.path.join(HERE, ARCHIVE, rel % tag)
    text = read(path)
    if text != regenerate():
        raise SystemExit("make_probe: %s was not reproduced by the archive's make_probe.py" % rel % tag)
    return text


def deck(tag):
    lines = archived("decks/vmov_step_%s.spice", tag, lambda: probe276.deck(
        tag, os.path.join(HERE, REFERENCE, "decks", "vmov_step.spice"))).splitlines(keepends=True)
    if sha256("".join(lines[:probe276.HEAD_LINES])) != PRE340_SHA256:
        raise SystemExit("make_probe: the #276 %s deck does not carry the pre-#340 netlist" % tag)
    rest = lines[probe276.HEAD_LINES:]
    first = [i for i, line in enumerate(rest) if line.startswith("Vctrl vctrl 0 PWL(0 ")]
    if (len(first) != 1 or first[0] == 0 or rest[first[0] - 1] != VDD_CARD
            or any(line.strip() and not line.startswith("*") for line in rest[:first[0] - 1])):
        raise SystemExit("make_probe: the #276 %s deck body is not a comment block followed by cards" % tag)
    cards = rest[first[0] - 1:]
    centre = probe276.CENTRE_MV[tag] / 10000.0
    pwl = cards[1].split()
    if float(pwl[4]) != centre or float(pwl[6]) != centre:
        raise SystemExit("make_probe: the #276 %s deck is not quiet at %s V" % (tag, centre))
    return "".join([netlist(), "\n"] + comment(tag) + cards)


def comment(tag):
    centre = probe276.volts(probe276.CENTRE_MV[tag])
    return [
        "* vmov_cmp VCTRL step probe body at VCTRL centre %s V (issue #346: the #276 probe on the #340\n" % centre,
        "* sensor). Not a design.\n",
        "* Deck = design/netlist/lock_detector.spice (the #340 vmov_cmp, sha256 %s...), then the body of\n"
        % NETLIST_SHA256[:8],
        "* the #276 probe (results/20261205T145942Z-biasstep/decks/vmov_step_%s.spice), byte for byte:\n" % tag,
        "* VCTRL quiet at the centre, then one edge every 100 ns from 100 ns: +3, -3, -3, +3, +5, -5, -5,\n",
        "* +5, +8, -8, -8, +8 mV, and from 1400 ns +1, -1, -1, +1, +2, -2, -2, +2, +4, -4, -4, +4 mV at the\n",
        "* same 200 ps edge and 100 ns spacing; the sequence returns to the centre (.tran 20p 2600n).\n",
        "* XDUT: vmov_cmp alone, STILL loaded with 20 fF as in the archived probe; read over the 60 ns after\n",
        "* each edge. XGN section: XDUTG, a second copy of the sensor, drives XGN (nand3_lv) as\n",
        "* lock_detector wires it (XGN s1 s2_n still bad) with s1 and s2_n at vdd, so lock qualification is\n",
        "* enabled; XGI (inv_lv -> good) loads bad as in lock_detector and XIR adds the srlatch R-input load.\n",
    ]


def request(tag):
    req = json.loads(archived("requests/vmov_step_%s.request.json", tag, lambda: probe276.request(
        tag, os.path.join(HERE, REFERENCE, "requests", "vmov_step.request.json"))))
    if req["measurements"] != probe276.measurements() or req["analysis"]["args"] != "20p %dn" % probe276.TRAN_END_NS:
        raise SystemExit("make_probe: the #276 %s request does not carry the archived cards" % tag)
    if [os.path.basename(p) for p in req["options"]["osdi_preload"]] != list(OSDI):
        raise SystemExit("make_probe: the #276 %s request does not preload the four archived OSDI models" % tag)
    req["_comment"] = COMMENT
    req["options"]["osdi_preload"] = ["@OSDI_DIR@/%s" % name for name in OSDI]
    return json.dumps(req, indent=2)


def generate():
    files = {}
    for tag in TAGS:
        files[os.path.join("decks", "vmov_step_%s.spice" % tag)] = deck(tag)
        files[os.path.join("requests", "vmov_step_%s.request.json" % tag)] = request(tag)
    return files


def main(argv):
    check = "--check" in argv[1:]
    args = [a for a in argv[1:] if a != "--check"]
    if len(args) > 1:
        raise SystemExit(__doc__)
    out_dir = args[0] if args else HERE
    files = generate()
    stale = []
    for rel, text in sorted(files.items()):
        path = os.path.join(out_dir, rel)
        if check:
            try:
                current = read(path)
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
