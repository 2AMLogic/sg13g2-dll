#!/usr/bin/env python3
"""Emit xschem .sch / .sym files for the cells in design/tools/cells.py.

The committed .sch/.sym files are the design sources; this module is the
drawing aid that produced them (xschem files are coordinate text and
label-driven connectivity is repetitive to type by hand). Connectivity is
label-driven: every device terminal carries a `lab_pin`, as in the sibling
`sg13g2-pll` schematics, so a net is its name and the exported netlist is
the thing to review.

    python3 -I design/tools/mksch.py            # (re)write design/*.sch, *.sym
    python3 -I design/tools/mksch.py --check    # fail if a committed file differs

Stdlib only. `--check` guards the *drawing* against the generator; the exported
netlists are guarded separately by design/netlist.sh --check.
"""

from __future__ import annotations

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DESIGN = os.path.dirname(HERE)

sys.path.insert(0, HERE)

XSCHEM_HEADER = "v {xschem version=3.4.8RC file_version=1.3"

# Terminal offsets (rot 0, flip 0) of the PDK / library symbols used.
NMOS = {"D": (20, -30), "G": (-20, 0), "S": (20, 30), "B": (20, 0)}
PMOS = {"D": (20, 30), "G": (-20, 0), "S": (20, -30), "B": (20, 0)}
CAP = {"c0": (0, -30), "c1": (0, 30)}

# Half-height the 220 row pitch leaves for a PDK device symbol (pins at +/- 30).
DEVICE_HH = 90

DEVICE_SYMS = {
    "nmos": ("sg13g2_pr/sg13_lv_nmos.sym", "sg13_lv_nmos", NMOS),
    "pmos": ("sg13g2_pr/sg13_lv_pmos.sym", "sg13_lv_pmos", PMOS),
}


class Port:
    def __init__(self, name, direction, side):
        self.name, self.direction, self.side = name, direction, side


def ports(spec):
    """'REF:i:l FB:i:l UP:o:r VDD:io:t VSS:io:b' -> [Port]."""
    out = []
    for tok in spec.split():
        name, direction, side = tok.split(":")
        out.append(Port(name, direction, side))
    return out


class Symbol:
    """Geometry of a generated subcircuit symbol (pin positions + file text)."""

    def __init__(self, name, port_list):
        self.name, self.ports = name, port_list
        left = [p for p in port_list if p.side == "l"]
        right = [p for p in port_list if p.side == "r"]
        top = [p for p in port_list if p.side == "t"]
        bot = [p for p in port_list if p.side == "b"]
        rows = max(len(left), len(right), 1)
        cols = max(len(top), len(bot), 1)
        self.hw = max(60, 20 * cols + 20)
        self.hh = max(40, 10 * rows + 20)
        self.pos = {}
        for side, plist in (("l", left), ("r", right)):
            for i, p in enumerate(plist):
                y = -10 * (len(plist) - 1) + 20 * i
                self.pos[p.name] = ((-self.hw if side == "l" else self.hw), y)
        for side, plist in (("t", top), ("b", bot)):
            for i, p in enumerate(plist):
                x = -10 * (len(plist) - 1) * 2 + 40 * i if len(plist) > 1 else 0
                # keep the first top/bottom pin left of centre like the sibling
                self.pos[p.name] = (x, (-self.hh if side == "t" else self.hh))

    def text(self):
        hw, hh = self.hw, self.hh
        lines = [
            XSCHEM_HEADER,
            f"* {self.name} -- generated symbol, see design/tools/mksch.py",
            "}",
            "G {}",
            'K {type=subcircuit',
            'format="@name @pinlist @symname"',
            'template="name=x1"',
            "}",
            "V {}",
            "S {}",
            "E {}",
            f"L 4 {-hw} {-hh} {hw} {-hh} {{}}",
            f"L 4 {hw} {-hh} {hw} {hh} {{}}",
            f"L 4 {-hw} {hh} {hw} {hh} {{}}",
            f"L 4 {-hw} {-hh} {-hw} {hh} {{}}",
        ]
        # pin order in the file = netlist pin order; must equal the .sch port order
        for p in self.ports:
            x, y = self.pos[p.name]
            d = {"i": "in", "o": "out", "io": "inout"}[p.direction]
            lines.append(f"B 5 {x - 2.5:g} {y - 2.5:g} {x + 2.5:g} {y + 2.5:g} {{name={p.name} dir={d}}}")
            if p.side == "l":
                lines.append(f"T {{{p.name}}} {x + 7:g} {y - 3:g} 0 0 0.15 0.15 {{layer=7}}")
            elif p.side == "r":
                lines.append(f"T {{{p.name}}} {x - 7 - 8 * len(p.name):g} {y - 3:g} 0 0 0.15 0.15 {{layer=7}}")
            elif p.side == "t":
                lines.append(f"T {{{p.name}}} {x - 4 * len(p.name):g} {y + 6:g} 0 0 0.15 0.15 {{layer=7}}")
            else:
                lines.append(f"T {{{p.name}}} {x - 4 * len(p.name):g} {y - 18:g} 0 0 0.15 0.15 {{layer=7}}")
        lines.append(f"T {{@symname}} {-hw + 5:g} {-hh - 30:g} 0 0 0.2 0.2 {{}}")
        lines.append(f"T {{@name}} {-hw + 5:g} {-hh - 50:g} 0 0 0.2 0.2 {{}}")
        return "\n".join(lines) + "\n"


def _int(v):
    """`-60.0` -> -60: the hand-written symbols sit on integer coordinates."""
    return int(v) if v == int(v) else v


_FILE_SYMBOLS = {}


def file_symbol(name):
    """Pin geometry of a hand-written symbol, design/<name>.sym (the delay-line
    cells), for a cell that instantiates one: CELLS does not hold it. Pins come
    back in the file's order, which is the netlist's pin order."""
    if name not in _FILE_SYMBOLS:
        path = os.path.join(DESIGN, f"{name}.sym")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        sym = Symbol.__new__(Symbol)
        sym.name, sym.ports, sym.pos, sym.hh = name, [], {}, 0.0
        for x1, y1, x2, y2, pin, direction in re.findall(
                r"^B 5 (-?[\d.]+) (-?[\d.]+) (-?[\d.]+) (-?[\d.]+) \{name=(\S+) dir=(\S+)\}", text, re.M):
            sym.ports.append(Port(pin, {"in": "i", "out": "o", "inout": "io"}[direction], None))
            sym.pos[pin] = tuple(_int((float(a) + float(b)) / 2) for a, b in ((x1, x2), (y1, y2)))
        for _, y1, _, y2 in re.findall(r"^L 4 (-?[\d.]+) (-?[\d.]+) (-?[\d.]+) (-?[\d.]+) \{\}", text, re.M):
            sym.hh = max(sym.hh, abs(float(y1)), abs(float(y2)))
        sym.hh = _int(sym.hh)
        _FILE_SYMBOLS[name] = sym
    return _FILE_SYMBOLS[name]


class Cell:
    """A schematic: ports, device and sub-cell instances, a title note."""

    def __init__(self, name, port_spec, note):
        self.name = name
        self.ports = ports(port_spec)
        self.note = note
        self.items = []  # (kind, ...)
        self.sym = Symbol(name, self.ports)

    # -- devices ---------------------------------------------------------
    def mos(self, inst, kind, w, l, **conn):
        """kind 'n'|'p'; conn: D, G, S, B net names."""
        self.items.append(("mos", inst, kind, w, l, conn))

    def cap(self, inst, w, l, c0, c1, m=1):
        self.items.append(("cap", inst, w, l, c0, c1, m))

    def res(self, inst, w, l, p, m, body="VSS"):
        """sg13g2 rppd resistor between nets p and m (body net `body`)."""
        self.items.append(("res", inst, w, l, p, m, body))

    def sub(self, inst, cell, **conn):
        self.items.append(("sub", inst, cell, conn))

    # -- emit ------------------------------------------------------------
    def schematic(self, lib):
        lines = [XSCHEM_HEADER, f"{self.name} -- {self.note}", "}", "G {}", "K {}", "V {}", "S {}", "E {}"]
        n = [0]

        def lab(x, y, net):
            n[0] += 1
            lines.append(f"C {{lab_pin.sym}} {x} {y} 0 0 {{name=l{n[0]} lab={net}}}")

        def symbol_of(cell):
            return lib[cell].sym if cell in lib else file_symbol(cell)

        def half_height(item):
            return symbol_of(item[2]).hh if item[0] == "sub" else DEVICE_HH

        # Five items per row on a 300 x 220 grid. A row is placed 220 below the
        # one above it, or further when the two rows' half heights (the leaves
        # are 70, delay_line 200, devices DEVICE_HH) leave less than 20 between
        # them, so no pin of two instances shares a point.
        rows = [self.items[i:i + 5] for i in range(0, len(self.items), 5)]
        ys, above = [], DEVICE_HH
        for row in rows:
            tall = max(half_height(it) for it in row)
            ys.append(ys[-1] + max(220, above + tall + 20) if ys else 0)
            above = tall
        for r, row in enumerate(rows):
            for col, it in enumerate(row):
                x, y = 300 * col, ys[r]
                if it[0] == "mos":
                    _, inst, kind, w, l, conn = it
                    sympath, model, offs = DEVICE_SYMS["nmos" if kind == "n" else "pmos"]
                    lines.append(
                        f"C {{{sympath}}} {x} {y} 0 0 {{name={inst} model={model} w={w} l={l} ng=1 m=1 spiceprefix=X}}"
                    )
                    for term in ("D", "G", "S", "B"):
                        dx, dy = offs[term]
                        lab(x + dx, y + dy, conn[term])
                elif it[0] == "cap":
                    _, inst, w, l, c0, c1, m = it
                    lines.append(
                        f"C {{sg13g2_pr/cap_cmim.sym}} {x} {y} 0 0 {{name={inst} model=cap_cmim w={w} l={l} m={m} spiceprefix=X}}"
                    )
                    lab(x, y - 30, c0)
                    lab(x, y + 30, c1)
                elif it[0] == "res":
                    _, inst, w, l, p, m, body = it
                    lines.append(
                        f"C {{sg13g2_pr/rppd.sym}} {x} {y} 0 0 {{name={inst} model=rppd w={w} l={l} body={body} b=0 m=1 spiceprefix=X}}"
                    )
                    lab(x, y - 30, p)
                    lab(x, y + 30, m)
                else:
                    _, inst, cell, conn = it
                    sym = symbol_of(cell)
                    lines.append(f"C {{{cell}.sym}} {x} {y} 0 0 {{name={inst}}}")
                    for p in sym.ports:
                        dx, dy = sym.pos[p.name]
                        lab(x + dx, y + dy, conn[p.name])
        # port pins down the left edge, in port order (= .subckt pin order)
        for i, p in enumerate(self.ports):
            sym = {"i": "ipin", "o": "opin", "io": "iopin"}[p.direction]
            lines.append(f"C {{{sym}.sym}} -400 {-300 + 40 * i} 0 0 {{name=p{i + 1} lab={p.name}}}")
        return "\n".join(lines) + "\n"


def write_all(cells, check=False):
    lib = {c.name: c for c in cells}
    bad = []
    for c in cells:
        for ext, text in (("sch", c.schematic(lib)), ("sym", c.sym.text())):
            path = os.path.join(DESIGN, f"{c.name}.{ext}")
            if check:
                cur = open(path, encoding="utf-8").read() if os.path.isfile(path) else None
                if cur != text:
                    bad.append(os.path.relpath(path, os.path.dirname(DESIGN)))
            else:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(text)
    return bad


def main(argv):
    from cells import CELLS  # noqa: E402  (sys.path set above)

    check = "--check" in argv
    bad = write_all(CELLS, check=check)
    if check:
        for b in bad:
            print(f"mksch: STALE {b} differs from design/tools/cells.py", file=sys.stderr)
        print("mksch: " + ("FAIL" if bad else "ok"), file=sys.stderr)
        return 1 if bad else 0
    print(f"mksch: wrote {len(CELLS)} cells to design/", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
