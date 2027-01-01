"""Check the drawn SG13G2 MOS masks in the decision 0035 movement sensor."""

import unittest
from collections import Counter
from pathlib import Path

try:
    import klayout.db as kdb
except ImportError:  # pragma: no cover
    kdb = None

GDS = Path(__file__).resolve().parent.parent / "vmov_cmp" / "vmov_cmp.gds"


@unittest.skipIf(kdb is None, "klayout not installed")
class MovementSensorMos(unittest.TestCase):
    def setUp(self):
        self.layout = kdb.Layout()
        self.layout.read(str(GDS))
        self.assertEqual(self.layout.dbu, 0.001)
        self.top = self.layout.top_cell()

    def region(self, cell, layer, datatype=0):
        index = self.layout.layer(layer, datatype)
        return kdb.Region(cell.begin_shapes_rec(index)).merged()

    def test_functional_bias_channels(self):
        # MK1, MK2, MBD, the reference leg's cascode MBC and the MKP1/MKP2
        # mirror. Exclude only the two edge dummies marked on 99/50 in
        # each row. Channel size is (L, W) in DBU.
        for name, count, size in (("vm_bias_n", 3, (2000, 8000)),
                                  ("vm_bias_c", 1, (500, 8000)),
                                  ("vm_bias_p", 2, (2000, 8000))):
            with self.subTest(row=name):
                row = self.layout.cell(name)
                self.assertIsNotNone(row)
                poly = self.region(row, 5)
                gates = self.region(row, 1) & poly
                self.assertEqual(gates.count(), count + 2)
                functional = gates - self.region(row, 99, 50)
                self.assertEqual(functional.count(), count)
                for gate in functional:
                    self.assertTrue(gate.is_box())
                    self.assertEqual((gate.bbox().width(), gate.bbox().height()), size)
                self.assertTrue((functional.sized(0, 180, 2) - poly).is_empty())
                psd = self.region(row, 14)
                if name == "vm_bias_p":
                    self.assertTrue((functional.sized(300) - psd).is_empty())
                else:
                    self.assertTrue(psd.is_empty())

    def test_functional_channels_of_the_matched_half(self):
        # One cell drawn twice: follower, sink and its cascode (8 um wide,
        # L = 1, 2 and 0.5 um), the OTA tail, pair and load, and the reader
        # with its replica stage (three 4 x 1 um PMOS, three 2 x 0.5 um NMOS).
        half = self.layout.cell("vm_half")
        self.assertIsNotNone(half)
        gates = self.region(half, 1) & self.region(half, 5)
        self.assertEqual(gates.count(), 30)
        functional = gates - self.region(half, 99, 50)
        for gate in functional:
            self.assertTrue(gate.is_box())
        sizes = Counter((g.bbox().width(), g.bbox().height()) for g in functional)
        self.assertEqual(sizes, {(1000, 8000): 1, (2000, 8000): 1, (500, 8000): 1,
                                 (1000, 1500): 1, (1000, 4000): 5,
                                 (500, 1000): 2, (500, 2000): 3})
        pfets = functional & self.region(half, 31)
        self.assertEqual(Counter((g.bbox().width(), g.bbox().height()) for g in pfets),
                         {(1000, 1500): 1, (1000, 4000): 5})
        placed = [i for i in self.top.each_inst() if i.cell.name == "vm_half"]
        self.assertEqual(len(placed), 2)

    def test_every_nfet_row_has_a_substrate_tap_within_reach(self):
        # IHP LU.b: no n+ Activ outside NWell further than 20 um from a p+
        # substrate tie. The curated deck does not model the LU rules and
        # the native deck only flags an island that misses the 20 um halo
        # entirely; this holds every portion of every island inside it
        # (octagonal halo, as the deck sizes it). Without the taps beside
        # the two cascode rows 11 islands reach outside.
        activ, poly = self.region(self.top, 1), self.region(self.top, 5)
        nwell, psd = self.region(self.top, 31), self.region(self.top, 14)
        taps = (activ & psd).outside(nwell)
        nactiv = (activ - psd).outside(nwell)
        self.assertEqual((nactiv & poly).count(), 46)   # every nfet stripe
        self.assertTrue((nactiv - taps.sized(20000, 3)).is_empty())

    def test_gate_endcaps_including_dummies(self):
        active = self.region(self.top, 1)
        poly = self.region(self.top, 5)
        # Two halves of 30 stripes, bias rows of 5, 3 and 4, the NOR's 4.
        self.assertEqual((active & poly).count(), 76)
        # Both Gat.c checks in the IHP maximal deck, including the
        # shoulders beside the narrower contact tab of a long gate.
        self.assertTrue(active.enclosed_check(poly, 180).is_empty())
        self.assertTrue(poly.inside(active).is_empty())

    def test_pfet_gate_enclosure_including_dummies(self):
        # Identify PFET channels by NWell independently of the pSD mask.
        gates = self.region(self.top, 1) & self.region(self.top, 5)
        pfets = gates & self.region(self.top, 31)
        self.assertEqual(pfets.count(), 30)
        self.assertTrue((pfets.sized(300) - self.region(self.top, 14)).is_empty())
