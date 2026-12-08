#!/usr/bin/env python3
"""The matched-pair rule for blocks built from Leaf streams (issue #366).

Stdlib only, so the unit tests run without klayout: `common.py` imports
these functions and `Block.check_mirror_pair` /
`Block.check_regular_array` add the drawn-geometry comparison on top.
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


def check_regular_array(placements, pitch):
    """The regular-array rule (issue #365, the delay line's XC1..XC8): every
    placement is the same cell at the first member's orientation, each one
    `pitch` um right of the one before. A placement is (cell, (mirror, dx,
    dy)) in dbu. A redrawn copy, a mirrored or shifted member, or a pitch
    that is not constant raises AssertionError."""
    cells = {cell for cell, _ in placements}
    if len(cells) != 1:
        raise AssertionError(
            f"regular array is not one cell geometry: {sorted(cells)}")
    mirror0, dx0, dy0 = placements[0][1]
    for k, (_cell, (mirror, dx, dy)) in enumerate(placements):
        if (mirror, dy) != (mirror0, dy0):
            raise AssertionError(
                f"regular array member {k} is not in member 0's orientation:"
                f" placed {(mirror, dx, dy)}, expected mirror {mirror0}, dy {dy0}")
        if dx - dx0 != k * U(pitch):
            raise AssertionError(
                f"regular array member {k} is not {pitch:.3f} um right of"
                f" member 0: dx {dx}, expected {dx0 + k * U(pitch)}")


def _span(route):
    """Total drawn Metal2 length of a route: the sum of its segment spans."""
    return sum(hi - lo for _y, lo, hi in route["segs"])


def check_matched_routes(ra, rb, name_a="a", name_b="b", tol=1e-6):
    """Two routes (`{"stubs": [(pin, x, y_pin, y_track)], "segs": [(y, lo,
    hi)]}`, as Block.build records them) are matched: the same number of
    stubs, the same drawn Metal2 length, and the same track height, so the
    Metal1 reach above the pins is equal. Raises AssertionError otherwise."""
    if len(ra["stubs"]) != len(rb["stubs"]):
        raise AssertionError(f"{name_a}/{name_b}: different stub counts")
    if abs(_span(ra) - _span(rb)) > tol:
        raise AssertionError(
            f"{name_a}/{name_b}: Metal2 length {_span(ra):.3f} != {_span(rb):.3f} um")
    ya = sorted(y for _p, _x, _yp, y in ra["stubs"])
    yb = sorted(y for _p, _x, _yp, y in rb["stubs"])
    if any(abs(u - v) > tol for u, v in zip(ya, yb)):
        raise AssertionError(f"{name_a}/{name_b}: stub track heights differ")


def check_tree_paths(route, axis_x, source_pin, tol=1e-6):
    """A tree net (trunk to `axis_x`, branches from it): every sink's Metal2
    path from the source terminal `source_pin` -- the trunk to the axis plus
    the sink's distance from it -- has the same length."""
    stubs = {p: x for p, x, _yp, _y in route["stubs"]}
    trunk = abs(stubs[source_pin] - axis_x)
    paths = {p: trunk + abs(x - axis_x) for p, x in stubs.items() if p != source_pin}
    if len(paths) < 2:
        raise AssertionError("tree net needs two sinks")
    if max(paths.values()) - min(paths.values()) > tol:
        raise AssertionError(
            "branch path lengths differ: "
            + ", ".join(f"{p} {v:.3f} um" for p, v in sorted(paths.items())))
