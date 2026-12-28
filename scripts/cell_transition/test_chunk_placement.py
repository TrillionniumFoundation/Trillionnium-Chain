"""Positive placement checks using small synthetic inventories."""
from itertools import product
import unittest

from chunk_placement import allocate, release_pair
from cell_transition import _project, _readback
from test_cell_transition import fixture


def oracle(sizes, a, b):
    best = None
    for assignment in product(range(3), repeat=len(sizes)):
        if any(len({assignment[i] for i in group}) != 3 for group in (a, b)):
            continue
        peak = max(sum(size for size, skip in zip(sizes, assignment) if skip != store)
                   for store in range(3))
        if best is None or peak < best:
            best = peak
    return best


class Placement(unittest.TestCase):
    def test_overlap_cases(self):
        for overlap in range(5):
            a = list(range(4))
            b = a[:overlap] + list(range(4, 8 - overlap))
            sizes = [1, 3, 5, 7, 11, 3, 1, 4][:8 - overlap]
            result = allocate(sizes, a, b, exact=True)
            self.assertEqual(max(result.used), oracle(sizes, a, b))
            self.assertTrue(result.optimal)
            for group, row in zip((a, b), result.withheld):
                for store in range(3):
                    self.assertGreater(row[store], 0)
                    self.assertEqual(row[store], sum(sizes[i] for i in group
                                                     if result.missing[i] == store))

    def test_repeated_positions(self):
        result = allocate([8, 8, 8], [0, 1, 1, 2], [1, 2, 2, 0])
        self.assertEqual(result.used, (16, 16, 16))
        self.assertEqual(result.withheld, ((8, 8, 8),) * 2)
        self.assertTrue(result.optimal)

    def test_small_weighted_pairs(self):
        for sizes in product((1, 2, 9), repeat=4):
            for a, b in (([0, 1, 2], [1, 2, 3]), ([1, 2, 3], [0, 1, 2, 3])):
                result = allocate(sizes, a, b, exact=True)
                self.assertEqual(max(result.used), oracle(sizes, a, b))
                self.assertEqual(sum(result.used), 2 * sum(sizes))

    def test_each_two_stores_read_both_releases(self):
        a, b = fixture(), fixture(67, 3)
        keys, plan = release_pair(a[:2], b[:2])
        self.assertEqual(len(keys), 15)
        stores = [{key for key, skip in zip(keys, plan.missing) if skip != i} for i in range(3)]
        for wire, pin, content in (a, b):
            members = _project(wire, pin)
            target = {part for member in members for part in member.chunks}
            for i in range(3):
                self.assertTrue(target - stores[i])
                available = stores[i] | stores[(i + 1) % 3]
                held = {part: content(part) for part in target if part in available}
                for member in members:
                    _readback(member, {}, held.__getitem__)
                self.assertEqual(set(held), target)


if __name__ == "__main__":
    unittest.main()
