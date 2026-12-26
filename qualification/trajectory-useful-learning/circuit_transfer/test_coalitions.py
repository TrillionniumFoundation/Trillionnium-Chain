from fractions import Fraction as F
from itertools import product, permutations
import unittest

from coalitions import assess, game


class Attribution(unittest.TestCase):
    def test_all_binary_games(self):
        for values in product((F(0), F(1)), repeat=8):
            report = game(values)
            oracle = [F(0)]*3
            for order in permutations(range(3)):
                s = 0
                for i in order:
                    t = s+(1 << i)
                    oracle[i] += (values[t]-values[s])/6
                    s = t
            self.assertEqual(report["phi"], oracle)
            self.assertEqual(report["remove_loss"], [values[7]-values[7-(1 << i)] for i in range(3)])

    def test_additive(self):
        g = game([F(i, 7) for i in range(8)])
        self.assertEqual(g["positive_interactions"], 0)
        self.assertEqual(g["negative_edges"], 0)
        self.assertEqual(g["phi"], g["remove_loss"])

    def test_crowding(self):
        g = game([F(x, 4) for x in [0, 4, 4, 4, 4, 4, 4, 3]])
        self.assertEqual(g["phi"], [F(1, 4)]*3)
        self.assertEqual(g["positive_allocation_harmful_last"], 3)

    def test_complement(self):
        g = game([F(0)]*7+[F(1)])
        self.assertEqual(g["positive_interactions"], 3)
        self.assertEqual(g["phi"], [F(1, 3)]*3)

    def test_reject_fraction(self):
        for x in (-1, 2, 0.5):
            with self.assertRaises(ValueError):
                game([F(0)]*7+[x])

    def test_missing_model(self):
        with self.assertRaisesRegex(ValueError, "strategy inventory"):
            assess({"rates": {}}, {"sources": ["a", "b", "c"], "model_sha256": {}}, 7)


if __name__ == "__main__":
    unittest.main()
