from itertools import product
import unittest

from sequential import (BARRIER, F, check_panel, constant_e, constant_minimum,
                        fixed_minimum, gate_scenarios, trace)


class SequentialTests(unittest.TestCase):
    def test_martingale(self):
        # Conditional on each length-four path, fair signs preserve expected wealth.
        for past in product((F(-1), F(0), F(1)), repeat=4):
            _, before, _ = trace(past)
            _, up, _ = trace((*past, F(1)))
            _, down, _ = trace((*past, F(-1)))
            self.assertEqual((up+down)/2, before)
            self.assertLessEqual((up+2*down)/3, before)

    def test_max_exact(self):
        for n in range(1, 8):
            value = max(trace(d)[0] for d in product((F(-1), F(1)), repeat=n))
            self.assertEqual(value, constant_e(F(1), n))
        self.assertEqual(constant_minimum(F(1)), 14)
        self.assertEqual(fixed_minimum(F(1)), 16)

    def test_annotate_crossing(self):
        peak, terminal, first = trace([F(1)]*14+[F(-1)]*8)
        self.assertEqual(first, 14)
        self.assertGreaterEqual(peak, BARRIER)
        self.assertLess(terminal, BARRIER)

    def test_variation(self):
        # Same 0.1 mean, same n, different outcomes for the mixture.
        path = ([F(-1)]*9+[F(1)]*11)*6
        constant = [F(1, 10)]*120
        self.assertEqual(sum(path), sum(constant))
        self.assertIsNone(trace(path)[2])
        self.assertEqual(trace(constant)[2], 102)

    def test_group_validation(self):
        for row in [["0", "0", "0", "0", "0"], ["-1", "1", "1", "0", "0"]]:
            with self.assertRaisesRegex(ValueError, "probability"):
                check_panel(([0, 0, 0, 0, 1], [0, 0, 0], [row]), 1, 1, 1)
        with self.assertRaises(ValueError):
            trace([F(11, 10)])

    def test_owner_kernel(self):
        self.assertEqual([x["fixed_hoeffding"] for x in gate_scenarios()],
                         [156956, 39239, 6279, 1570, 393, 16])


if __name__ == "__main__":
    unittest.main()
