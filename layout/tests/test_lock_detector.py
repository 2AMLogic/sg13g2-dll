"""Probe the start-up clear in the committed detector without running klt."""

import unittest
from pathlib import Path

try:
    import klayout.db as kdb
except ImportError:  # pragma: no cover
    kdb = None

LAYOUT = Path(__file__).resolve().parent.parent


@unittest.skipIf(kdb is None, "klayout not installed")
class StartUpClear(unittest.TestCase):
    def setUp(self):
        self.layout = kdb.Layout()
        self.layout.read(str(LAYOUT / "lock_detector/lock_detector.gds"))
        self.assertEqual(self.layout.dbu, 0.001)

    def test_startup_gate_and_implant_margins(self):
        # Block.child copies the leaf masks. Check the actual cells used
        # by XACT and XEDGE as well as the directly placed XMACT.
        def mask(cell, layer):
            index = self.layout.layer(layer, 0)
            return kdb.Region(cell.begin_shapes_rec(index)).merged()

        for name, count, pcount in (("inv_lv", 2, 1), ("edgedet", 12, 6), ("xmact", 1, 0)):
            with self.subTest(cell=name):
                cell = self.layout.cell(name)
                self.assertIsNotNone(cell)
                poly = mask(cell, 5)
                gates = mask(cell, 1) & poly
                self.assertEqual(gates.count(), count)
                # Identify PFETs by NWell, independently of the implant.
                pfets = gates & mask(cell, 31)
                self.assertEqual(pfets.count(), pcount)
                with self.subTest(rule="Gat.c"):
                    # Full gate width beyond both ends of Activ.
                    self.assertTrue((gates.sized(0, 180, 2) - poly).is_empty())
                with self.subTest(rule="pSD.i"):
                    self.assertTrue((pfets.sized(300) - mask(cell, 14)).is_empty())

    def test_ref_activity_releases_only_the_first_sampler(self):
        ly = self.layout
        top = ly.top_cell()

        # Block strips child labels. Recover the pin locations from the
        # leaf streams and transfer them through the actual placements.
        def pins(cell):
            leaf = kdb.Layout()
            leaf.read(str(LAYOUT / cell / f"{cell}.gds"))
            labels = leaf.top_cell().shapes(leaf.layer(10, 25))
            placed = sorted((i for i in top.each_inst() if i.cell.name == cell),
                            key=lambda i: i.bbox().left)
            return [{s.text.string: i.trans * s.text.position() for s in labels.each()}
                    for i in placed]

        def pads(cell, layer):
            inst, = [i for i in top.each_inst() if i.cell.name == cell]
            return sorted((inst.trans * s.bbox().center()
                           for s in inst.cell.shapes(ly.layer(layer, 0)).each()),
                          key=lambda p: p.x)

        # Left to right, the two samplers precede the counter flops,
        # and the REF edge detector precedes the carry edge detector.
        xs1, xs2 = pins("dffr_lv")[:2]
        edge, _ = pins("edgedet")
        inverters = pins("inv_lv")
        source, gate, drain = pads("xmact", 8)
        pullup, idle = pads("xridle", 8)
        bottom, = pads("xcidle", 67)
        plate = pads("xcidle", 126)
        ports = {s.text.string: s.text.position() for s in top.shapes(ly.layer(10, 25)).each()}

        top.flatten(-1, True)
        l2n = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(ly, top, []))
        stack = (8, 19, 10, 29, 30, 49, 50, 66, 67, 125, 126)
        layers = {n: l2n.make_layer(ly.layer(n, 0), str(n)) for n in stack}
        for layer in layers.values():
            l2n.connect(layer)
        for a, b in zip(stack, stack[1:]):
            l2n.connect(layers[a], layers[b])
        l2n.extract_netlist()

        def net(point, layer=10):
            hit = l2n.probe_net(layers[layer], point)
            self.assertIsNotNone(hit, f"no metal at {point} on {layer}/0")
            return hit.cluster_id

        vdd, vss, ref = (net(ports[p]) for p in ("VDD", "VSS", "REF"))
        self.assertEqual(net(edge["X"]), ref)
        self.assertEqual(net(edge["OUT"]), net(gate, 8))
        self.assertEqual(net(source, 8), vss)
        self.assertEqual(net(pullup, 8), vdd)
        self.assertEqual(net(bottom, 67), vdd)
        idle_net = net(idle, 8)
        self.assertEqual(net(drain, 8), idle_net)
        self.assertEqual({net(p, 126) for p in plate}, {idle_net})
        active, = [net(i["Y"]) for i in inverters if net(i["A"]) == idle_net]
        self.assertEqual(len({vdd, vss, ref, net(gate, 8), idle_net, active}), 6)
        self.assertEqual(net(xs1["CLRB"]), active)
        self.assertEqual(net(xs2["CLRB"]), vdd)
