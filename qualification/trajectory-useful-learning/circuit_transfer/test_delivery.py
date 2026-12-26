import unittest
from fractions import Fraction as Q
from itertools import product

from delivery import interval, feasible, price, audit


class Pricing(unittest.TestCase):
    def test_interval(self):
        self.assertIsNone(interval([(0, -1)]))
        self.assertIsNone(interval([(2, 1), (-2, -3)]))
        self.assertEqual(interval([(-2, -1), (4, 2)]), (Q(1, 2), Q(1, 2)))
        self.assertEqual(interval([(-2, -1)]), (Q(1, 2), None))

    def test_two_resources(self):
        # Winner t only at the point p=r=2 and nowhere on either axis.
        costs = dict(t=(10, 2, 2), a=(12, 1, 2), b=(8, 3, 2),
                     c=(12, 2, 1), d=(8, 2, 3), e=(13, 2, 2))
        t = feasible(costs, "t")
        self.assertEqual(t["witness"], (2, 2))
        self.assertEqual(t["solve_projection"], (2, 2))
        self.assertIsNone(t["solve_only"])
        self.assertIsNone(t["read_only"])
        self.assertIsNone(feasible(costs, "e"))

    def test_grid(self):
        costs = {idx: (w, s, 7-(w+s)%5) for idx, (w, s) in enumerate(product(range(4), repeat=2))}
        bounds = {k: feasible(costs, k) for k in costs}
        for p, r in product([Q(v, 4) for v in range(13)], repeat=2):
            values = {k: price(row, p, r) for k, row in costs.items()}
            for k, val in values.items():
                if val == min(values.values()):
                    self.assertIsNotNone(bounds[k])
                    low, high = bounds[k]["solve_projection"]
                    self.assertTrue(low <= p and (high is None or p <= high))

    def test_relay_reduces_new_visibility(self):
        r = dict(actions=19, changed=0, roots=1, bytes=158, added_solves=2,
                 additional_receivers=3, stages=[50, 0, 60, 48])
        ref = dict(actions=19, stages=[50, 50, 48])
        self.assertEqual(audit(r, ref, 2, 3, 6, {0: 3}, "replicate"), (158, 2, 6))
        with self.assertRaises(ValueError):
            audit(r, ref, 2, 2, 6, {0: 3}, "replicate")
        with self.assertRaises(ValueError):
            audit({**r, "bytes": 159}, ref, 2, 3, 6, {0: 3}, "replicate")
