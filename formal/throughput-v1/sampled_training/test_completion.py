from fractions import Fraction as Q
from itertools import product
import unittest

from score_moments import ScoreBatch
from test_score_moments import explicit


class CompletionTests(unittest.TestCase):
    def test_grid_enumeration_with_empty_partial_and_full_prefixes(self):
        grid = [(w, [d], [s]) for w, d, s in product((1, 2, 3), (-2, 2), (-2, 2))]
        for prefix, m in (([], 3), ([(1.5, [1], [-.5])], 2),
                          ([(3, [2], [-2]), (2.25, [-1], [1])], 1)):
            for eta in (Q(1, 7), Q(3, 2), Q(100)):
                n = m+len(prefix)
                batch = ScoreBatch(b"b"*32, (1,)*n, 1, 3, 2, eta)
                for j, row in enumerate(prefix):
                    batch.add(batch.summarize(j, [row]))
                answers = [explicit(prefix+list(tail), 0, eta)
                           for tail in product(grid, repeat=m)]
                self.assertEqual(batch.bounds(), ((min(answers), max(answers)),))
                with self.assertRaises(ValueError):
                    batch.estimate()
                for j in range(len(prefix), n):
                    batch.add(batch.summarize(j, [grid[j]]))
                self.assertEqual(batch.bounds(), ((batch.estimate()[0],)*2,))

    def test_large_constant_weight_and_two_coordinates(self):
        b = ScoreBatch(b"b"*32, (1, 2**20-1), 2, 1, 3, Q(1, 1000))
        self.assertEqual(b.bounds(), ((-3, 3),)*2)
        b.add(b.summarize(0, [(1, [3, -3], [-1, 2])]))
        self.assertEqual(b.bounds(), ((-3+Q(6, 2**20), 3), (-3, 3-Q(6, 2**20))))

    def test_intermediate_peak(self):
        batch = ScoreBatch(b"b"*32, (41,), 1, 7, 2, Q(1, 5))
        answers = []
        for t in range(42):
            rows = [(7, [2], [2])]*t + [(1, [2], [-2])]*(41-t)
            answers.append(explicit(rows, 0, Q(1, 5)))
        optimum = max(answers)
        self.assertTrue(0 < answers.index(optimum) < 41)
        self.assertEqual(batch.bounds(), ((-optimum, optimum),))


if __name__ == "__main__":
    unittest.main()
