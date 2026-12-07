#!/usr/bin/env python3
"""Print the T1 item-1 design-sources inventory from the tree it inventories.

`manifests/item-1-design-sources.json` was hand-kept. `klt signoff --attest 1`
hashes the paths the inventory lists and nothing else, so the list's
completeness was the whole claim and only an edit kept it complete: a cell
added to design/ without a row there was attested by nothing, and the
attestation still read `pass` (issue #369, after #95). This module derives both
lists from what the tree already states, so `scripts/check-signoff.sh --write`
rewrites the file and its check fails on any disagreement:

- `sources`: the .sch files directly under design/, then the .sym files, each
  sorted, then the two generator files under design/tools/.
- `derived`: one entry per BLOCKS row of design/netlist.sh, in that order.

The `description` is carried verbatim, counts included: change it here, never
in the JSON. Stdlib only; nothing is written.

    python3 -I design/tools/item1_inventory.py > manifests/item-1-design-sources.json
"""

from __future__ import annotations

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DESIGN = os.path.dirname(HERE)

DESCRIPTION = (
    "Design sources for sg13g2-dll: every schematic and symbol under design/ and the "
    "generator that draws 25 of them (design/tools/), plus the netlist design/netlist.sh "
    "exports for each of its ten tops. "
    "A derived netlist is fresh when design/netlist.sh --check --top <block> exits 0: it "
    "re-exports the block and diffs, and runs mksch.py --check over the generated drawings. "
    "Those checks need xschem, klt and the PDK, so they are local_only: run at --attest, "
    "skipped (but still hash-checked) under --attest --check in CI."
)
NETLIST = "design/netlist.sh"
GENERATORS = ("design/tools/cells.py", "design/tools/mksch.py")
DERIVED_GENERATOR = "design/netlist.sh (klt netlist --block)"

BLOCKS = re.compile(r"^BLOCKS=\(\n(.*?)^\)[ \t]*$", re.S | re.M)
ROW = re.compile(r'^[ \t]*"([^"]*)"[ \t]*$')


def tops(design):
    """The first word of every BLOCKS row of design/netlist.sh, in order."""
    with open(os.path.join(design, "netlist.sh"), encoding="utf-8") as fh:
        m = BLOCKS.search(fh.read())
    if not m:
        raise ValueError(f"{NETLIST}: BLOCKS=( ... ) not found")
    out = []
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        row = ROW.match(line)
        if not row or not row.group(1).split():
            raise ValueError(f"{NETLIST}: BLOCKS row is not a quoted word list: {line.strip()!r}")
        out.append(row.group(1).split()[0])
    if not out:
        raise ValueError(f"{NETLIST}: BLOCKS has no rows")
    return out


def inventory(design):
    """The item-1 inventory of the design/ directory `design`, as a dict."""
    names = sorted(os.listdir(design))
    sources = [f"design/{n}" for n in names if n.endswith(".sch")]
    sources += [f"design/{n}" for n in names if n.endswith(".sym")]
    derived = [
        {
            "path": f"design/netlist/{top}.spice",
            "generator": DERIVED_GENERATOR,
            "check": {"argv": [NETLIST, "--check", "--top", top], "local_only": True},
        }
        for top in tops(design)
    ]
    return {
        "schema_version": 1,
        "kind": "t1-attestation-inventory",
        "t1_item": 1,
        "description": DESCRIPTION,
        "sources": sources + list(GENERATORS),
        "derived": derived,
    }


def render(design):
    """The inventory of the design/ directory `design` as the committed bytes."""
    return json.dumps(inventory(design), indent=2) + "\n"


def main():
    try:
        sys.stdout.write(render(DESIGN))
    except (OSError, ValueError) as e:
        print(f"item1_inventory.py: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
