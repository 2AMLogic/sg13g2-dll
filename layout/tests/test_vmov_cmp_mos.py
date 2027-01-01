"""Check the drawn SG13G2 MOS masks in the decision 0031 movement sensor."""

import unittest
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
        # MK1, MK2, MBD and the MKP1/MKP2 mirror. Exclude only the two
        # edge dummies marked on 99/50 in each row.
        for name, count in (("vm_bias_n", 3), ("vm_bias_p", 2)):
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
                    self.assertEqual((gate.bbox().width(), gate.bbox().height()), (2000, 8000))
                self.assertTrue((functional.sized(0, 180, 2) - poly).is_empty())
                psd = self.region(row, 14)
                if name == "vm_bias_p":
                    self.assertTrue((functional.sized(300) - psd).is_empty())
                else:
                    self.assertTrue(psd.is_empty())

    def test_gate_endcaps_including_dummies(self):
        active = self.region(self.top, 1)
        poly = self.region(self.top, 5)
        self.assertEqual((active & poly).count(), 67)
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
