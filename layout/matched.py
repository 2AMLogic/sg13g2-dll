#!/usr/bin/env python3
"""The matched-pair rule for blocks built from Leaf streams (issue #366).

Stdlib only, so the unit tests run without klayout: `common.py` imports
these two functions and `Block.check_mirror_pair` adds the drawn-geometry
comparison on top.
"""

from __future__ import annotations

DBU = 0.001  # um per dbu, the grid every stream here is written on


def U(x):
    return int(round(x / DBU))


def mirror_transform(trans, axis_x):
    """Transform `trans` mirrored about the vertical line x = axis_x. A
    transform is (mirror, dx, dy) in dbu: mirror False is R0, True is M90
    (x -> -x), the two orientations `Block` places leaves in."""
    mirror, dx, dy = trans
    return (not mirror, U(2 * axis_x) - dx, dy)


def check_mirror_pair(pair_a, pair_b, axis_x):
    """Assert two placed leaves are one cell drawn as mirror images about
    x = axis_x (the PFD's XED_UP/XED_DN and XLU/XLD rule). A pair is
    (cell, (mirror, dx, dy)). A different cell, an offset of a single dbu or
    a missing mirror raises AssertionError."""
    cell_a, ta = pair_a
    cell_b, tb = pair_b
    if cell_a != cell_b:
        raise AssertionError(
            f"matched pair is not the same cell geometry: {cell_a} vs {cell_b}")
    want = mirror_transform(ta, axis_x)
    if tb != want:
        raise AssertionError(
            f"matched pair is not mirrored about x={axis_x:.3f}: "
            f"placed {tb}, expected {want}")
