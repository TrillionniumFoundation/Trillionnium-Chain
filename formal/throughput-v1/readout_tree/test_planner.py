"""Use independently enumerated labelled trees and actual frame lengths."""
from functools import lru_cache
from itertools import permutations
import math
import struct
import unittest

import frames
import planner


def raw_record(rows):
    m = min(49, len(rows))
    header = struct.pack("<8sIIII32sd", b"TRIALQR1", len(rows), m, 49, 10, bytes(range(32)), 7.25)
    ids = b"".join(struct.pack("<q", r) for r in sorted(rows))
    matrix = [((0.0 if (i + j) % 2 else -0.0) if j < i else (j - 17) / (i + 1))
              for i in range(m) for j in range(49)]
    right = [i * -0.125 for i in range(m * 10)]
    return header + ids + struct.pack(f"<{m * 59}d", *matrix, *right)


def shapes(order):
    if len(order) == 1:
        yield order[0]
    for boundary in range(1, len(order)):
        for left in shapes(order[:boundary]):
            for right in shapes(order[boundary:]):
                yield left, right


def evaluate(shards, packed):
    @lru_cache(None)
    def count(group):
        data = raw_record(group)
        n = len(frames.pack(data) if packed else data)
        chunks = math.ceil(n / 16384)
        return n + 238 + 45 * chunks, chunks + 1

    def walk(node):
        if type(node) is int:
            return (0, 0, 0), frozenset(shards[node])
        a, b = map(walk, node)
        x, y = count(a[1]), count(b[1])
        assert not a[1] & b[1]
        return (a[0][0] + b[0][0] + x[0] + y[0],
                a[0][1] + b[0][1] + x[1] + y[1],
                1 + max(a[0][2], b[0][2])), a[1] | b[1]

    return walk


class TestFrames(unittest.TestCase):
    def test_exact_matrix_bits_and_ids(self):
        for ids in ([0], [0, 1], range(7), range(48), range(49), range(80, 200),
                    range(0, 3200, 9), [1, 2, 3, 8, 9, 10], range(2**63 - 100, 2**63)):
            raw = raw_record(ids)
            spans = 1 + sum(b != a + 1 for a, b in zip(ids, ids[1:]))
            packed = frames.pack(raw)
            self.assertEqual(len(raw), frames.size(len(ids), spans, False))
            self.assertEqual(len(packed), frames.size(len(ids), spans, True))
            self.assertEqual(frames.unpack(packed), raw)

    def test_frame_schema(self):
        raw = raw_record(range(51))
        packed = frames.pack(raw)
        for value in (raw[:-1], raw + bytes(1), raw[:-8] + struct.pack("<d", math.inf)):
            with self.assertRaises(ValueError):
                frames.pack(value)
        for value in (packed[:-1], packed + bytes(1), raw, packed[:68] + bytes(16) + packed[84:]):
            with self.assertRaises(ValueError):
                frames.unpack(value)
        with self.assertRaises(ValueError):
            frames.pack(raw_record([1, 1, 1]))

    def test_response_formula(self):
        for n in (1, 16383, 16384, 16385, 32768, 32769):
            chunks = math.ceil(n / 16384)
            self.assertEqual(planner.price(n), (n + 238 + 45 * chunks, chunks + 1))


class TestPlanner(unittest.TestCase):
    def test_global_and_ordered_oracles(self):
        for shards in ([[1], [81], [0, 7, 8], [2, 3], [4, 5, 6, 9], [94, 95]],
                       [range(10), range(100, 9000), range(10, 43), range(43, 100)],
                       [range(i, 300, 5) for i in range(5)]):
            indices = tuple(range(len(shards)))
            for packed in (False, True):
                walk = evaluate(shards, packed)
                for ordered in (False, True):
                    orders = (indices,) if ordered else permutations(indices)
                    scores = [walk(tree)[0] for order in orders for tree in shapes(order)]
                    for budget in range((len(indices) - 1).bit_length(), len(indices)):
                        best = min(s for s in scores if s[2] <= budget)
                        result = planner.optimize(shards, ordered=ordered, packed=packed, depth=budget)
                        self.assertEqual(result[:3], best)
                        self.assertEqual(walk(result.tree), (best, frozenset().union(*shards)))

    def test_partition_contract(self):
        for args in ([], [[]], [[0], [0]], [[-1]], [[True]], [[2**63]], [[i] for i in range(12)]):
            with self.assertRaises(ValueError):
                planner.optimize(args)
        with self.assertRaises(ValueError):
            planner.optimize([[0], [1], [2]], depth=1)
        self.assertEqual(planner.optimize([[5]]), (0, 0, 0, 0))

    def test_skew_and_frontier(self):
        shards = [range(a, b) for a, b in zip((0, 5, 42, 91, 156, 316, 1248),
                                               (5, 42, 91, 156, 316, 1248, 7494))]
        self.assertEqual(planner.optimize(shards, packed=False)[:3], (327415, 39, 6))
        self.assertEqual(planner.optimize(shards, packed=False, depth=3)[:3], (382617, 41, 3))
        self.assertEqual(planner.optimize(shards)[:3], (156753, 24, 3))
        self.assertEqual(planner.optimize([range(i * 49, i * 49 + 49) for i in range(32)],
                                          ordered=True)[:3], (882508, 124, 5))


if __name__ == "__main__":
    unittest.main()
