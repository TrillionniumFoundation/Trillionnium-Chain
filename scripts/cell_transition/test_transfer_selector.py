"""Synthetic positive examples only."""
import itertools
import unittest
from fractions import Fraction

from transfer_selector import LEAF, bands, frontier, select


def one_missing(width):
    return dict(width=width, sizes=[32769, 32769, 32769, 32769],
                ranges=[[2, 32764, 32769], [1, 32766, 32769],
                        [2, 16382, 16386], [0, 32768, 32769]],
                complete=[[f, i] for f in range(4) for i in range(2) if (f, i) != (2, 0)])


class TransferTest(unittest.TestCase):
    def test_complete_piece_beats_two_proofs(self):
        data = one_missing(32768)
        for fee in (0, 512, 65536):
            for p in (None, 0, Fraction(2, 3), 1):
                plan = select(data, fee, p)["selected"]
                self.assertEqual(plan["now"], [32768, 1])
                self.assertEqual(plan["add"], [0, 0])

    def test_one_held_leaf_changes_choice(self):
        data = dict(one_missing(32768), maps_cached=True, held=[[2, 0, 0]])
        self.assertEqual(select(data)["selected"]["now"], [16557, 1])

    def test_expiring_leaves(self):
        data = dict(width=32768, sizes=[49159, 1], maps_cached=True,
                    held=[[0, 0, 0]], ranges=[[0, 0, 1], [0, 0, 1]])
        self.assertEqual(select(data, retain=False, probability=1)["selected"]["now"], [16557, 1])
        self.assertEqual(select(data, retain=False, probability=0)["selected"]["now"], [0, 0])

    def test_independent_schedule_enumeration(self):
        # Each of two files has two equal leaves and one full piece.
        for requests in itertools.product((1, 2), repeat=2):
            spans = [[f, 0, n * LEAF] for f, n in enumerate(requests)]
            data = dict(width=2 * LEAF, sizes=[2 * LEAF] * 2, ranges=spans + spans[:1])
            for fee in (0, 512, 16384):
                lines = []
                for modes in itertools.product(("piece", "fill", "repeat"), repeat=2):
                    first = extra = 0
                    if modes != ("piece", "piece"):
                        first += 2 * (52 + 32 + 32) + fee
                    for mode, n in zip(modes, requests):
                        if mode == "piece":
                            first += 2 * LEAF + fee
                        else:
                            first += n * (LEAF + 141 + fee)
                            if n == 1:
                                extra += LEAF + 141 + fee if mode == "fill" else 2 * LEAF + fee
                    lines.append((first, extra))
                _, plans = frontier(data, fee)
                for lo, hi, plan in bands(plans, fee):
                    for p in (lo, hi):
                        self.assertEqual(plan.cost(fee, p), min(a + p * b for a, b in lines))
                low = min(a for a, _ in lines)
                high = min(a + b for a, b in lines)
                oracle = min(max(a - low, a + b - high) for a, b in lines)
                self.assertEqual(select(data, fee)["value"], str(oracle))


if __name__ == "__main__":
    unittest.main()
