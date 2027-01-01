"""Guard the SG13G2 resistor geometry in the committed movement sensor."""

import unittest
from collections import Counter
from pathlib import Path

try:
    import klayout.db as kdb
except ImportError:  # pragma: no cover
    kdb = None

GDS = Path(__file__).resolve().parent.parent / "vmov_cmp" / "vmov_cmp.gds"


@unittest.skipIf(kdb is None, "klayout not installed")
class MovementSensorResistors(unittest.TestCase):
    def setUp(self):
        self.layout = kdb.Layout()
        self.layout.read(str(GDS))
        self.assertEqual(self.layout.dbu, 0.001)
        self.top = self.layout.top_cell()

    def region(self, layer):
        return kdb.Region(self.top.begin_shapes_rec(self.layout.layer(layer, 0))).merged()

    def test_poly_bodies_keep_the_schematic_dimensions(self):
        # Dimensions in DBU, including both mirrored copies of the threshold pair:
        # RTA/RBA/RTB/RBB, RK1..6, RS1..6 (decision 0035: 10.2 um), RL1..5 and RC.
        bodies = Counter((p.bbox().width(), p.bbox().height()) for p in self.region(128))
        self.assertEqual(bodies, {(1000, 1000): 4, (16000, 500): 6, (10200, 500): 6,
                                  (8000, 500): 5, (15000, 500): 1})

    def test_masks_enclose_poly_and_clear_the_contacts(self):
        bodies = self.region(128)  # PolyRes marks the electrical body.
        poly = (self.region(5) + bodies).merged()  # GatPoly supplies the heads.
        psd, salblock, contacts = self.region(14), self.region(28), self.region(6)
        for polygon in bodies:
            body = polygon.bbox()
            with self.subTest(body=str(body)):
                stripe = poly.interacting(kdb.Region(polygon))
                self.assertEqual(stripe.count(), 1)
                # pSD.n and Rppd.b require 0.18 µm around the body and both heads.
                self.assertTrue((stripe.sized(180) - psd).is_empty())

                # Sal.c: SalBlock extends 0.20 µm past the body along both sides.
                # Its ends align with PolyRes, preserving the electrical length.
                block = salblock.interacting(kdb.Region(polygon))
                required = kdb.Box(body.left, body.bottom - 200, body.right, body.top + 200)
                self.assertEqual((block & kdb.Region(required)).area(), required.area())
                self.assertEqual((block.bbox().left, block.bbox().right), (body.left, body.right))

                # Sal.e and Rppd.c bound the horizontal gap to each end cut at 0.20 µm.
                cuts = sorted((p.bbox() for p in contacts.interacting(stripe)),
                              key=lambda box: box.left)
                self.assertEqual(len(cuts), 2)
                self.assertEqual(body.left - cuts[0].right, 200)
                self.assertEqual(cuts[1].left - body.right, 200)
