"""Compare with direct exhaustive two-wave permutations on short instances."""
from itertools import permutations, product
import unittest

from paired_cache import solve


class Planner(unittest.TestCase):
    def check(self, sources, rows):
        plan = solve(sources, rows)
        a, b = plan["waves"]
        self.assertEqual(sorted(a + b), list(range(len(rows))))
        for wave in (a, b):
            self.assertEqual({sources[i] for i in wave}, set(sources))
        self.assertEqual(len(plan["pairs"]), len(sources)//2)
        seen = set()
        sent = 0
        for wave in (a, b):
            for lane, i in enumerate(wave):
                for key, n in rows[i]:
                    if (lane, key) not in seen:
                        sent += n
                        seen.add((lane, key))
        self.assertEqual(plan["payload_bytes"], sent)
        self.assertGreaterEqual(sent, plan["distinct_bytes"])
        self.assertEqual(sent + plan["saved_bytes"], plan["isolated_bytes"])
        return sent

    def test_parallel_edges_and_repeats(self):
        items = [[["x", 11], ["x", 11]], [["x", 11]], [["z", 2]], [["z", 2]]]
        self.assertEqual(self.check([0, 0, 1, 1], items), 13)

    def test_global_union_is_only_a_lower_bound(self):
        self.assertEqual(self.check([0, 1, 0, 1], [[["a", 3]]] * 4), 6)

    def test_cost_by_all_permutations(self):
        sources = [2, 2, 4, 6, 4, 6]
        valid = [p for p in permutations(range(6)) if
                 len({sources[i] for i in p[:3]}) == len({sources[i] for i in p[3:]}) == 3]
        self.assertEqual(len(valid), 288)
        for assignment in product(range(3), repeat=6):
            items = [[[str(key), 1 << key], ["fixed", 3]] for key in assignment]
            sent = self.check(sources, items)
            cheapest = min(sum(3 + sum(1 << k for k in {assignment[p[j]], assignment[p[j+3]]})
                               for j in range(3)) for p in valid)
            self.assertEqual(sent, cheapest)

    def test_sixteen(self):
        items = [[[str(j % 8), j % 8 + 1]] for j in range(16)]
        self.assertEqual(self.check([i//2 for i in range(16)], items), 36)

    def test_inputs(self):
        for sources, items in (([0, 1], [[["a", 3]]] * 2),
                               ([0, 0], [[["a", 3]], [["a", 1]]]),
                               ([0, 0], [[["a", True]]] * 2),
                               ([0, 0], [[], []])):
            with self.assertRaises(ValueError):
                solve(sources, items)


if __name__ == "__main__":
    unittest.main()
