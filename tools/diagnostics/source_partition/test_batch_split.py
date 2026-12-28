"""Small, fully artificial fixtures and direct enumeration."""
import itertools
import unittest
from collections import Counter

from batch_split import components, nearest, packing, protected, three_count


def independent(sizes):
    return components((i+1, i+1) for i, w in enumerate(sizes) for _ in range(w))


def brute(sizes):
    result = Counter()
    for assign in itertools.product(range(3), repeat=len(sizes)):
        w = [0, 0, 0]
        for j, size in zip(assign, sizes):
            w[j] += size
        if min(w) > 0:
            result[tuple(w)] += 1
    return result


class Tests(unittest.TestCase):
    def test_transitive_chain(self):
        rows = [(4, 20), (3, 12), (2, 12), (2, 11), (1, 11), (2, 11)]
        g = components(rows)
        self.assertEqual(g, [{"batches": [1, 2, 3], "rows": 5, "sources": 2},
                             {"batches": [4], "rows": 1, "sources": 1}])
        self.assertEqual(g, components(reversed(rows)))

    def test_identity_domain(self):
        self.assertEqual(len(components([(1, 4), (4, 1)])), 2)
        for rows in ([(0, 1)], [(1, None)], [(1, 0)], [(1, True)], []):
            with self.assertRaises(ValueError):
                components(rows)

    def test_labelled_multiplicity(self):
        g = independent([2, 2, 2, 2, 2])
        self.assertEqual(nearest(g, (6, 2, 2))["ordered"], 20)
        self.assertEqual(nearest(g, (2, 4, 4))["ordered"], 30)
        self.assertEqual(packing(g, [2])["families"], [[1, 5], [2, 10], [3, 10], [4, 5]])

    def test_overlap_meter(self):
        a = packing(independent([1, 1, 1]), [2])
        self.assertEqual((a["pairs_checked"], a["minimum_common_rows"],
                          a["minimum_common_sources"]), (3, 1, 1))
        b = packing(independent([2, 1, 1]), [1])
        self.assertEqual((b["max_packed"], b["minimum_common_sources"]), (2, 0))
        c = packing(independent([4, 1, 2]), [1])
        self.assertIsNone(c["minimum_common_rows"])

    def test_distance(self):
        g = independent([2, 2, 2, 2])
        self.assertEqual(nearest(g, (4, 1, 3), 0)["excluded_through"], 0)
        r = nearest(g, (4, 1, 3), fixed_train=True)
        self.assertEqual((r["distance"], r["ordered"]), (1, 12))
        self.assertEqual(r["solutions"][0]["sizes"], [4, 2, 2])

    def test_indivisible(self):
        g = components([(1, 6), (2, 6), (3, 7)])
        self.assertIsNone(nearest(g, (1, 1, 1), 2)["distance"])
        self.assertEqual(three_count([1, 1, 1], 1, 1), 6)
        self.assertEqual(protected(g, [1, 1, 1], 1)["ordered"], 2)
        self.assertEqual(packing(g, [1])["max_packed"], 1)

    def test_tie_break(self):
        g = components([(1, 1), (1, 1), (2, 2), (2, 3), (3, 4), (3, 5)])
        result = nearest(g, (2, 2, 2))["solutions"][0]
        self.assertEqual(result["ordered"], 6)
        self.assertEqual([part["batches"] for part in result["witness"]], [[1], [2], [3]])

    def test_against_all_assignments(self):
        for sizes in ([1, 3, 2], [2, 2, 2, 1], [1, 2, 3, 4, 1], [1, 3, 4, 5, 5, 7]):
            g = independent(sizes)
            expected = brute(sizes)
            n = sum(sizes)
            for v in range(1, n-1):
                for t in range(1, n-v):
                    target = (n-v-t, v, t)
                    self.assertEqual(three_count(sizes, v, t), expected[target])
                    self.assertEqual(nearest(g, target, 0)["ordered"], expected[target])
                    dist = {z: max(abs(x-y) for x, y in zip(target, z)) for z in expected}
                    r = min(dist.values())
                    res = nearest(g, target, radius=r)
                    self.assertEqual(res["distance"], r)
                    self.assertEqual({tuple(x["sizes"]): x["ordered"] for x in res["solutions"]},
                                     {k: c for k, c in expected.items() if dist[k] == r})

    def test_invalid_geometry(self):
        g = independent([1, 1, 1])
        with self.assertRaises(ValueError):
            nearest(g+g, (2, 2, 2))
        with self.assertRaises(ValueError):
            nearest(g, (1, 1, 2))


if __name__ == "__main__":
    unittest.main()
