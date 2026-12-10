#!/usr/bin/env python3
"""Generate dll_top.gds -- the top-level assembly of design/netlist/dll_top.spice
(issue #367, T1 item 2, slice 3 of #25).

Every instance is the committed stream of its sub-cell (layout/<cell>/<cell>.gds,
copied hierarchically without its pin labels: a child's labels name nets inside
that child, and the top labels only its own nets). The instances, their pin
order and the wiring are read from the committed netlist, so the assembly
follows the netlist and not a copy of it:

    XDL XPFD XCP XBIAS XLF XVBP XSUP XLOCK   (netlist order, left to right)

Floorplan: one row, bottoms on y = 0, CELL_GAP between streams. Routing is a
two-layer channel above the row:

  * each connected pin reaches Metal3 through one Via2 on its own Metal2 track
    (a pin label may sit off its track, so the Via2 goes on the track's slice
    at the label's y, as near the label as a free column allows, and clear of
    the taps' risers where the track has room) and rises on
    one Metal3 vertical to the channel;
  * every net owns one Metal4 horizontal track in the channel, joined to its
    verticals by Via3;
  * `loop_filter` is a bare MIM capacitor: VCTRL is on TopMetal1 and VSS on its
    Metal5 plate, reached by a TopVia1 / Via4 stack to Metal4 and Via3 to Metal3.

The generator refuses a vertical that would touch a child's Metal3 or another
vertical, and asserts that every pin of every multi-pin net got a connection.
Only netlist ports are labelled (Metal4 text), on the left end of their track.

The taps T0..T8 ride a matched bus (issue #416): consecutive tracks between
the two supply rails, so a switching tap run neighbours only another tap or a
rail. Every tap's route is the heaviest tap's. Its main vertical rises from its
pin to the highest tap track, whatever its own, so all nine are one length; its
Metal4 run is as long as the longest; and every drop a tap makes into another
block (T4 to the supervisor; T8 to the PFD, the supervisor and the lock
detector) is copied at the same offset and length onto every other tap as a
dummy, so what sits on each track is one rigid copy of what sits on the last.
The risers off the delay line's full-width pin tracks (REF, vbp, VCTRL, VDD,
VSS) keep TAP_CLEAR from T0's riser, which sits on a 0.6 um pin beside them.
What the netlist connects to a tap is not matched: the input of each fan-out
destination stays a load only its tap drives.

This is placement and connection only: it claims no DRC or LVS closure
(#26, #27), no extraction and no phase accuracy.

Run from the repo root (build.sh builds the sub-cells first):

    layout/build.sh
    uv run --with klayout==0.30.13 python3 layout/dll_top/generate.py
"""

from __future__ import annotations

import os
import re
import sys

import klayout.db as kdb

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
NETLIST = os.path.join(ROOT, "design", "netlist", "dll_top.spice")
OUT = os.path.join(HERE, "dll_top.gds")

sys.path.insert(0, os.path.dirname(HERE))
from matched import check_matched_taps, plan_tap_bus  # noqa: E402

DBU = 0.001
CELL_GAP = 20.0        # um between neighbouring streams
CHANNEL_GAP = 6.0      # um from the tallest stream to the first track
TRACK_PITCH = 2.5      # um between channel tracks
W_SIG, W_SUP = 0.6, 2.0   # Metal4 track widths
W3 = 0.3               # Metal3 vertical width
V_PITCH = 0.6          # minimum centre pitch between two Metal3 verticals
M3_CLEAR = 0.45        # clearance kept from any child Metal3
END = 0.3              # um of metal past the outermost via, on a run end and a riser end
TAP_CLEAR = 5.0        # um another riser keeps from a tap's main vertical, where its pin
                       # track has room
DUMMY_SEEK = 2.0       # um either side of a dummy's place searched for a free column
VIA = 0.19
VIA_TOP = 0.42

M2, M2_TEXT = (10, 0), (10, 25)
M3, M4, M5 = (30, 0), (50, 0), (67, 0)
VIA2, VIA3, VIA4, TVIA1 = (29, 0), (49, 0), (66, 0), (125, 0)
M4_TEXT, M5_TEXT, TM1_TEXT = (50, 25), (67, 25), (126, 25)
SUPPLY = ("VDD", "VSS")
BAND_X = 2000.0        # um: half-width of the Metal2 search band at a label
BAND_Y = 0.02          # um: half-height of that band


def U(x):
    return int(round(x / DBU))


def parse_netlist(path):
    """-> (ports, [(inst, subckt, [net per pin], [pin names])]) for dll_top."""
    pins_of, body, cur = {}, [], None
    for raw in open(path):
        line = raw.strip()
        if line.startswith(".subckt"):
            tok = line.split()
            pins_of[tok[1]] = tok[2:]
            cur = tok[1] if tok[1] == "dll_top" else None
            continue
        if line.startswith(".ends"):
            cur = None
            continue
        if cur == "dll_top" and re.match(r"X\S+\s", line):
            body.append(line.split())
    insts = []
    for tok in body:
        sub = tok[-1]
        nets = tok[1:-1]
        if len(nets) != len(pins_of[sub]):
            raise ValueError(f"{tok[0]}: {len(nets)} nets for {sub}{pins_of[sub]}")
        insts.append((tok[0], sub, nets, pins_of[sub]))
    return pins_of["dll_top"], insts


class Child:
    """One sub-cell stream: its shapes copied into the top layout, and where
    each of its pins can be reached (child frame, then offset by (dx, dy))."""

    def __init__(self, top_ly, name, sub):
        self.name = name
        gds = os.path.join(ROOT, "layout", sub, sub + ".gds")
        src = kdb.Layout()
        src.read(gds)
        self.src_top = src.top_cell()
        # Labels name nets inside the child: read them, then strip them.
        flat = src.create_cell("_flat")
        flat.copy_tree(self.src_top)
        flat.flatten(-1, True)
        self.labels = {}   # (layer, datatype) -> {text: (x, y)} um
        for li in src.layer_indexes():
            info = src.get_info(li)
            for s in flat.shapes(li).each():
                if s.is_text():
                    self.labels.setdefault((info.layer, info.datatype), {})[
                        str(s.text.string)] = (s.text.x * DBU, s.text.y * DBU)
        self.region = {}
        for li in src.layer_indexes():
            info = src.get_info(li)
            r = kdb.Region(flat.shapes(li))
            self.region[(info.layer, info.datatype)] = r.merged()
        bb = flat.bbox()
        self.bbox = (bb.left * DBU, bb.bottom * DBU, bb.right * DBU, bb.top * DBU)
        src.delete_cell(flat.cell_index())
        for ci in [self.src_top.cell_index()] + list(self.src_top.called_cells()):
            cell = src.cell(ci)
            for li in src.layer_indexes():
                for s in list(cell.shapes(li).each()):
                    if s.is_text():
                        cell.shapes(li).erase(s)
        self.cell = top_ly.create_cell(sub)
        self.cell.copy_tree(self.src_top)
        self.dx = self.dy = 0.0

    def place(self, x_left):
        self.dx = x_left - self.bbox[0]
        self.dy = -self.bbox[1]

    def at(self, x, y):
        return x + self.dx, y + self.dy

    def x1(self):
        return self.bbox[2] + self.dx

    def top_y(self):
        return self.bbox[3] + self.dy

    def label_at(self, pin):
        for layer in (M2_TEXT, TM1_TEXT, M5_TEXT):
            if pin in self.labels.get(layer, {}):
                return layer, self.labels[layer][pin]
        raise KeyError(f"{self.name}: no label for pin {pin}")

    def pin(self, pin):
        """-> (kind, x0, x1, y, label_x): kind 'm2' with a track slice [x0, x1]
        at y, or 'm5' / 'tm1' with the point (x0 == x1) in the child frame;
        label_x is the label's x in the child frame.

        A Metal2 pin label is accepted on a track only when the label lies on
        it, or when that track is the only wide Metal2 at the label's y (a cp
        label may sit off its track). Anything else is ambiguous and raises."""
        layer, (lx, ly) = self.label_at(pin)
        if layer == M2_TEXT:
            row = self.region[M2] & kdb.Region(
                kdb.Box(U(lx - BAND_X), U(ly - BAND_Y), U(lx + BAND_X), U(ly + BAND_Y)))
            cands = []
            for p in row.merged().each():
                b = p.bbox()
                lo, hi = b.left * DBU, b.right * DBU
                if hi - lo >= 0.5:
                    cands.append((lo, hi))
            on = [c for c in cands if c[0] <= lx <= c[1]]
            if len(on) == 1:
                best = on[0]
            elif not on and len(cands) == 1:
                best = cands[0]
            elif not cands:
                raise AssertionError(f"{self.name}.{pin}: no Metal2 track at y={ly}")
            else:
                raise AssertionError(
                    f"{self.name}.{pin}: label x={lx} y={ly} is "
                    f"{'on several' if on else 'on none of the'} Metal2 tracks "
                    f"{cands}; refusing to guess")
            return "m2", best[0], best[1], ly, lx
        return ("tm1" if layer == TM1_TEXT else "m5"), lx, lx, ly, lx


TAP_SOURCE = "delay_line"   # the instance whose T<k> pins drive the taps


def tap_names(insts):
    """The delay line's tap pins, T<k>, in numeric order."""
    pins = [p for _name, sub, _nets, pins in insts if sub == TAP_SOURCE for p in pins]
    return sorted((p for p in pins if re.fullmatch(r"T\d+", p)), key=lambda p: int(p[1:]))


def tap_routes(top, taps):
    """Issue #416's measurement on a drawn `dll_top` cell, per tap: the Metal4
    run under the tap's port label, its length, the Metal3 risers landing on
    it through Via3 (one length each), how many Via3 join them, where the
    label is, the riser that carries the tap off the delay line (`riser`) and
    the rest of the route as one Region per layer (`bus`) -> {tap: {"run": um,
    "verticals": [um], "vias": n, "at": Point, "riser": Region, "bus":
    {layer: Region}}}. Top-level shapes only: a child's own Metal3 is never a
    tap's."""
    ly = top.layout()

    def own(k):
        return kdb.Region(top.shapes(ly.layer(*k))).merged()

    m3, m4, v3 = own(M3), own(M4), own(VIA3)
    routes = {}
    for s in top.shapes(ly.layer(*M4_TEXT)).each():
        name = str(s.text.string)
        if name not in taps:
            continue
        at = kdb.Point(s.text.x, s.text.y)
        run = m4.interacting(kdb.Region(kdb.Box(at.x - 1, at.y - 1, at.x + 1, at.y + 1)))
        if run.count() != 1:
            raise AssertionError(f"{name}: its label is on {run.count()} Metal4 runs, not one")
        vias = v3.interacting(run)
        risers = m3.interacting(vias)
        vias = v3.interacting(risers)
        riser = risers.interacting(kdb.Region(kdb.Box(at.x - 1, at.y - 1, at.x + 1, at.y + 1)))
        if riser.count() != 1:
            raise AssertionError(f"{name}: {riser.count()} risers stand at its label, not one")
        routes[name] = {
            "run": run.bbox().width() * DBU,
            "verticals": sorted(p.bbox().height() * DBU for p in risers.each()),
            "vias": vias.count(),
            "at": at,
            "riser": riser,
            "bus": {M3: risers - riser, M4: run, VIA3: vias},
        }
    if sorted(routes) != sorted(taps):
        raise AssertionError(f"tap labels {sorted(routes)} are not {sorted(taps)}")
    return routes


def check_tap_copies(routes, taps):
    """The drawn-stream half of the tap-bus rule. Every tap's main riser is
    the last tap's moved to its own column, and what sits on its track -- the
    run, the drops and their copies, via for via -- is the last tap's moved by
    the offset between the two port labels, so a copy of a drop stands where
    its owner's does relative to the tap's own riser."""
    ref = routes[taps[-1]]
    for tap in taps[:-1]:
        got = routes[tap]
        dx, dy = ref["at"].x - got["at"].x, ref["at"].y - got["at"].y
        moved = got["riser"].transformed(kdb.Trans(kdb.Trans.R0, dx, 0))
        if not (moved ^ ref["riser"]).is_empty():
            raise AssertionError(f"{tap}: its main riser is not {taps[-1]}'s moved to its column")
        for lay in got["bus"]:
            moved = got["bus"][lay].transformed(kdb.Trans(kdb.Trans.R0, dx, dy))
            if not (moved ^ ref["bus"][lay]).is_empty():
                raise AssertionError(
                    f"{tap}: its layer {lay[0]}/{lay[1]} off the track is not {taps[-1]}'s"
                    f" moved by ({dx * DBU:.3f}, {dy * DBU:.3f}) um")


def main():
    ports, insts = parse_netlist(NETLIST)
    ly = kdb.Layout()
    ly.dbu = DBU
    top = ly.create_cell("dll_top")
    layer = {k: ly.layer(kdb.LayerInfo(*k)) for k in
             (M2, M3, M4, M5, VIA2, VIA3, VIA4, TVIA1, M4_TEXT)}

    children, x = {}, 0.0
    for name, sub, _nets, _pins in insts:
        ch = Child(ly, name, sub)
        ch.place(x)
        top.insert(kdb.CellInstArray(ch.cell.cell_index(),
                                     kdb.Trans(kdb.Trans.R0, U(ch.dx), U(ch.dy))))
        children[name] = ch
        x = ch.x1() + CELL_GAP
    x_end = x - CELL_GAP
    y_top = max(c.top_y() for c in children.values())

    # Net -> connections, in netlist order. A net with one connection and no
    # port (the supervisor's RST) has nothing to join and is left unwired.
    nets = {}
    for name, sub, conn, pins in insts:
        for net, pin in zip(conn, pins):
            nets.setdefault(net, []).append((name, pin))
    routed = [n for n in nets if len(nets[n]) > 1 or n in ports]
    if not all(p in routed for p in ports):
        raise AssertionError(f"ports without a net: {[p for p in ports if p not in routed]}")

    # Channel order: every other net in netlist order, then the tap bus -- the
    # taps on consecutive tracks between the two supply rails, so a switching
    # tap run neighbours only another tap or a rail, never VCTRL or a bias.
    taps = tap_names(insts)
    bus = [n for n in ("VDD",) + tuple(taps) + ("VSS",) if n in routed]
    if not all(t in bus for t in taps):
        raise AssertionError(f"taps without a net: {[t for t in taps if t not in bus]}")
    order = [n for n in routed if n not in bus] + bus
    track_y = {n: y_top + CHANNEL_GAP + TRACK_PITCH * k for k, n in enumerate(order)}

    m3_obst = kdb.Region()
    for ch in children.values():
        r = ch.region.get(M3)
        if r is not None and not r.is_empty():
            m3_obst += r.transformed(kdb.Trans(kdb.Trans.R0, U(ch.dx), U(ch.dy)))
    m3_obst = m3_obst.sized(U(M3_CLEAR))
    verticals = []   # x of every Metal3 vertical so far

    def rect(lay, x0, y0, x1, y1):
        top.shapes(layer[lay]).insert(kdb.Box(U(x0), U(y0), U(x1), U(y1)))

    def via(lay, cx, cy, size=VIA):
        rect(lay, cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2)

    def pick_x(lo, hi, want, y0, y1, clear=()):
        """The free Metal3 column nearest `want` in [lo, hi]. A column within
        TAP_CLEAR of an x in `clear` is taken only when nothing else is free."""
        n = int(round((hi - lo) / 0.05))
        cands = sorted((lo + 0.05 * i for i in range(n + 1)), key=lambda c: abs(c - want))
        near = None
        for cx in cands:
            if any(abs(cx - v) < V_PITCH for v in verticals):
                continue
            box = kdb.Box(U(cx - W3 / 2), U(y0 - END), U(cx + W3 / 2), U(y1 + END))
            if (m3_obst & kdb.Region(box)).is_empty():
                if not any(abs(cx - t) < TAP_CLEAR for t in clear):
                    return cx
                near = cx if near is None else near
        if near is None:
            raise AssertionError(
                f"no free Metal3 column in [{lo:.2f}, {hi:.2f}] y {y0:.2f}..{y1:.2f}")
        return near

    extent = {n: [None, None] for n in routed}
    wired = {n: 0 for n in routed}
    # Narrow Metal2 slices first: a long rail can move to any free column, a
    # short stub cannot, so the stubs claim theirs before the rails choose.
    todo = [(net, inst, pin) for net in routed for inst, pin in nets[net]]
    info = {(n, i, p): children[i].pin(p) for n, i, p in todo}
    todo.sort(key=lambda t: info[t][2] - info[t][1])
    source = {name for name, sub, _c, _p in insts if sub == TAP_SOURCE}
    tap_top = max(track_y[t] for t in taps)   # every tap's main vertical rises this far
    column, drops, tap_cols = {}, [], []      # a tap's main vertical; (tap, x, length) per drop
    for net, inst, pin in todo:
        ty = track_y[net]
        ch = children[inst]
        kind, lo, hi, py, lx = info[(net, inst, pin)]
        main = net in taps and inst in source
        if main and kind != "m2":
            raise AssertionError(f"{inst}.{pin} ({net}): a tap leaves on {kind}, not Metal2")
        y1 = tap_top if main else ty
        if kind == "m2":
            xl, xh = ch.at(lo + 0.12, 0)[0], ch.at(hi - 0.12, 0)[0]
            if xh < xl:
                xl = xh = (xl + xh) / 2
            py += ch.dy
            try:
                cx = pick_x(xl, xh, ch.at(lx, 0)[0], py, y1, tap_cols)
            except AssertionError as err:
                raise AssertionError(f"{inst}.{pin} ({net}): {err}") from None
            via(VIA2, cx, py)
            rect(M3, cx - W3 / 2, py - END, cx + W3 / 2, y1 + END)
        else:
            px, py = ch.at(lo, py)
            if kind == "tm1":
                via(TVIA1, px, py, VIA_TOP)
                rect(M5, px - 0.5, py - 0.5, px + 0.5, py + 0.5)
            else:
                px += 2.0   # inside the plate, off its edge
            cx = pick_x(px, px, px, py, ty)
            via(VIA4, cx, py)
            rect(M4, cx - 0.25, py - 0.25, cx + 0.25, py + 0.25)
            via(VIA3, cx, py)
            rect(M3, cx - W3 / 2, py - END, cx + W3 / 2, ty + END)
        via(VIA3, cx, ty)
        verticals.append(cx)
        if main:
            column[net] = cx
            tap_cols.append(cx)
        elif net in taps:
            drops.append((net, cx, ty - py + 2 * END))
        e = extent[net]
        e[0] = cx if e[0] is None else min(e[0], cx)
        e[1] = cx if e[1] is None else max(e[1], cx)
        wired[net] += 1

    for net in routed:
        if wired[net] != len(nets[net]):
            raise AssertionError(f"{net}: {wired[net]} of {len(nets[net])} pins wired")

    # The matched tap bus (issue #416): the longest run on every tap, and on
    # every tap but a drop's owner a dummy of that drop at the same offset
    # from the tap's own main vertical and of the same length.
    run, copies = plan_tap_bus(taps, column, track_y, drops, end=END)
    for tap in taps:
        ty = track_y[tap]
        for x, y0, y1 in copies[tap]:
            try:
                cx = pick_x(x - DUMMY_SEEK, x + DUMMY_SEEK, x, y0, y1 - END)
            except AssertionError as err:
                raise AssertionError(f"{tap}: dummy at x={x:.2f}: {err}") from None
            via(VIA3, cx, ty)
            rect(M3, cx - W3 / 2, y0, cx + W3 / 2, y1)
            verticals.append(cx)
        extent[tap][1] = max(extent[tap][1], column[tap] + run - 2 * END)

    for net in routed:
        w = W_SUP if net in SUPPLY else W_SIG
        ty = track_y[net]
        lo, hi = extent[net]
        rect(M4, lo - END, ty - w / 2, hi + END, ty + w / 2)
        if net in ports:
            top.shapes(layer[M4_TEXT]).insert(kdb.Text(net, U(lo), U(ty)))

    routes = tap_routes(top, taps)
    check_matched_taps(routes)
    check_tap_copies(routes, taps)

    opts = kdb.SaveLayoutOptions()
    opts.gds2_write_timestamps = False   # byte-reproducible rebuilds
    ly.write(OUT, opts)
    print("wrote", OUT, "instances", len(children), "nets", len(routed),
          "width", round(x_end, 1), "um")


if __name__ == "__main__":
    sys.exit(main())
