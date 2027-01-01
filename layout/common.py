#!/usr/bin/env python3
"""Shared helpers for the sg13g2-dll cell layouts (issue #190).

Each cell directory under layout/ holds a generate.py that builds its GDS
from two ingredients:

1. device footprints drawn by the pinned klt generators (`mos_array` for
   every sg13_lv_* MOS, `cap_array` for the loop filter's cap_cmim) --
   re-runnable requests with matched arrays and dummy units;
2. interconnect, body ties and pin labels drawn by this module through the
   `klayout.db` Python API (the construction pattern 2AMLogic/sg13g2-bandgap
   layout/ established; the `klt gen-compose` router cannot bus multi-pin
   nets across same-row blocks, so interconnect is drawn here instead).

Geometry conventions read from the klt 0.8.0 generator reports (verified
against every (w, l) this repo uses):

- unit activ spans local y [0, w] and x [0, 0.84 + l];
- S/D Metal1 pads are 0.42 wide: S at x [0, 0.42], D at x [0.42 + l,
  0.84 + l], each spanning the full activ height;
- the gate tab rises above activ; with gate_contact the gate Metal1 pad is
  0.42 wide centred on the activ centre, at local y [w + 0.50, w + 0.92].

Layer numbers are the curated sg13g2 deck table (src/klayout_tools/decks/
sg13g2.py at the pinned klt 0.8.0), not a private map.
"""

from __future__ import annotations

import json
import os
import subprocess

import klayout.db as kdb

from matched import DBU, U, check_mirror_pair, check_regular_array, mirror_transform  # noqa: E402
# (matched.py is in this directory, which the generators put on sys.path)

# --- curated sg13g2 deck layers --------------------------------------------
ACTIV = (1, 0)
GATPOLY = (5, 0)
NWELL = (31, 0)
CONT = (6, 0)
NSD = (7, 0)      # n+ implant: well tie inside NWell
PSD = (14, 0)     # p+ implant for pfets and substrate ties
M1 = (8, 0)
VIA1 = (19, 0)
M2 = (10, 0)
M3, M4, M5 = (30, 0), (50, 0), (67, 0)
VIA2, VIA3, VIA4 = (29, 0), (49, 0), (66, 0)
TV1 = (125, 0)
M2_TEXT = (10, 25)
M5_TEXT = (67, 25)
TM1_TEXT = (126, 25)

W1 = 0.30          # default Metal1 route width   (deck min 0.16)
W1_NARROW = 0.22   # squeezed stub where two stubs share one pad window
W2 = 0.40          # Metal2 route width           (deck min 0.20)
VIA = 0.19         # Via1 fixed size              (deck via1.width.1)
CLEAR_M1 = 0.20    # Metal1-Metal1 clearance kept (deck min 0.18)
CLEAR_M2 = 0.24    # Metal2-Metal2 clearance kept (deck min 0.21)
GATE_ENDCAP = 0.18   # Gat.c: full-width GatPoly beyond both Activ edges
PFET_PSD_ENC = 0.18  # pSD.c: enclosure of P+ Activ in NWell
PFET_GATE_PSD_ENC = 0.30  # pSD.i: enclosure of the low-voltage PFET channel
TAP_PSD_ENC = 0.03   # pSD.c1: enclosure of P+ substrate-tie Activ
PSD_SPACE = 0.31     # pSD.b: minimum implant spacing / notch
NWELL_ENC = 0.40   # NWell enclosure of pfet Activ (deck min 0.31)
PAD_W = 0.42       # generator S/D and gate Metal1 pad width


def klt_env():
    env = dict(os.environ)
    env.setdefault("PDK", "ihp-sg13g2")
    env.setdefault("PDK_ROOT", os.path.expanduser("~/share/pdk"))
    return env


def run_klt(args, *, version=None):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    command = [os.path.join(root, "scripts", "klt.sh")]
    if version is not None:
        command = ["uvx", "--from", f"klayout-tools=={version}", "klt"]
    return subprocess.run(
        command + args, capture_output=True, text=True,
        env=klt_env(), check=True).stdout


def _parse_json(stdout):
    return json.loads(stdout[stdout.index("{"):])  # skip uvx install notices


class Part:
    """One `klt gen` device block: its report plus derived pad geometry."""

    def __init__(self, name, generator, params, cell_dir, *, klt_version=None):
        self.name = name
        parts = os.path.join(cell_dir, "parts")
        os.makedirs(parts, exist_ok=True)
        self.gds = os.path.join(parts, name + ".gds")
        report_path = os.path.join(parts, name + ".json")
        stdout = run_klt(["gen", generator,
                          "--params", json.dumps(params),
                          "--cell-name", name,
                          "-o", self.gds,
                          "--format", "json"], version=klt_version)
        report = _parse_json(stdout)
        with open(report_path, "w") as fh:
            json.dump(report, fh, indent=1, sort_keys=True)
        self.flavor = params.get("flavor")
        self.w = params.get("w_um")
        self.l = params.get("l_um")
        self.bbox = report["bbox_um"]
        self.ports = {p["name"]: p for p in report["ports"]}

    @property
    def units(self):
        """Number of real units (dummies excluded)."""
        return sum(1 for n in self.ports if n.endswith("_S") and n.startswith("U"))

    # -- unit-local geometry (unit i = i-th real unit, dummies excluded) -----
    def unit_x(self, i):
        """x of unit i's activ LEFT edge, local frame."""
        return self.ports[f"U{i}_S"]["x_um"] - PAD_W / 2

    def pad_s(self, i):
        x = self.unit_x(i)
        return (x, x + PAD_W)

    def pad_d(self, i):
        # The report's port x is the pad centre. Read it rather than deriving
        # it from l: for l < 0.28 the generator pads the S/D metal clear of
        # the gate (issue #1187), which shifts the drain pad right by 0.12.
        c = self.ports[f"U{i}_D"]["x_um"]
        return (c - PAD_W / 2, c + PAD_W / 2)

    def pad_g(self, i):
        c = self.ports[f"U{i}_G"]["x_um"]
        return (c - PAD_W / 2, c + PAD_W / 2)


def mos_params(flavor, w, l, cols, dummy=1):
    """The `klt gen mos_array` request: the one contract every generator
    shares (rows=1 array, gate contact). `dummy` is the dummy ring count."""
    return {"rows": 1, "cols": cols, "dummy": dummy, "flavor": flavor,
            "w_um": w, "l_um": l, "topology": "array", "gate_contact": True}


def mos_part(name, flavor, w, l, cols, cell_dir, dummy=1):
    """One `mos_array` Part built from `mos_params`."""
    return Part(name, "mos_array", mos_params(flavor, w, l, cols, dummy),
                cell_dir)


MOS_FLOOR = 0.42   # klt 0.8.0 `gen mos_array` w_um floor: contact 0.16 + 2 x
                   # 0.13 enclosure margin, a generator-side limit (klayout-
                   # tools#1574 / #4851), not the deck's (Act.a 0.15, Cnt.c
                   # 0.07)


class NarrowPart(Part):
    """One unit MOS narrower than `klt gen mos_array` draws (the tap
    buffer's 0.25 um nfet, issue #365), drawn by hand in the generator's own
    unit frame so a Leaf routes it like any other unit.

    Same Activ strip, gate with its tab and 0.42 landing pads, 0.16 contacts
    and S/D Metal1 pads at the same x as a mos_array unit; only the S/D
    diffusion and pads widen to 0.32 um, hanging below the channel's top
    line (the "dog-bone" recipe klayout-tools documents for this case,
    examples/dogbone-terminal), so each contact keeps a 0.08 Activ enclosure
    (deck Cnt.c 0.07), the gate's landing pad keeps the generator's 0.10
    clearance above them (deck Gat.d 0.07) and 0.11 of unwidened shoulder
    separates each head from the gate. The channel under the gate stays `w`
    wide: that is the W klt lvs reads."""

    HEAD_ENC = 0.08

    def __init__(self, name, flavor, w, l, cell_dir):
        if w >= MOS_FLOOR:
            raise ValueError(f"{name}: w={w} is within klt gen mos_array's range")
        self.name, self.flavor, self.w, self.l = name, flavor, w, l
        parts = os.path.join(cell_dir, "parts")
        os.makedirs(parts, exist_ok=True)
        self.gds = os.path.join(parts, name + ".gds")
        # x as the generator's unit for this l: S at [0, 0.42], D at
        # [0.42 + l + pad, 0.84 + l + pad] (its 0.12 S/D padding for a gate
        # below 0.28), the gate and its landing pad centred on the Activ.
        pad = 0.12 if l < 0.28 else 0.0
        x1 = 0.84 + l + pad
        gx = x1 / 2
        c = 0.08                      # half contact
        hy0, cy = w - 2 * (c + self.HEAD_ENC), w - (c + self.HEAD_ENC)
        sx1 = PAD_W / 2 + c + self.HEAD_ENC
        dx0 = x1 - PAD_W / 2 - c - self.HEAD_ENC
        ly = kdb.Layout()
        ly.dbu = DBU
        cell = ly.create_cell(name)

        def box(layer, x0, y0, x1_, y1_):
            cell.shapes(ly.layer(*layer)).insert(
                kdb.Box(U(x0), U(y0), U(x1_), U(y1_)))

        box(ACTIV, 0.0, 0.0, x1, w)
        box(ACTIV, 0.0, hy0, sx1, w)
        box(ACTIV, dx0, hy0, x1, w)
        box(GATPOLY, gx - l / 2, 0.0, gx + l / 2, w + 0.10)
        box(GATPOLY, gx - PAD_W / 2, w + 0.10, gx + PAD_W / 2, w + 0.92)
        box(M1, 0.0, hy0, PAD_W, w)
        box(M1, x1 - PAD_W, hy0, x1, w)
        box(M1, gx - PAD_W / 2, w + 0.50, gx + PAD_W / 2, w + 0.92)
        for cx, cyy in ((PAD_W / 2, cy), (x1 - PAD_W / 2, cy), (gx, w + 0.71)):
            box(CONT, cx - c, cyy - c, cx + c, cyy + c)
        if flavor == "pfet":
            box(NWELL, -0.15, -0.15, x1 + 0.15, w + 0.92 + 0.15)
        opts = kdb.SaveLayoutOptions()
        opts.gds2_write_timestamps = False
        ly.write(self.gds, opts)
        self.bbox = {"x0": 0.0, "y0": hy0, "x1": x1, "y1": w + 0.92}
        self.ports = {
            "U0_S": {"name": "U0_S", "x_um": PAD_W / 2, "y_um": cy},
            "U0_D": {"name": "U0_D", "x_um": x1 - PAD_W / 2, "y_um": cy},
            "U0_G": {"name": "U0_G", "x_um": gx, "y_um": w + 0.71}}
        with open(os.path.join(parts, name + ".json"), "w") as fh:
            json.dump({"cell_name": name,
                       "generator": "hand-drawn dog-bone unit (below the"
                       " klt gen mos_array w_um floor, MOS_FLOOR)",
                       "flavor": flavor, "w_um": w, "l_um": l,
                       "bbox_um": self.bbox,
                       "ports": list(self.ports.values())}, fh, indent=1, sort_keys=True)


class _Placed:
    """A Part at a global origin; pads translated to the cell frame.

    `flip` mirrors the block about a horizontal axis so its gate tab points
    DOWN: y is still the activ bottom, the S/D x ranges are unchanged and
    the gate pad sits at [y - 0.92, y - 0.60] (the standard-cell pfet row,
    issue #366)."""

    def __init__(self, part, x, y, flip=False):
        self.part = part
        self.x = x
        self.y = y
        self.flip = flip

    def pad(self, i, term):
        x0, x1 = getattr(self.part, "pad_" + term)(i)
        return (self.x + x0, self.x + x1)

    def pad_centre(self, i, term):
        a, b = self.pad(i, term)
        return (a + b) / 2

    def activ_bottom(self):
        return self.y

    def activ_top(self):
        return self.y + self.part.w

    def gpad_top(self):
        return self.y + self.part.w + 0.92

    def gpad_bottom(self):
        return self.y - 0.92 if self.flip else self.y + self.part.w + 0.60

    def bbox(self):
        b = self.part.bbox
        if self.flip:
            return (self.x + b["x0"], self.y + self.part.w - b["y1"],
                    self.x + b["x1"], self.y + self.part.w - b["y0"])
        return (self.x + b["x0"], self.y + b["y0"],
                self.x + b["x1"], self.y + b["y1"])


class Cell:
    """One top cell: placed parts plus hand-drawn interconnect and labels.

    `mos_endcaps` applies the IHP Gat.c and pSD.i margins to every MOS
    footprint in this cell. Opt in per cell so the movement sensor redraw
    leaves the other blocks' committed streams unchanged.
    """

    def __init__(self, name, *, mos_endcaps=False):
        self.name = name
        self.mos_endcaps = mos_endcaps
        self.ly = kdb.Layout()
        self.ly.dbu = DBU
        self.top = self.ly.create_cell(name)
        self.m1_v = []   # (net, x0, x1, y0, y1) ledger for the self-check
        self.m2_h = []   # (net, y0, y1, x0, x1)
        self._part_cells = {}   # part name -> child cell (one per Part)

    # -- parts ---------------------------------------------------------------
    def place(self, part, ox, oy, flip=False):
        """Instantiate `part` with its activ bottom-left at (ox, oy); `flip`
        mirrors it about the horizontal axis (gate tab down)."""
        cell = self._part_cells.get(part.name)
        if cell is None:
            src = kdb.Layout()
            src.read(part.gds)
            if abs(src.dbu - DBU) > 1e-12:
                raise ValueError(
                    f"part {part.name}: GDS dbu {src.dbu} um != layout dbu {DBU} um")
            stop = src.top_cell()
            stop.flatten(-1, True)
            cell = self.ly.create_cell(part.name)
            for li in src.layer_indexes():
                info = src.get_info(li)
                tli = self.ly.layer(info)
                for s in stop.shapes(li).each():
                    cell.shapes(tli).insert(s)
            if part.flavor in ("nfet", "pfet"):
                active = kdb.Region(cell.shapes(self.ly.layer(*ACTIV))).merged()
                if self.mos_endcaps:
                    self._extend_gates(cell, active)
                if part.flavor == "pfet":
                    self._draw_psd(cell, active)
            self._part_cells[part.name] = cell
        if flip:
            trans = kdb.Trans(kdb.Trans.M0, U(ox), U(oy + part.w))
        else:
            trans = kdb.Trans(kdb.Trans.R0, U(ox), U(oy))
        self.top.insert(kdb.CellInstArray(cell.cell_index(), trans))
        return _Placed(part, ox, oy, flip)

    def place_mim(self, cap, x, y_top, y_bottom):
        """Place one cap_array unit and drop both plates onto Metal2 tracks.

        Align the TopMetal1 port with y_top. At y_bottom extend the Metal5
        plate to the left for a via stack outside the MIM. Return the two
        x coordinates the caller's tracks must reach.
        """
        top = cap.ports["C0_TOP"]
        bottom = cap.ports["C0_BOT"]
        origin_y = y_top - top["y_um"]
        if abs(y_bottom - (origin_y + bottom["y_um"])) + 0.6 > bottom["width_um"] / 2:
            raise ValueError(f"{cap.name}: bottom track misses Metal5 plate")
        self.place(cap, x, origin_y)

        def stack(cx, cy):
            for layer in (M4, M3):
                self.rect(layer, cx - 0.25, cy - 0.25, cx + 0.25, cy + 0.25)
            for layer in (VIA4, VIA3, VIA2):
                self.rect(layer, cx - VIA / 2, cy - VIA / 2, cx + VIA / 2, cy + VIA / 2)

        xt = x + top["x_um"]
        self.rect(TV1, xt - 0.21, y_top - 0.21, xt + 0.21, y_top + 0.21)
        self.rect(M5, xt - 0.5, y_top - 0.5, xt + 0.5, y_top + 0.5)
        stack(xt, y_top)
        xb = x + bottom["x_um"]
        self.rect(M5, xb - 1.6, y_bottom - 0.6, xb + 0.5, y_bottom + 0.6)
        stack(xb - 0.8, y_bottom)
        return xt, xb - 0.8

    def check_mirror_pair(self, inst_a, inst_b, axis_x):
        """The matched-pair rule over a hand-planned pair of
        `kdb.CellInstArray`s: the same child cell with mirrored transforms
        (`matched.check_mirror_pair`), and every layer's drawn shapes inside
        a's bbox equal those inside b's bbox after mirroring about axis_x
        (`check_mirrored_windows`)."""
        def placed(i):
            t = i.trans
            return (self.ly.cell(i.cell_index).name,
                    (t.is_mirror(), t.disp.x, t.disp.y))
        check_mirror_pair(placed(inst_a), placed(inst_b), axis_x)
        check_mirrored_windows(
            self.ly, self.top, inst_a.bbox(self.ly), inst_b.bbox(self.ly),
            axis_x, f"{self.name}: {{layer}} differs between the two mirrored "
            f"instances of {self.ly.cell(inst_a.cell_index).name}")

    def _extend_gates(self, cell, active):
        """Complete the klt 0.8.0 mos_array stripes before placement.

        The lower end is flush with Activ and the upper shoulders stop
        0.10 um above it. Grow only along y to keep L and the contact tab
        intact. The intersection includes the dummy channels at both ends.
        """
        shapes = cell.shapes(self.ly.layer(*GATPOLY))
        poly = kdb.Region(shapes)
        channels = active & poly
        extended = poly | channels.sized(0, U(GATE_ENDCAP), 2)
        shapes.clear()
        shapes.insert(extended)

    def _draw_psd(self, cell, active):
        """Draw the p+ select (pSD) over a pfet block's Activ.

        klt 0.8.0's mos_array declares no S/D implant role for the sg13g2
        pfet flavor and draws no mask, but the PDK runset derives P+ active
        as a drawn-mask AND (`pactiv_con = activ - gatpoly & psd`, antenna.drc
        in IHP-Open-PDK): without pSD every PMOS S/D is n+ as drawn, and the
        deck's implant-derived rules pass vacuously. IHP's own stdcells draw
        pSD over the pfet Activ and no nSD (n+ is the default), so the same
        is done here; the n-well tie islands lie outside the block's Activ
        and stay uncovered by pSD.
        """
        # The channel spans the full Activ height, so pSD.i needs a larger
        # margin than pSD.c at both gate ends.
        margin = PFET_GATE_PSD_ENC if self.mos_endcaps else PFET_PSD_ENC
        implant = active.sized(U(margin))
        # Each block occupies its own NWell. Close narrow gaps between the
        # enclosed fingers (including dummies) without shrinking their rings.
        half_space = U(PSD_SPACE / 2)
        implant = implant.sized(half_space).sized(-half_space)
        cell.shapes(self.ly.layer(*PSD)).insert(implant)
        # With P+ Activ now real, nwell.enclosing.pactiv.1 is live (it passed
        # vacuously before); the generator's own NWell margin is too tight for
        # it, so grow the well around the Activ to NWELL_ENC.
        cell.shapes(self.ly.layer(*NWELL)).insert(active.sized(U(NWELL_ENC)).merged())

    # -- primitive drawing ----------------------------------------------------
    def rect(self, layer, x0, y0, x1, y1):
        self.top.shapes(self.ly.layer(*layer)).insert(
            kdb.Box(U(min(x0, x1)), U(min(y0, y1)), U(max(x0, x1)), U(max(y0, y1))))

    def text(self, layer, s, x, y):
        self.top.shapes(self.ly.layer(*layer)).insert(
            kdb.Text(s, kdb.Trans(kdb.Trans.R0, U(x), U(y))))

    def _m1(self, net, x0, y0, x1, y1):
        self.rect(M1, x0, y0, x1, y1)
        self.m1_v.append((net, min(x0, x1), max(x0, x1),
                          min(y0, y1), max(y0, y1)))

    def m2(self, net, y, x0, x1):
        # 0.3 extension past both declared ends: every endpoint via (vertical
        # channel or stub) must land fully inside the track, not on its edge.
        x0, x1 = min(x0, x1) - 0.3, max(x0, x1) + 0.3
        self.rect(M2, x0, y - W2 / 2, x1, y + W2 / 2)
        self.m2_h.append((net, y - W2 / 2, y + W2 / 2, x0, x1))

    def via(self, _net, x, y):
        self.rect(VIA1, x - VIA / 2, y - VIA / 2, x + VIA / 2, y + VIA / 2)

    def label(self, net, x, y):
        self.text(M2_TEXT, net, x, y)

    # -- stubs: vertical Metal1 from a pad to a Metal2 track ------------------
    def stub_sd_dn(self, net, placed, i, term, y_track):
        """Extend an S/D pad DOWN from the activ bottom to y_track."""
        px0, px1 = placed.pad(i, term)
        c = (px0 + px1) / 2
        x0, x1 = c - W1 / 2, c + W1 / 2
        self._m1(net, x0, y_track - 0.15, x1, placed.activ_bottom() + 0.20)
        self.via(net, (x0 + x1) / 2, y_track)

    def stub_g_up(self, net, placed, i, y_track):
        """Extend the gate pad UP from the gate-tab top to y_track."""
        px0, px1 = placed.pad(i, "g")
        c = (px0 + px1) / 2
        x0, x1 = c - W1 / 2, c + W1 / 2
        self._m1(net, x0, placed.gpad_top(), x1, y_track + 0.15)
        self.via(net, (x0 + x1) / 2, y_track)

    def stub_d_up(self, net, placed, i, y_track):
        """D pad exits UP to the right of its own gate tab (diode ties)."""
        gx1 = placed.pad(i, "g")[1]
        dx0, dx1 = placed.pad(i, "d")
        x0 = max(gx1 + 0.22, dx0 + 0.01)
        x1 = x0 + W1_NARROW
        assert x1 <= dx1 + 1.0, (placed.part.name, i, x0, x1, dx1)
        self._m1(net, x0, placed.activ_top(), x1, y_track + 0.15)
        self.via(net, (x0 + x1) / 2, y_track)

    def stub_s_up(self, net, placed, i, y_track):
        """S pad exits UP to the left of its own gate tab."""
        sx0, _ = placed.pad(i, "s")
        gx0 = placed.pad(i, "g")[0]
        x0 = sx0 + 0.01
        x1 = min(x0 + W1_NARROW, gx0 - 0.20)
        if U(x1) <= U(x0):
            raise ValueError(
                f"stub_s_up {placed.part.name}[{i}]: source window "
                f"[{x0:.3f}, {x1:.3f}] has no width on the grid")
        self._m1(net, x0, placed.activ_top(), x1, y_track + 0.15)
        self.via(net, (x0 + x1) / 2, y_track)

    def vrun(self, net, x, y0, y1):
        """Free vertical Metal1 run (routing channels between blocks)."""
        self._m1(net, x - W1 / 2, y0 - 0.15, x + W1 / 2, y1 + 0.15)

    def vlink(self, net, x, y0, y1):
        """vrun with a via at both ends: joins two Metal2 tracks."""
        self.vrun(net, x, y0, y1)
        self.via(net, x, y0)
        self.via(net, x, y1)

    # -- body ties -------------------------------------------------------------
    def psub_tap(self, x, y_island_bottom, net, y_track):
        """p+ substrate-tie island (Activ+pSD+Cont+Metal1) dropped to a
        Metal2 track -- ties every nfet body to the named net."""
        self.rect(ACTIV, x, y_island_bottom, x + 0.6, y_island_bottom + 0.6)
        self.rect(PSD, x - TAP_PSD_ENC, y_island_bottom - TAP_PSD_ENC,
                  x + 0.6 + TAP_PSD_ENC, y_island_bottom + 0.6 + TAP_PSD_ENC)
        c = 0.22
        self.rect(CONT, x + c, y_island_bottom + c,
                  x + 0.6 - c, y_island_bottom + 0.6 - c)
        self.rect(M1, x - 0.2, y_island_bottom + 0.1, x + 0.8,
                  y_island_bottom + 0.5)
        xc = x + 0.3
        self._m1(net, xc - W1 / 2, y_track - 0.15, xc + W1 / 2, y_island_bottom + 0.3)
        self.via(net, xc, y_track)

    def well_tie(self, placed, net, y_track, side="right"):
        """n+ well tie for one placed pfet block: extend the block's NWell
        past its lower corner, put an nSD island inside the extension,
        drop to the Metal2 track. The extension overlaps the block's own
        well (one merged net), so the pfet bodies resolve to `net`. The
        track normally lies under the block; one over it (a Block's VDD
        rail) is reached by rising from the island instead."""
        bb = placed.bbox()
        ab = placed.activ_bottom()
        if side == "right":
            ext = (bb[2] - 0.25, bb[2] + 1.75)
            ix0, ix1 = bb[2] + 0.45, bb[2] + 1.05
        else:
            ext = (bb[0] - 1.75, bb[0] + 0.25)
            ix0, ix1 = bb[0] - 1.05, bb[0] - 0.45
        self.rect(NWELL, ext[0], ab - 1.15, ext[1], ab + 0.70)
        iy0, iy1 = ab - 0.90, ab - 0.30
        self.rect(ACTIV, ix0, iy0, ix1, iy1)
        self.rect(NSD, ix0, iy0, ix1, iy1)
        c = 0.22
        self.rect(CONT, ix0 + c, iy0 + c, ix1 - c, iy1 - c)
        self.rect(M1, ix0 - 0.2, iy0 + 0.1, ix1 + 0.2, iy1 - 0.1)
        xc = (ix0 + ix1) / 2
        if y_track < iy0:
            self._m1(net, xc - W1 / 2, y_track - 0.15, xc + W1 / 2, iy0 + 0.2)
        else:
            self._m1(net, xc - W1 / 2, iy0 + 0.2, xc + W1 / 2, y_track + 0.15)
        self.via(net, xc, y_track)

    # -- self-check + output ----------------------------------------------------
    def check(self):
        """Collision self-check over the routing ledgers only.

        M1: different nets recorded in `m1_v` whose vertical overlap exceeds
        0.30 um and whose x gap is below CLEAR_M1. Directly drawn M1 (the
        body-tie pads in psub_tap / well_tie) is not in the ledger and is not
        covered; DRC is the real check."""
        problems = []
        for a in range(len(self.m1_v)):
            for b in range(a + 1, len(self.m1_v)):
                (na, ax0, ax1, ay0, ay1), (nb, bx0, bx1, by0, by1) = \
                    self.m1_v[a], self.m1_v[b]
                if na == nb:
                    continue
                gap_x = max(ax0, bx0) - min(ax1, bx1)
                if gap_x < CLEAR_M1 and min(ay1, by1) - max(ay0, by0) > 0.30:
                    problems.append(
                        f"M1 {na} x[{ax0:.2f},{ax1:.2f}] y[{ay0:.2f},{ay1:.2f}]"
                        f" vs {nb} x[{bx0:.2f},{bx1:.2f}] y[{by0:.2f},{by1:.2f}]"
                        f" gap {gap_x:.2f}")
        for a in range(len(self.m2_h)):
            for b in range(a + 1, len(self.m2_h)):
                (na, ay0, ay1, ax0, ax1), (nb, by0, by1, bx0, bx1) = \
                    self.m2_h[a], self.m2_h[b]
                if na == nb:
                    continue
                gap_y = max(ay0, by0) - min(ay1, by1)
                if gap_y < CLEAR_M2 and min(ax1, bx1) - max(ax0, bx0) > 0:
                    problems.append(
                        f"M2 {na} y[{ay0:.2f},{ay1:.2f}] x[{ax0:.2f},{ax1:.2f}]"
                        f" vs {nb} y[{by0:.2f},{by1:.2f}] x[{bx0:.2f},{bx1:.2f}]"
                        f" gap {gap_y:.2f}")
        if problems:
            raise AssertionError("routing collisions:\n  " + "\n  ".join(problems))

    def write(self, path):
        self.check()
        opts = kdb.SaveLayoutOptions()
        opts.gds2_write_timestamps = False  # byte-reproducible rebuilds
        self.ly.write(path, opts)


# --- standard-cell leaves (issue #366) -----------------------------------------
STUB_W = 0.22          # narrow stub beside a gate tab (Via1 0.19 + 2 x 0.015)
FOOT = 0.30            # drain foot over the pad before the run beside the tab
TRACK_PITCH = 0.70     # Metal2 track pitch inside a band (W2 + CLEAR_M2)
BLOCK_GAP = 1.50       # activ-to-activ gap between a row's blocks: keeps the
                       # per-block NWells 0.70 apart (deck nwell.space.1 0.62)
MARGIN = 2.50          # leaf edge to its first shape: the parent's access
                       # columns, then the leaf's own rail-link columns
ACCESS_X = (0.35, 0.95)  # access-column offsets from either leaf edge
SPARE_X = 1.55           # fifth column, from the edge a mirrored leaf takes from
LINK_X = 0.50           # first rail-link column, left of the first activ's
                       # S pad edge (0.35 clear of it); VDD link, then VSS
LINK_PITCH = 0.50
TAP_GAP = 0.50         # nfet row right end to the p+ substrate tie
RAILS = ("VDD", "VSS")


class Leaf(Cell):
    """A standard-cell style logic leaf (issue #366).

    Floorplan, nfet row at y = 0 with the gate tabs up and the pfet row
    mirrored above a channel of Metal2 signal tracks:

        VDD rail    Metal2 above the well ties
        well ties   one n+ island above each pfet block
        pfet row    mirrored mos_array blocks, activ bottom HP, gate tabs down
        channel     one full-width Metal2 track per signal net
        nfet row    mos_array blocks, activ bottom 0, gate tabs up
        bottom      full-width Metal2 tracks for nets that join only nfet
                    S/D pads (series-stack nodes), then the VSS rail

    Every connection is one straight vertical Metal1 stub from a pad to its
    net's track, with a single Via1 where they meet. Sources leave on the
    side away from the gate tab (nfet down, pfet up), W1 wide from the pad
    centre; a drain leaving on the tab side runs beside the 0.42 gate pad
    with a foot over its own pad, and so does a source whose net is on the
    tab side (the delay cell's starved pfets, issue #365), on the left of
    the tab; series-stack nodes join below the row.
    Nets are placed in the channel so that an nfet-side stub and a
    pfet-side stub of different nets in one column never overlap: the
    pfet-side net's track is above the nfet-side net's. Everything else
    crosses only as Metal1 over Metal2 with no via. Tracks and rails span
    the full cell width, and both MARGIN bands hold no Metal1 except the
    leaf's own rail-link columns (LINK_X inward from the first activ), so a
    parent can drop a Via1 onto any pin track at ACCESS_X from either edge.
    """

    def __init__(self, name, pins, here, *, mos_endcaps=False):
        super().__init__(name, mos_endcaps=mos_endcaps)
        self.pins = list(pins)
        self.here = here
        self._parts = {}
        self._intents = []
        self.bounds = None    # (x0, x1, y_vss, y_vdd) once built
        self.track_y = {}     # net -> Metal2 track y

    # -- plan ------------------------------------------------------------------
    def mos(self, flavor, w, l, cols=1):
        """One mos_array block of `cols` identical units (no dummies: a logic
        leaf has no in-cell match). Identical requests share one `klt gen`.
        A single unit below the generator's width floor is the hand-drawn
        `NarrowPart`."""
        key = (flavor, w, l, cols)
        if key not in self._parts:
            name = "%s_%s%g_%g_x%d" % (self.name, flavor[0], w, l, cols)
            if cols == 1 and w < MOS_FLOOR:
                self._parts[key] = NarrowPart(name, flavor, w, l, self.here)
            else:
                self._parts[key] = mos_part(name, flavor, w, l, cols,
                                            self.here, dummy=0)
        return self._parts[key]

    def add(self, part, x, units):
        """Place `part` with unit 0's activ left edge at x. `units` holds one
        (device, s_net, d_net, g_net) per real unit, in array order."""
        if len(units) != part.units:
            raise ValueError(
                f"{self.name}: {part.name} has {part.units} units, got {len(units)}")
        self._intents.append((part, x, units))

    # -- geometry helpers --------------------------------------------------------
    @staticmethod
    def activ_x1(part, x):
        return x + part.pad_d(part.units - 1)[1]

    @staticmethod
    def _narrow_x(pl, i, term):
        """A stub toward the gate tab: a foot over the pad and a run beside
        the tab. The gate *pad* is 0.42 wide, so the run clears the pad edge
        by 0.185 (deck metal1.space.1 0.18); its inner edge is shared with
        the foot so the join is the run's full width, never a neck. A drain
        runs on the right of the tab, a source on the left (the delay cell's
        starved pfets leave both S/D toward the channel, issue #365); the
        returned tuple is (foot_x0, foot_x1, run_x0, run_x1)."""
        g0, g1 = pl.pad(i, "g")
        if term == "d":
            d0 = pl.pad(i, "d")[0]
            ux0, ux1 = g1 + 0.185, g1 + 0.185 + W1
            return d0, ux1, ux0, ux1
        if term == "s":
            s1 = pl.pad(i, "s")[1]
            ux0, ux1 = g0 - 0.185 - W1, g0 - 0.185
            return ux0, s1, ux0, ux1
        raise NotImplementedError(
            f"{pl.part.name}[{i}]: only an S/D terminal may leave on the"
            " gate-tab side (gates take the tab itself)")

    def _stub_x(self, part, x, i, term):
        if term == "g":
            g0, g1 = part.pad_g(i)
            c = x + (g0 + g1) / 2
            return c - STUB_W / 2, c + STUB_W / 2
        return self._narrow_x(_Placed(part, x, 0.0), i, term)[2:]

    def _channel_order(self, nets, stubs, y0):
        """Track y for every channel net: longest-path levels over the
        column constraints (pfet-side net above the nfet-side net it faces)."""
        level = {n: 0 for n in nets}
        edges = set()
        for na in nets:
            for xa0, xa1, sa, _, _, _ in stubs[na]:
                for nb in nets:
                    if nb == na:
                        continue
                    for xb0, xb1, sb, _, _, _ in stubs[nb]:
                        if max(xa0, xb0) - min(xa1, xb1) >= CLEAR_M1:
                            continue
                        if sa == sb:
                            raise AssertionError(
                                f"{self.name}: same-side stubs of {na} and {nb}"
                                f" overlap in x [{xa0:.3f},{xa1:.3f}]"
                                f" / [{xb0:.3f},{xb1:.3f}]")
                        lo, hi = (na, nb) if sa == "n" else (nb, na)
                        edges.add((lo, hi))
        for _ in range(len(nets)):
            changed = False
            for lo, hi in edges:
                if level[hi] < level[lo] + 1:
                    level[hi] = level[lo] + 1
                    changed = True
            if not changed:
                break
        else:
            raise AssertionError(f"{self.name}: channel constraints form a cycle")
        ordered = sorted(nets, key=lambda n: (level[n], nets.index(n)))
        return {n: y0 + TRACK_PITCH * k for k, n in enumerate(ordered)}

    # -- build -------------------------------------------------------------------
    def build(self):
        if not self._intents:
            return
        intents = self._intents
        wn = max(p.w for p, _, _ in intents if p.flavor == "nfet")
        wp = max(p.w for p, _, _ in intents if p.flavor == "pfet")

        nets, kinds = [], {}   # kinds[net] = set of (flavor, term)
        for part, _, units in intents:
            for _, s, d, g in units:
                for term, net in (("s", s), ("d", d), ("g", g)):
                    if net not in kinds:
                        nets.append(net)
                        kinds[net] = set()
                    kinds[net].add((part.flavor, term))
        bottom = [n for n in nets if n not in RAILS
                  and all(f == "nfet" and t in "sd" for f, t in kinds[n])]
        middle = [n for n in nets if n not in RAILS and n not in bottom]
        # A gate tied to a rail (a DFF with CLRB=VDD, an inverter input at
        # VDD) cannot reach the rail directly: its stub enters the channel
        # like any gate, so the rail gets a channel track too, linked to the
        # rail itself in the left margin.
        rail_ok = {"VDD": {("pfet", "s")}, "VSS": {("nfet", "s"), ("nfet", "d")}}
        for rail in RAILS:
            gates = False
            for f, t in kinds.get(rail, ()):
                if t == "g":
                    gates = True
                elif (f, t) not in rail_ok[rail]:
                    raise AssertionError(
                        f"{self.name}: {rail} on a {f} {t} terminal is not a"
                        " standard-cell connection")
            if gates:
                middle.append(rail)
        rail_links = [r for r in RAILS if r in middle]

        stubs = {n: [] for n in middle}
        for k, (part, x, units) in enumerate(intents):
            for i, (_, s, d, g) in enumerate(units):
                for term, net in (("s", s), ("d", d), ("g", g)):
                    # Only a gate on a rail enters the channel; the rail's
                    # S/D terminals go straight to the rail.
                    if net in stubs and (term == "g" or net not in RAILS):
                        x0, x1 = self._stub_x(part, x, i, term)
                        stubs[net].append((x0, x1, part.flavor[0], k, i, term))

        y0 = wn + 0.92 + 0.55            # lowest channel track
        self.track_y = self._channel_order(middle, stubs, y0)
        hp = y0 + TRACK_PITCH * len(middle) + 0.77   # pfet activ bottom
        y_bottom = {n: -0.80 - TRACK_PITCH * k for k, n in enumerate(bottom)}
        self.track_y.update(y_bottom)
        y_vss = -0.80 - TRACK_PITCH * len(bottom)
        y_tie = hp + wp + 0.85           # well-tie island bottom
        y_vdd = y_tie + 1.25

        placed = {}
        for part, x, units in intents:
            flip = part.flavor == "pfet"
            pl = self.place(part, x, hp if flip else 0.0, flip)
            for i, (dev, _, _, _) in enumerate(units):
                placed[dev] = (pl, i)

        x0 = min(x for _, x, _ in intents) - MARGIN
        tap_x = max(self.activ_x1(p, x) for p, x, _ in intents
                    if p.flavor == "nfet") + TAP_GAP
        x1 = max(tap_x + 0.6, max(self.activ_x1(p, x) for p, x, _ in intents
                                  if p.flavor == "pfet") + NWELL_ENC) + MARGIN
        self.bounds = (x0, x1, y_vss, y_vdd)

        # m2 extends 0.3 past both declared ends: declare the ends so the
        # tracks and rails span exactly [x0, x1].
        tx0, tx1 = x0 + 0.3, x1 - 0.3
        for net in bottom:
            self.m2(net, self.track_y[net], tx0, tx1)
        for net in middle:
            self.m2(net, self.track_y[net], tx0, tx1)
        self.m2("VSS", y_vss, tx0, tx1)
        self.m2("VDD", y_vdd, tx0, tx1)
        ax0 = min(x for _, x, _ in intents)
        for k, rail in enumerate(rail_links):
            y_rail = y_vdd if rail == "VDD" else y_vss
            self.vlink(rail, ax0 - LINK_X - LINK_PITCH * k,
                       self.track_y[rail], y_rail)

        rail_y = {"VDD": y_vdd, "VSS": y_vss}
        for part, _, units in intents:
            for i, (_, s, d, g) in enumerate(units):
                pl = placed[units[i][0]][0]
                for term, net in (("s", s), ("d", d), ("g", g)):
                    # S/D on a rail go to the rail itself; a gate on a rail
                    # goes to the rail's channel track (its tab faces the
                    # channel); everything else goes to its own track.
                    if net in rail_y and term != "g":
                        y = rail_y[net]
                    elif net in self.track_y:
                        y = self.track_y[net]
                    else:
                        raise AssertionError(
                            f"{self.name}: {net} on a {term} terminal has no track")
                    self._leaf_stub(net, pl, i, term, y)
            if part.flavor == "pfet":
                self.well_tie_up(placed[units[0][0]][0], "VDD", y_vdd, y_tie)
        self.psub_tap(tap_x, -0.5, "VSS", y_vss)

        for pin in self.pins:
            y = {"VDD": y_vdd, "VSS": y_vss}.get(pin, self.track_y.get(pin))
            if y is None:
                raise AssertionError(f"{self.name}: pin {pin} has no net")
            self.label(pin, x0 + ACCESS_X[0], y)

    def _leaf_stub(self, net, pl, i, term, y_track):
        if term == "g":
            g0, g1 = pl.pad(i, "g")
            xc = (g0 + g1) / 2
            x0, x1 = xc - STUB_W / 2, xc + STUB_W / 2
            if pl.flip:
                self._m1(net, x0, y_track - 0.15, x1, pl.gpad_bottom())
            else:
                self._m1(net, x0, pl.gpad_top(), x1, y_track + 0.15)
            self.via(net, xc, y_track)
            return
        px0, px1 = pl.pad(i, term)
        xc = (px0 + px1) / 2
        toward_tab = (y_track < pl.activ_bottom()) if pl.flip else (
            y_track > pl.activ_top())
        if toward_tab:
            f0, f1, u0, u1 = self._narrow_x(pl, i, term)
            xc = (u0 + u1) / 2
            # The foot stops FOOT short of the tab side: the gate pad starts
            # 0.50 past the activ edge, so the foot keeps 0.20 from it.
            if pl.flip:
                self._m1(net, f0, pl.activ_bottom() - FOOT, f1, pl.activ_bottom())
                self._m1(net, u0, y_track - 0.15, u1, pl.activ_bottom() - FOOT)
            else:
                self._m1(net, f0, pl.activ_top(), f1, pl.activ_top() + FOOT)
                self._m1(net, u0, pl.activ_top() + FOOT, u1, y_track + 0.15)
        else:
            x0, x1 = xc - W1 / 2, xc + W1 / 2
            if pl.flip:
                self._m1(net, x0, pl.activ_top() - 0.20, x1, y_track + 0.15)
            else:
                self._m1(net, x0, y_track - 0.15, x1, pl.activ_bottom() + 0.20)
        self.via(net, xc, y_track)

    def well_tie_up(self, placed, net, y_track, y_island):
        """n+ well tie above a mirrored pfet block: extend the block's NWell
        upward and put the island over the last unit's drain column, where
        no stub leaves upward (sources rise on the left)."""
        bb = placed.bbox()
        ax0, ax1 = bb[0] + 0.15, bb[2] - 0.15
        iy0, iy1 = y_island, y_island + 0.40
        self.rect(NWELL, ax0 - NWELL_ENC, placed.activ_top() + 0.20,
                  ax1 + NWELL_ENC, iy1 + 0.30)
        ix0, ix1 = ax1 - 0.40, ax1
        self.rect(ACTIV, ix0, iy0, ix1, iy1)
        self.rect(NSD, ix0, iy0, ix1, iy1)
        c = 0.12
        self.rect(CONT, ix0 + c, iy0 + c, ix1 - c, iy1 - c)
        self.rect(M1, ix0 - 0.05, iy0 + 0.05, ix1 + 0.05, iy1 - 0.05)
        xc = (ix0 + ix1) / 2
        self._m1(net, xc - W1 / 2, iy1 - 0.10, xc + W1 / 2, y_track + 0.15)
        self.via(net, xc, y_track)

    def write(self, path):
        self.build()
        super().write(path)


# -- gate plans (issue #366) ----------------------------------------------------
# One gate = one nfet block over one pfet block at the same x, so the pull-down
# and pull-up of the same input share a column and meet on one channel track.
# Each plan adds its devices to the Leaf at x and returns the next free x.
# Unit order inside a block is the array order, unit 0 leftmost.

def _after(part, x):
    return Leaf.activ_x1(part, x) + BLOCK_GAP


def inv(c, x, a, y, name, wp=1.0, wn=0.5, l=0.13):
    """XMP Y A VDD VDD / XMN Y A VSS VSS."""
    c.add(c.mos("nfet", wn, l), x, [(name + "MN", "VSS", y, a)])
    p = c.mos("pfet", wp, l)
    c.add(p, x, [(name + "MP", "VDD", y, a)])
    return _after(p, x)


def nand2(c, x, a1, a2, y, mid, name, wp=1.0, wn=1.0, l=0.13):
    """XMP1 Y A1 VDD / XMP2 Y A2 VDD / XMN1 Y A1 mid / XMN2 mid A2 VSS.
    Unit 0 carries A2, unit 1 carries A1 in both rows; the stack node
    `mid` joins MN2.D and MN1.S below the row."""
    c.add(c.mos("nfet", wn, l, 2), x,
          [(name + "MN2", "VSS", mid, a2), (name + "MN1", mid, y, a1)])
    p = c.mos("pfet", wp, l, 2)
    c.add(p, x, [(name + "MP2", "VDD", y, a2), (name + "MP1", "VDD", y, a1)])
    return _after(p, x)


def nand3(c, x, a1, a2, a3, y, m1, m2, name, wp=1.0, wn=1.5, l=0.13):
    """Three parallel pfets over a 3-high nfet stack; unit k carries A(3-k)
    in both rows, the stack nodes m1 (under Y) and m2 (under m1) go below."""
    c.add(c.mos("nfet", wn, l, 3), x,
          [(name + "MN3", "VSS", m2, a3), (name + "MN2", m2, m1, a2),
           (name + "MN1", m1, y, a1)])
    p = c.mos("pfet", wp, l, 3)
    c.add(p, x, [(name + "MP3", "VDD", y, a3), (name + "MP2", "VDD", y, a2),
                 (name + "MP1", "VDD", y, a1)])
    return _after(p, x)


def dffr(c, x, d, ck, clrb, q, qb, pre, l=0.13, *, fast=False):
    """Draw dffr_lv or dffr_fast, with instance-local nets prefixed by `pre`.

    dffr_fast doubles XID, XRM, XQM and XQMB and clocks the slave through
    the two unit inverters XD1 and XD2 (design/dffr_fast.sch).
    """
    n = lambda s: pre + s  # noqa: E731
    ckb, dn, sm, rm, qm, qmb, ss, rs = map(
        n, ("ckb", "dn", "sm", "rm", "qm", "qmb", "ss", "rs"))
    x = inv(c, x, ck, ckb, pre + "IC", l=l)
    drive = 2.0 if fast else 1.0
    x = inv(c, x, d, dn, pre + "ID", wp=drive, wn=0.5 * drive, l=l)
    x = nand3(c, x, d, ckb, clrb, sm, pre + "msm", pre + "mst", pre + "SM", l=l)
    x = nand2(c, x, dn, ckb, rm, pre + "mrm", pre + "RM", wp=drive, wn=drive, l=l)
    x = nand2(c, x, sm, qmb, qm, pre + "mqm", pre + "QM", wp=drive, wn=drive, l=l)
    x = nand3(c, x, rm, qm, clrb, qmb, pre + "mqb", pre + "mq2", pre + "QMB",
              wp=drive, wn=1.5 * drive, l=l)
    slave_ck = ck
    if fast:
        slave_ck = n("ckd")
        x = inv(c, x, ck, n("ckd1"), pre + "D1", l=l)
        x = inv(c, x, n("ckd1"), slave_ck, pre + "D2", l=l)
    x = nand3(c, x, qm, slave_ck, clrb, ss, pre + "mss", pre + "ms2", pre + "SS", l=l)
    x = nand2(c, x, qmb, slave_ck, rs, pre + "mrs", pre + "RS", l=l)
    x = nand2(c, x, ss, qb, q, pre + "mq", pre + "Q", l=l)
    x = nand3(c, x, rs, q, clrb, qb, pre + "mqb2", pre + "mq3", pre + "QB", l=l)
    return x


def write_flat_reference(cell_dir, cell, source):
    """Write `<cell_dir>/lvs_reference.spice`: cell `cell` of the committed
    netlist `source` (repo-relative) with its sub-circuits inlined, so klt
    lvs can select it as the reference top (layout/flatref.py). Returns the
    path written."""
    import flatref
    root = os.path.dirname(os.path.dirname(os.path.abspath(cell_dir)))
    with open(os.path.join(root, source), encoding="utf-8") as fh:
        text = fh.read()
    path = os.path.join(cell_dir, "lvs_reference.spice")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(flatref.render(text, cell, source))
    return path


# -- blocks assembled from Leaf GDS files (issue #366) -------------------------
FEOL = (ACTIV, (5, 0), CONT, NWELL, NSD, PSD)   # a leaf's active-area layers
CHILD_GAP = 0.50        # bounds-to-bounds gap between placed leaves
LABEL_MARGIN = 1.00     # block tracks run this far past the leaves; the
                       # block's pin labels sit there, clear of every stub


class LeafInfo:
    """What a parent needs to know about a built Leaf stream: its bounds
    (the rails span them exactly), its rails, each pin's Metal2 track y and
    its active area (the FEOL bounding box, which no parent routing enters).
    Label texts are read once for the pin map and never copied: a leaf's
    labels name nets inside the leaf, and a block labels only its own pins."""

    def __init__(self, gds):
        ly = kdb.Layout()
        ly.read(gds)
        self.ly = ly   # keeps the shapes below alive for the parent's copies
        top = ly.top_cell()
        top.flatten(-1, True)   # the leaf's mos_array blocks become one cell
        self.shapes = {}   # layer -> [shape]
        for li in ly.layer_indexes():
            info = ly.get_info(li)
            shapes = [s.shape() for s in top.begin_shapes_rec(li).each()
                      if not s.shape().is_text()]
            if shapes:
                self.shapes[(info.layer, info.datatype)] = shapes
        m2 = kdb.Region(top.begin_shapes_rec(ly.layer(*M2)))
        bb = m2.bbox()
        self.x0, self.x1 = bb.left * DBU, bb.right * DBU
        self.y0, self.y1 = bb.bottom * DBU, bb.top * DBU
        self.pins = {}
        for s in top.begin_shapes_rec(ly.layer(*M2_TEXT)).each():
            if not s.shape().is_text():
                continue
            t = s.shape().text.transformed(s.trans())
            pos = t.position()
            under = [p for p in m2.each() if p.bbox().contains(pos)]
            if not under:
                raise ValueError(f"{gds}: label {t.string} is not on Metal2")
            self.pins[str(t.string)] = under[0].bbox().center().y * DBU
        self.feol = kdb.Box()
        for layer in FEOL:
            for shape in self.shapes.get(layer, ()):
                self.feol += shape.bbox()


_leaf_cache = {}


def leaf_info(gds):
    key = os.path.abspath(gds)
    if key not in _leaf_cache:
        _leaf_cache[key] = LeafInfo(key)
    return _leaf_cache[key]


class Inst:
    """One placed leaf: its child cell, transform and derived geometry.

    `risers` (pin -> x in the child frame) marks a flat cell whose pins are
    reached through explicit Metal1-free columns instead of the leaf access
    columns (Block.child); it takes no automatic VSS drop."""

    def __init__(self, name, info, trans, cell_index, risers=None):
        self.name, self.info, self.trans = name, info, trans
        self.cell_index = cell_index
        self.mirror, self.dx, self.dy = trans
        self.risers = risers
        self.spare_used = False

    @property
    def x0(self):   # the leaf bounds' left edge, block frame
        return (self.dx - U(self.info.x1)) * DBU if self.mirror else \
            (self.dx + U(self.info.x0)) * DBU

    @property
    def x1(self):
        return (self.dx - U(self.info.x0)) * DBU if self.mirror else \
            (self.dx + U(self.info.x1)) * DBU

    def pin_y(self, pin):
        return self.dy * DBU + self.info.pins[pin]

    def block_x(self, x):
        """Child-frame x in the block frame."""
        return (self.dx - U(x)) * DBU if self.mirror else (self.dx + U(x)) * DBU

    def region(self, layer):
        """The child's shapes on `layer`, in the block frame (not merged)."""
        reg = kdb.Region()
        for s in self.info.shapes.get(layer, ()):
            reg.insert(s.polygon)
        return reg.transformed(
            kdb.Trans(kdb.Trans.M90 if self.mirror else kdb.Trans.R0, self.dx, self.dy))

    def columns(self):
        """Pin-access columns: ACCESS_X in from either edge, Metal1-free over
        the leaf's whole height (see Leaf)."""
        x0, x1 = self.x0, self.x1
        return [x0 + ACCESS_X[0], x0 + ACCESS_X[1], x1 - ACCESS_X[1], x1 - ACCESS_X[0]]

    def take_column(self, free, pin):
        """The x of the Metal1 stub reaching `pin`: its riser column, else
        the next free access column of `free` (a mirrored leaf takes its
        columns from the right)."""
        if self.risers is not None:
            return self.block_x(self.risers[pin])
        if not free:
            return self.spare_column()
        return free.pop(-1 if self.mirror else 0)

    def spare_column(self):
        """A fifth access column, SPARE_X in from the edge a mirrored leaf
        takes its columns from (the side the four ACCESS_X columns leave
        free of stubs), for a leaf with five connected terminals (the lock
        detector's last counter stage, issue #378). It is taken once, and
        only after the four ACCESS_X columns; asserted Metal1-free over the
        leaf's whole height like them."""
        if self.spare_used:
            raise AssertionError(f"{self.name} ran out of access columns")
        self.spare_used = True
        x = self.x1 - SPARE_X if self.mirror else self.x0 + SPARE_X
        band = kdb.Box(U(x - W1 / 2 - CLEAR_M1), U(self.dy * DBU + self.info.y0),
                       U(x + W1 / 2 + CLEAR_M1), U(self.dy * DBU + self.info.y1))
        if not self.region(M1).interacting(kdb.Region(band)).is_empty():
            raise AssertionError(
                f"{self.name}: spare access column x={x:.3f} is not free of "
                f"the leaf's Metal1")
        return x

    def feol_box(self):
        b = self.info.feol
        lo, hi = (self.dx - b.right, self.dx - b.left) if self.mirror else \
            (self.dx + b.left, self.dx + b.right)
        return (lo * DBU, (self.dy + b.bottom) * DBU, hi * DBU, (self.dy + b.top) * DBU)


def pin_name(inst, pin):
    return f"{inst.name}.{pin}"


class Block(Cell):
    """A block assembled from built Leaf streams (issue #366).

    The leaves are placed left to right with their VDD rails on one line:
    each leaf's VDD rail is a full-width Metal2 track, so the block's VDD rail
    simply runs through all of them. The block's VSS rail runs under the
    tallest stack with one Metal1 drop per leaf, sharing its access column
    with a signal stub (the drop runs below every pin track, a signal stub
    runs above its own). Every signal net is one Metal2 track above the
    leaves; each leaf pin reaches its net's track by one vertical Metal1
    stub in one of the leaf's MARGIN access columns, with a Via1 on the pin's
    own track and on the net's track.

    klt lvs extracts a layout flat, so the result is compared against the
    flattened schematic netlist (`options.flatten_reference`).

    A flat cell that is not a standard-cell leaf (`rail_cmp` in the
    supervisor) is placed with an explicit `dy` and `risers`: it sits clear
    of the row's rails, and each of its connected pins rises from its own
    track through a Metal1-free column of the cell to the block's track.
    Such a cell takes no access columns and no automatic VSS drop (its rails
    are joined by drops the block's generator draws), and does not count
    towards the VSS rail's place, which stays under the lowest leaf.
    """

    def __init__(self, name, pins, here, *, mos_endcaps=False):
        super().__init__(name, mos_endcaps=mos_endcaps)
        self.pins = list(pins)
        self.here = here
        self.y_vdd = 0.0
        self.y_vss = None    # the VSS rail y, fixed by build()
        self.insts = []       # Inst, in placement order
        self.nets = {}        # net -> [(Inst, pin)]
        self.ties = []        # (rail, Inst, pin): a pin tied to VDD/VSS (#378)
        self.groups = []      # (net, ...): nets drawn on one track
        self.trees = {}       # net -> (axis_x, source Inst)
        self.reach = {}       # net -> [x]: track ends past the leaf pins
        self.bounds = None

    def child(self, gds, cell_name, inst_name, x, mirror=False, dy=None, risers=None):
        """Place the leaf stream `gds` as child cell `cell_name` (one cell
        per stream, so two instances are the same geometry) with the leaf
        bounds' left edge at x; `mirror` flips it about a vertical axis.
        `dy` is an explicit y translation (um) instead of the VDD-aligned
        one; `risers` maps each connected pin to the x (child frame) of its
        Metal1-free column (see Inst)."""
        info = leaf_info(gds)
        cell = self._part_cells.get(cell_name)
        if cell is None:
            cell = self.ly.create_cell(cell_name)
            for layer, shapes in info.shapes.items():
                tli = self.ly.layer(kdb.LayerInfo(layer[0], layer[1]))
                for s in shapes:
                    cell.shapes(tli).insert(s)
            self._part_cells[cell_name] = cell
        dy = U(self.y_vdd - info.pins["VDD"]) if dy is None else U(dy)
        if mirror:
            # mirrored bounds are [dx - x1c, dx - x0c]: left edge x needs dx = x + x1c
            trans = (True, U(x + info.x1), dy)
        else:
            trans = (False, U(x - info.x0), dy)
        inst = Inst(inst_name, info, trans, cell.cell_index(), risers)
        self.top.insert(kdb.CellInstArray(
            cell.cell_index(),
            kdb.Trans(kdb.Trans.M90 if mirror else kdb.Trans.R0, trans[1], trans[2])))
        self.insts.append(inst)
        for pin in risers or ():
            self.check_column(inst, risers[pin], info.pins[pin] - 0.15, info.y1 + 0.2)
            xb, yb = inst.block_x(risers[pin]), inst.pin_y(pin)
            track = inst.region(M2).covering(kdb.Box(
                U(xb - VIA / 2), U(yb - VIA / 2), U(xb + VIA / 2), U(yb + VIA / 2)))
            if track.is_empty():
                raise AssertionError(
                    f"{self.name}: {inst_name} riser for {pin} at x={risers[pin]} "
                    f"is not on the pin's Metal2 track")
        return inst

    def check_column(self, inst, x, y0, y1):
        """Assert a Metal1 riser at x (child frame) over y0..y1 (child frame)
        clears the child's own Metal1 by CLEAR_M1 either side."""
        # inst.region() is in the block frame: translate the child-frame band.
        xb = inst.block_x(x)
        yb0, yb1 = inst.dy * DBU + y0, inst.dy * DBU + y1
        band = kdb.Box(U(xb - W1 / 2 - CLEAR_M1), U(yb0),
                       U(xb + W1 / 2 + CLEAR_M1), U(yb1))
        if not inst.region(M1).interacting(kdb.Region(band)).is_empty():
            raise AssertionError(
                f"{self.name}: {inst.name} riser column x={x:.3f} is not free of "
                f"the cell's Metal1 over y [{y0:.3f}, {y1:.3f}]")

    def mirror_child(self, inst, axis_x, inst_name):
        """The mirror image of placed leaf `inst` about x = axis_x: the same
        child cell under the mirrored transform (`mirror_transform`)."""
        trans = mirror_transform(inst.trans, axis_x)
        new = Inst(inst_name, inst.info, trans, inst.cell_index)
        self.top.insert(kdb.CellInstArray(
            inst.cell_index, kdb.Trans(kdb.Trans.M90, trans[1], trans[2])))
        self.insts.append(new)
        return new

    def connect(self, net, *pins):
        """Join (Inst, pin) terminals to `net`."""
        for inst, pin in pins:
            if net in RAILS:   # a supply tie: a stub to the rail, no track
                self.ties.append((net, inst, pin))
            else:
                self.nets.setdefault(net, []).append((inst, pin))
        return net

    def track_reach(self, net, *xs):
        """Points x the net's track must also reach: a device drawn in the
        block itself (not a leaf pin) whose stub rises to the track there."""
        if net not in self.nets:
            raise ValueError(f"{self.name}: reach on {net}, which has no pin")
        self.reach.setdefault(net, []).extend(xs)

    def share_track(self, *nets):
        """Draw the nets on ONE Metal2 track (disjoint x ranges), so the
        stubs of a matched pair have equal height as well as equal span
        (the PFD), or every tap of a regular array is wired alike (the delay
        line's stage-to-stage nets)."""
        if len(nets) < 2:
            raise ValueError(f"{self.name}: share_track needs two nets or more")
        self.groups.append(tuple(nets))

    def tree(self, net, axis_x, source):
        """Route `net` as a symmetric tree: the pins of Inst `source` on a
        trunk track, every other pin on a branch track, the two joined by one
        Metal1 jumper at x = axis_x. A source-to-sink path is then trunk +
        the sink's distance from the axis, equal for sinks mirrored about
        the axis (the matched-load rule for a net with two mirrored loads)."""
        self.trees[net] = (axis_x, source)

    def build(self):
        if not self.insts:
            return
        x0 = min(i.x0 for i in self.insts) - LABEL_MARGIN
        x1 = max(i.x1 for i in self.insts) + LABEL_MARGIN
        y_vss = min(i.pin_y("VSS") for i in self.insts if i.risers is None) - TRACK_PITCH
        self.y_vss = y_vss
        signal = list(self.nets)

        # Track slots: one per net, except a shared group (one slot) and a
        # tree (a trunk slot then a branch slot). A group's slot is taken by
        # whichever member is met first, and goes to every other member.
        slot = {}
        n_slots = 0
        for net in signal:
            if net in slot:
                continue
            slot[net] = n_slots
            for group in self.groups:
                if net in group:
                    for other in group:
                        if other != net and other in self.nets and other not in slot:
                            slot[other] = n_slots
            n_slots += 2 if net in self.trees else 1

        def slot_y(k):
            return self.y_vdd + TRACK_PITCH * (k + 1)

        # One access column per stub per leaf, taken in column order; a
        # mirrored leaf takes them from its right, so a mirrored pair's
        # stubs are mirror images of each other.
        free = {id(i): i.columns() for i in self.insts}
        stubs = []   # (net, inst, pin, x, y_track)
        for net in signal:
            for inst, pin in self.nets[net]:
                if pin not in inst.info.pins:
                    raise ValueError(f"{inst.name} has no pin {pin}")
                k = slot[net]
                if net in self.trees and inst is not self.trees[net][1]:
                    k += 1
                stubs.append((net, inst, pin, inst.take_column(free[id(inst)], pin),
                              slot_y(k)))

        # Metal2 segments, one per (net, track): the span of its stubs (plus
        # the tree axis). m2 adds 0.3 past both declared ends.
        # Supply ties: a pin stub straight to the block rail (no track).
        ties = [(net, inst, pin, inst.take_column(free[id(inst)], pin),
                 self.y_vdd if net == "VDD" else y_vss)
                for net, inst, pin in self.ties]
        segs = {}   # (net, y) -> [x_lo, x_hi]
        for net, inst, pin, x, y in stubs:
            lo, hi = segs.setdefault((net, y), [x, x])
            segs[(net, y)] = [min(lo, x), max(hi, x)]
        for net, xs in self.reach.items():
            y = slot_y(slot[net])
            lo, hi = segs.setdefault((net, y), [min(xs), max(xs)])
            segs[(net, y)] = [min(lo, min(xs)), max(hi, max(xs))]
        for net, (axis_x, _src) in self.trees.items():
            for (n, y), r in segs.items():
                if n == net:
                    r[0], r[1] = min(r[0], axis_x), max(r[1], axis_x)
        by_y = {}
        for (net, y), (lo, hi) in segs.items():
            for (o_lo, o_hi, o_net) in by_y.get(y, []):
                if lo - 0.3 < o_hi + 0.3 + CLEAR_M2 and o_lo - 0.3 < hi + 0.3 + CLEAR_M2:
                    raise AssertionError(
                        f"{self.name}: nets {net} and {o_net} overlap on one track")
            by_y.setdefault(y, []).append((lo, hi, net))

        x_pin = {}   # net -> (x, y) of its first segment's left end
        tx0, tx1 = x0 + 0.3, x1 - 0.3
        self.m2("VDD", self.y_vdd, tx0, tx1)
        self.m2("VSS", y_vss, tx0, tx1)
        for (net, y), (lo, hi) in segs.items():
            self.m2(net, y, lo, hi)
            x_pin.setdefault(net, (lo, y))
        for net, (axis_x, _src) in self.trees.items():
            ys = sorted(y for (n, y) in segs if n == net)
            self._m1(net, axis_x - W1 / 2, ys[0] - 0.15, axis_x + W1 / 2, ys[-1] + 0.15)
            for y in ys:
                self.via(net, axis_x, y)
        for net, inst, pin, x, y_track in stubs + ties:
            y_pin = inst.pin_y(pin)
            # The track is above the pin for a signal stub and a VDD tie, below
            # it for a VSS tie: extend 0.15 um past both ends either way.
            lo, hi = min(y_pin, y_track) - 0.15, max(y_pin, y_track) + 0.15
            self._m1(net, x - W1 / 2, lo, x + W1 / 2, hi)
            self.via(net, x, y_pin)
            self.via(net, x, y_track)
        for inst in self.insts:
            if inst.risers is not None:
                continue   # a riser cell joins the rails by its own drops
            x, y_pin = inst.columns()[-1 if inst.mirror else 0], inst.pin_y("VSS")
            self._m1("VSS", x - W1 / 2, y_vss - 0.15, x + W1 / 2, y_pin + 0.15)
            self.via("VSS", x, y_pin)
            self.via("VSS", x, y_vss)
        for pin in self.pins:
            if pin == "VDD":
                self.label(pin, x0 + ACCESS_X[0], self.y_vdd)
            elif pin == "VSS":
                self.label(pin, x0 + ACCESS_X[0], y_vss)
            elif pin in x_pin:
                self.label(pin, *x_pin[pin])
            else:
                raise AssertionError(f"{self.name}: pin {pin} has no net")
        self.routes = {}   # net -> {"stubs": [(x, y_pin, y_track)], "segs": [(y, lo, hi)]}
        for net, inst, pin, x, y_track in stubs:
            r = self.routes.setdefault(net, {"stubs": [], "segs": []})
            r["stubs"].append((pin_name(inst, pin), x, inst.pin_y(pin), y_track))
        for (net, y), (lo, hi) in segs.items():
            self.routes[net]["segs"].append((y, lo, hi))
        self.track_y = {n: y for (n, y) in segs}
        self.track_y.update(VDD=self.y_vdd, VSS=y_vss)
        self.bounds = (x0, x1, y_vss,
                       slot_y(n_slots - 1) if n_slots else self.y_vdd)

    def check_mirror_pair(self, inst_a, inst_b, axis_x):
        """The matched-pair rule over the placed leaves AND the drawn stream:
        the same child cell, mirrored transforms, and every layer's shapes in
        a's active area equal b's after mirroring about axis_x."""
        check_mirror_pair((inst_a.cell_index, inst_a.trans),
                          (inst_b.cell_index, inst_b.trans), axis_x)
        ba, bb = inst_a.feol_box(), inst_b.feol_box()
        check_mirrored_windows(
            self.ly, self.top,
            kdb.Box(U(ba[0]), U(ba[1]), U(ba[2]), U(ba[3])),
            kdb.Box(U(bb[0]), U(bb[1]), U(bb[2]), U(bb[3])), axis_x,
            f"{self.name}: {{layer}} differs between {inst_a.name} and "
            f"{inst_b.name} after mirroring", interacting=True)

    def check_regular_array(self, insts, pitch, box):
        """The regular-array rule (issue #365) over the placed leaves AND the
        drawn stream: `insts` are one cell at one orientation, each `pitch`
        um right of the one before (`matched.check_regular_array`), and every
        layer's shapes in one member's window equal the first member's once
        carried back by its offset (`check_translated_windows`). The window
        starts box[0] right of the member's left bound, is one pitch wide and
        spans y box[1]..box[2], so it holds the member and its own wiring
        and cuts only what runs on to the next member."""
        check_regular_array([(i.cell_index, i.trans) for i in insts], pitch)
        windows = [kdb.Box(U(i.x0 + box[0]), U(box[1]),
                           U(i.x0 + box[0] + pitch), U(box[2])) for i in insts]
        check_translated_windows(self.ly, self.top, windows)

    def write(self, path):
        self.build()
        super().write(path)


def check_mirrored_windows(ly, top, win_a, win_b, axis_x, message,
                           interacting=False):
    """Every layer's shapes in win_a equal those in win_b after mirroring
    about x = axis_x um (the drawn-stream half of the matched-pair rule,
    shared by Block.check_mirror_pair and Cell.check_mirror_pair). With
    `interacting`, a window selects whole shapes that touch it; otherwise it
    clips. M2_TEXT is skipped. `message` is formatted with layer="L/D" and
    raised as AssertionError on the first differing layer."""
    mirror = kdb.Trans(kdb.Trans.M90, U(2 * axis_x), 0)
    for li in ly.layer_indexes():
        info = ly.get_info(li)
        if (info.layer, info.datatype) == M2_TEXT:
            continue
        reg = kdb.Region(top.begin_shapes_rec(li))
        if interacting:
            ra = reg.interacting(kdb.Region(win_a))
            rb = reg.interacting(kdb.Region(win_b))
        else:
            ra = reg & kdb.Region(win_a)
            rb = reg & kdb.Region(win_b)
        if not (ra.transformed(mirror) ^ rb).is_empty():
            raise AssertionError(message.format(
                layer=f"layer {info.layer}/{info.datatype}"))


def check_translated_windows(ly, top, windows):
    """Every layer's shapes inside windows[k] equal those inside windows[0]
    after translation by the windows' offset (the drawn-stream half of the
    regular-array rule). Pin labels are not compared: a regular array's
    members carry different net names. Raises AssertionError naming the
    layer and the first member that differs."""
    ref = windows[0]
    for li in ly.layer_indexes():
        info = ly.get_info(li)
        if (info.layer, info.datatype) == M2_TEXT:
            continue
        reg = kdb.Region(top.begin_shapes_rec(li))
        want = reg & kdb.Region(ref)
        for k, w in enumerate(windows[1:], 1):
            got = (reg & kdb.Region(w)).transformed(
                kdb.Trans(kdb.Trans.R0, ref.left - w.left, ref.bottom - w.bottom))
            if not (got ^ want).is_empty():
                raise AssertionError(
                    f"layer {info.layer}/{info.datatype} in window {k} is not"
                    f" window 0 moved by ({(w.left - ref.left) * ly.dbu:.3f},"
                    f" {(w.bottom - ref.bottom) * ly.dbu:.3f}) um")
