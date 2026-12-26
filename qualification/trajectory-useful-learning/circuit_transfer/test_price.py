from fractions import Fraction as Q
from itertools import combinations_with_replacement, product
import unittest

from price import envelope, interval, metric, point


class TestPrice(unittest.TestCase):
    def test_small_exact(self):
        # All multisets of 3 lines with intercept 0..2 and slope -1..-4.
        for triplet in combinations_with_replacement(product(range(3), range(1, 5)), 3):
            lines = dict(enumerate(triplet))
            rules = envelope(lines)
            for i in range(13):
                p = Q(i, 12)
                winners = sorted(v for r in rules if Q(r["left"]) <= p <= Q(r["right"])
                                 for v in r["policies"])
                expected = sorted(k for k, (a, b) in lines.items()
                                  if 12*a-i*b == max(12*u-i*v for u, v in triplet))
                self.assertEqual(winners, expected)

    def test_point_tie_and_dominance(self):
        lines = {"a": (5, 6), "b": (4, 4), "c": (3, 2), "d": (4, 6), "e": (5, 6)}
        self.assertIsNone(interval(lines, "d"))
        self.assertEqual(interval(lines, "b"), (Q(1, 2), Q(1, 2)))
        self.assertEqual(point(lines, Q(1, 2)), ["a", "b", "c", "e"])

    def test_histograms(self):
        good = dict(net=3, correct=1, calls=7, by_calls=[1, 0, 0, 0, 0, 1],
                    wrong_by_calls=[1, 0, 0, 0, 0, 0])
        self.assertEqual(metric(good, 2, True), (1, 7))
        for k, v in (("correct", True), ("calls", 7.), ("net", 1), ("by_calls", [0]),
                     ("wrong_by_calls", [0, 0, 0, 0, 0, 1]), ("by_calls", [1, 1, 0, 0, 0, 0])):
            with self.assertRaises(ValueError):
                metric({**good, k: v}, 2, True)
