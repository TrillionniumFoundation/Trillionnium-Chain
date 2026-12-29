import random
import unittest
from itertools import combinations_with_replacement

from schedule import Plan, allocate


def vectors(n, h):
    # Stars and bars with the last part left idle.
    for cuts in combinations_with_replacement(range(h + 1), n):
        yield tuple(b - a for a, b in zip((0,) + cuts, cuts))


def exhaustive(curves, needs, missing, cap, price):
    def score(xs):
        keys = {key for keys, x in zip(needs, xs) if x for key in keys}
        amount = sum(missing[key] for key in keys)
        if amount <= cap:
            cost = sum(curves[i][x] for i, x in enumerate(xs)) + amount*price
            return Plan(cost, amount, sum(xs), xs)
    return min(p for xs in vectors(len(curves), len(curves[0])-1)
               if (p := score(xs)) is not None)


class Allocation(unittest.TestCase):
    def test_union(self):
        needs = [frozenset("ab"), frozenset("bc")]
        sizes = dict(a=1, b=6, c=2)
        rows = [[20, 3, 2], [20, 3, 2]]
        self.assertEqual(allocate(rows, needs, sizes, 9), Plan(6, 9, 2, (1, 1)))
        self.assertEqual(allocate(rows, needs, sizes, 8), Plan(22, 7, 2, (2, 0)))
        self.assertEqual(allocate(rows, needs, sizes, 9, 4), Plan(40, 0, 0, (0, 0)))

    def test_ties(self):
        empty = [frozenset()]*2
        self.assertEqual(allocate([[1, 0]]*2, empty, {}, 0).slots, (0, 1))
        self.assertEqual(allocate([[3, 3]]*2, empty, {}, 0).slots, (0, 0))
        self.assertEqual(allocate([[6, 3, 1, 0]]*2, empty, {}, 0).slots, (1, 2))

    def test_contract(self):
        for bad in ([[1, 1, 0]], [[0]], [[-1, 0]], [[True, 1]], [[2.0, 0]]):
            with self.assertRaises(ValueError):
                allocate(bad, [frozenset()], {}, 0)
        for table in ({}, {"a": -1}, {"a": False}):
            with self.assertRaises(ValueError):
                allocate([[2, 1]], [frozenset("a")], table, 1)

    def test_compare_every_feasible_vector(self):
        rng = random.Random(20261229)
        for n in range(1, 6):
            for h in range(1, 9):
                for _ in range(20):
                    rows = []
                    for i in range(n):
                        row = [h*7]
                        for diff in sorted(rng.randint(-7, 4) for _ in range(h)):
                            row.append(row[-1] + diff)
                        rows.append(row)
                    sizes = {k: rng.randrange(8) for k in range(6)}
                    deps = [frozenset(k for k in sizes if rng.randrange(2)) for i in rows]
                    args = rows, deps, sizes, rng.randrange(30), rng.randrange(5)
                    self.assertEqual(allocate(*args), exhaustive(*args))


if __name__ == "__main__":
    unittest.main()
