from itertools import combinations
import unittest

from peer_audit import degrees, distances, edges, ledger


class TestChainGraph(unittest.TestCase):
    def test_order(self):
        # On a path rooted at 0 the depths are 0,1,2,3, rooted at 1 they are 1,0,1,2.
        self.assertEqual(distances(41, (0, 1, 2, 3), 0), (6, {0: 4}))
        self.assertEqual(distances(41, (0, 1, 2, 3), 1), (4, {1: 4}))
        self.assertEqual(distances(20, (0, 1, 2, 3), 3), (2, {3: 3, 2: 1}))

    def test_all_subsets(self):
        for n, expected in enumerate((1, 2, 7, 38), 1):
            for owners in combinations(range(4), n):
                good = 0
                for graph in range(64):
                    try:
                        jumps, sizes = distances(graph, owners, 0)
                    except ValueError:
                        continue
                    self.assertEqual(sum(sizes.values()), n)
                    self.assertEqual(sum(degrees(graph, owners)), 2*len(edges(graph)))
                    self.assertGreaterEqual(jumps, graph.bit_count())
                    self.assertLessEqual(jumps, n*(n-1)//2)
                    good += 1
                self.assertEqual(good, expected)

    def test_missing_endpoints_and_loops(self):
        for args in [(63, (0, 1, 2, 3), 0), (1, (1, 2), 0), (0, (0, 1), 2), (1, (0, 0), 0)]:
            with self.assertRaises(ValueError):
                distances(*args)

    def test_records(self):
        ledger([200, 170, 48], 418, 3, 2)
        for u in ([200, 171, 48], [200, 171, 47], [370, 48], [-1, 371, 48], [True, 369, 48]):
            with self.assertRaises(ValueError):
                ledger(u, 418, 3, 2)
