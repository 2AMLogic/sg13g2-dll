"""near_lock.py and checks.py (#478): the phase grid, the 1 GHz tt body and the
band reader. Nothing here simulates."""
import importlib.util
import os
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.join(os.path.dirname(os.path.dirname(HERE)), "supervisor-smoke")


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(BENCH, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


near_lock = load("near_lock")
checks = load("checks")
report = load("near_lock_report")


class DecisionRecord(unittest.TestCase):
    def test_decision_0027_identifies_the_supervisor_bound(self):
        bench = Path(BENCH)
        spec = bench.parents[1] / "spec"
        record = spec / "decisions/0027-supervisor-near-lock-across-row-2.md"
        self.assertEqual(list(record.parent.glob("0027-*.md")), [record])
        self.assertRegex(record.read_text(), r"^# 0027\b")
        self.assertIn(f"](decisions/{record.name})", (spec / "README.md").read_text())
        self.assertIn(f"](../../spec/decisions/{record.name})", (bench / "README.md").read_text())


class Grid(unittest.TestCase):
    def test_grid_is_ordered_fine_and_holds_the_control(self):
        phases = near_lock.phases()
        self.assertEqual(phases[0], 0.752)
        self.assertEqual(phases[-1], 1.8)
        self.assertIn(0.8, phases)
        self.assertIn(1.0, phases)
        steps = {round(b - a, 6) for a, b in zip(phases[:-2], phases[1:-1])}
        self.assertEqual(steps, {0.004})

    def test_every_taph_breakpoint_is_half_the_tapn_delay(self):
        for f0 in (0.8, 1.0, 1.2):
            period = near_lock.period_ps(f0)
            tapn = near_lock.unit_pwl("tapn_u", 1, f0).splitlines()[1:]
            taph = near_lock.unit_pwl("taph_u", 2, f0).splitlines()[1:]
            self.assertEqual(len(tapn), len(taph))
            for cycle, (a, b) in enumerate(zip(tapn, taph)):
                base = period / 2 + cycle * period
                ta, tb = float(a.split()[1][:-1]), float(b.split()[1][:-1])
                self.assertAlmostEqual(2 * (tb - base), ta - base, places=2)

    def test_windows_sit_inside_their_plateaus(self):
        for f0 in (0.8, 1.0, 1.2):
            table, total = near_lock.windows(f0)
            period = near_lock.period_ps(f0)
            self.assertEqual(table[0][1], 11 * period)
            self.assertEqual(table[1][1], 21 * period)
            self.assertLess(table[-1][2], total)
            self.assertEqual(len(table), 64)


class Checks(unittest.TestCase):
    def test_1ghz_body_is_the_committed_bench(self):
        committed = open(os.path.join(BENCH, "decks/sup_body.spice")).read().splitlines()
        start = committed.index("Vdd vdd 0 1.2")
        expected = [l.replace("Ven enr", "Ven_u enr") for l in committed[start:] if l.strip()]
        self.assertEqual(checks.body(1.0)[2:], expected)

    def test_gates_are_restated_in_units_of_t(self):
        rows = checks.grade(1.25, {"t_timeout": 99.7635e-9, "d_mask0": 0.1e-9})
        self.assertEqual([r[0] for r in rows], ["t_timeout", "d_mask0"])
        self.assertAlmostEqual(rows[0][2], 82.5e-9)
        self.assertAlmostEqual(rows[0][3], 112.5e-9)
        self.assertEqual(rows[0][4], "pass")
        self.assertEqual(rows[1][4], "fail")

    def test_derive_reads_the_committed_tt_record(self):
        # The 1 GHz tt control: RST falls 3.549, 51.326, 78.624 ns; REFM rises 79.575.
        derived = checks.derive(1.0, [25.926e-9, 78.552e-9], [3.549e-9, 51.326e-9, 78.624e-9],
                                [4.575e-9, 79.575e-9])
        self.assertAlmostEqual(derived["d_mask0"], 1.026e-9, places=12)
        self.assertAlmostEqual(derived["d_mask_timeout_t3"], 0.951e-9, places=12)
        self.assertIsNone(derived["d_mask_timeout"])


class Band(unittest.TestCase):
    def row(self, phase, rst, bup="H", aup="H"):
        return (phase, {"bup": bup, "aup": aup, "adnn": "H", "over": rst, "set": rst, "rst": rst}, 0, 1)

    def test_brackets_from_an_increasing_sweep(self):
        rows = [self.row(p, "L") for p in (0.752, 0.8, 0.872)] + [self.row(p, "H") for p in (0.876, 0.9, 0.96)] \
            + [self.row(p, "L") for p in (0.964, 1.0)] + [self.row(1.8, "H")]
        band = report.band(rows)
        self.assertEqual(band["entry"], (0.872, 0.876))
        self.assertEqual(band["release"], (0.96, 0.964))
        self.assertEqual(report.band_facts(0.8, rows, band)["width_T"], 0.088)

    def test_no_assertion_in_range(self):
        rows = [self.row(p, "L") for p in near_lock.phases()[:-1]] + [self.row(1.8, "H")]
        band = report.band(rows)
        self.assertIsNone(band["entry"])
        self.assertIsNone(report.band_facts(1.0, rows, band)["width_T"])


if __name__ == "__main__":
    unittest.main()
