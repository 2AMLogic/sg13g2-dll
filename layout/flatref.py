#!/usr/bin/env python3
"""Flat per-cell LVS references for cells whose subckt is not a netlist root.

`klt lvs` 0.8.0 resolves `reference.top` only after `options.flatten_reference`
has run, and flattening removes every non-root subcircuit. A composite leaf
whose subckt lives inside another block's export (dffr_lv in
design/netlist/supervisor.spice) can therefore be compared neither with
`flatten_reference` (its top is gone) nor without it (the layout extracts
flat, the reference still instantiates inv_lv / nand2_lv / nand3_lv).

This module inlines every locally defined subcircuit of one named top into a
single flat `.subckt` -- instance.node for an inlined internal node,
name.instance for an inlined device, the convention klt's own reference
conversion uses -- so the result has exactly one root. Stdlib only; the
output is a pure function of the input text, so build.sh checks it
reproduces like a GDS.

    python3 -I layout/flatref.py <cell> <netlist.spice> [<top>]
"""

from __future__ import annotations

import re
import sys

SUBCKT = re.compile(r"^\.subckt\s+(\S+)\s*(.*)$", re.I)
ENDS = re.compile(r"^\.ends\b", re.I)


def parse_subckts(text):
    """({name: (pins, body_lines)}, order) for every .subckt in `text`;
    full-line comments and blank lines dropped. Calls match a definition
    case-insensitively, as SPICE does."""
    blocks, order, name, pins, body = {}, [], None, [], []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("*"):
            continue
        m = SUBCKT.match(line)
        if m:
            if name is not None:
                raise ValueError(f"nested .subckt {m.group(1)} inside {name}")
            if any("=" in p for p in m.group(2).split()):
                raise ValueError(f".subckt {m.group(1)} has parameters")
            name, pins, body = m.group(1), m.group(2).split(), []
            order.append(name)
            continue
        if ENDS.match(line):
            if name is None:
                raise ValueError(".ends without .subckt")
            blocks[name] = (pins, body)
            name = None
            continue
        if name is not None:
            body.append(line)
    if name is not None:
        raise ValueError(f".subckt {name} has no .ends")
    return blocks, order


def flatten(text, top):
    """The flat `.subckt top` as SPICE text: one root, PDK leaf cards only."""
    blocks, _ = parse_subckts(text)
    by_lower = {k.lower(): k for k in blocks}
    if top.lower() not in by_lower:
        raise ValueError(f"subckt {top} not found")
    top = by_lower[top.lower()]
    pins, body = blocks[top]
    out = []

    spelled = {}   # (path, lowercase node) -> the first spelling seen

    def resolve(t, mapping, path):
        """A node token: mapped if the level's mapping names it, else an
        internal node of the level's body, so prefixed with its path.
        SPICE node names are case-insensitive: the mapping is keyed by the
        lowercased formal pin, and an internal node keeps one spelling per
        level, so `A` and `a` are the same net at every depth."""
        key = t.lower()
        if key in mapping:
            return mapping[key]
        t = spelled.setdefault((tuple(path), key), t)
        return ".".join(path + [t]) if path else t

    def emit(body, mapping, path):
        for line in body:
            tok = line.split()
            head, rest = tok[0], tok[1:]
            target = by_lower.get(tok[-1].lower()) if head[0].upper() == "X" else None
            if target is not None:
                # A subcircuit call: an X card whose last token names a
                # local subckt. Its pins map to the caller's resolved nodes.
                cpins, cbody = blocks[target]
                args = tok[1:-1]
                if len(args) != len(cpins):
                    raise ValueError(
                        f"{head}: {len(args)} nodes for {target} ({len(cpins)} pins)")
                emit(cbody, dict(zip((p.lower() for p in cpins), (resolve(a, mapping, path) for a in args))),
                     path + [head])
                continue
            name = head if not path else head + "." + ".".join(path)
            # A leaf card is `X<name> <nodes> <model> <name=value>...`: the
            # model is the last token before the first parameter.
            first = next((k for k, t in enumerate(rest) if "=" in t), len(rest))
            cards, model, params = rest[:first - 1], rest[first - 1], rest[first:]
            out.append(" ".join([name] + [resolve(t, mapping, path) for t in cards]
                                + [model] + params))

    emit(body, {p.lower(): p for p in pins}, [])
    return "\n".join([f".subckt {top} {' '.join(pins)}"] + out + [f".ends {top}"]) + "\n"


def render(text, top, source):
    """`flatten` under a provenance header naming the source netlist."""
    return (f"* flat LVS reference for {top}: subckt {top} of {source} with its\n"
            f"* sub-circuits inlined by layout/flatref.py (issue #366); do not edit.\n"
            + flatten(text, top))


def main(argv):
    if len(argv) not in (3, 4):
        print(__doc__, file=sys.stderr)
        return 2
    cell, source = argv[1], argv[2]
    top = argv[3] if len(argv) == 4 else cell
    with open(source, encoding="utf-8") as fh:
        sys.stdout.write(render(fh.read(), top, source))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
