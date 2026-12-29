"""Positive synthetic examples and an independent permutation-and-cut oracle."""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import combinations, permutations
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from piece_layout import fee, optimize


@lru_cache(None)
def sessions(ids):
    if not ids:
        return 0
    # Either use just the first position or combine it with one of its peers.
    best = sessions(ids[1:])
    for j in range(1, len(ids)):
        if (ids[j] - ids[0]) % 3 == 0:
            best = min(best, sessions(ids[1:j] + ids[j+1:]))
    return 1 + best


def bill(length, ids):
    pieces = [min(length-i, 16384) for i in range(0, length, 16384)]
    visits = sessions(tuple(ids))
    tx = 139 * visits + 17 * len(ids)
    rx = (324 + len(str(length)) + len(range(0, len(pieces), 8))) * visits
    return tx + rx + sum(13 + pieces[i] for i in ids)


def brute(sizes, weights, scope, minimum):
    result = {}
    for order in permutations(range(len(sizes))):
        for mask in range(1 << (len(order)-1)):
            groups = [[]]
            for j, index in enumerate(order):
                if j and (mask >> (j-1)) & 1:
                    groups.append([])
                groups[-1].append(index)
            key = tuple(sorted((tuple(g) for g in groups), key=min))
            if key in result:
                continue
            a = b = 0
            for group in groups:
                size = sum(sizes[i] for i in group)
                tiles = list(range(0, size, 16384))
                if not minimum <= len(tiles) <= 11:
                    break
                cost = bill(size, range(len(tiles)))
                b += cost
                offset = 0
                for ident in group:
                    end = offset+sizes[ident]
                    subset = [i for i, start in enumerate(tiles)
                              if start < end and start+16384 > offset]
                    a += weights[ident] * (cost if scope == "whole" else bill(size, subset))
                    offset = end
            else:
                result[key] = (Fraction(a, sum(weights)), b)
    return result


class LayoutTests(unittest.TestCase):
    def test_frame_cost(self):
        for pieces in range(1, 12):
            for tail in (1, 1435, 16384):
                size = 16384*(pieces-1)+tail
                for left, right in combinations(range(pieces+1), 2):
                    self.assertEqual(fee(size, left, right), bill(size, range(left, right)))

    def test_envelope(self):
        for sizes, weights in [([18200, 21300, 15100, 15100], [1]*4),
                               ([9835, 39002, 12345, 11000], [5, 1, 0, 3]),
                               ([32802, 16384, 2900], [3, 2, 2])]:
            for scope in ('whole', 'cover'):
                for minimum in (1, 3):
                    raw = brute(sizes, weights, scope, minimum)
                    counts = Counter(raw.values())
                    options = optimize(sizes, weights=weights, scope=scope, minimum=minimum)
                    points = {Fraction(0), Fraction(1)}
                    for (a,b), (c,d) in combinations(counts, 2):
                        if b-a != d-c:
                            cross = (c-a)/(b-a-d+c)
                            if 0 < cross < 1:
                                points.add(cross)
                    for option in options:
                        self.assertEqual(raw[option.example], (option.singleton, option.full))
                        self.assertEqual(counts[raw[option.example]], option.count)
                        points.update((option.low, option.high))
                    grid = sorted(points)
                    for q in grid + [(x+y)/2 for x,y in zip(grid, grid[1:])]:
                        best = min((1-q)*a + q*b for a,b in counts)
                        wanted = {k for k in counts if (1-q)*k[0] + q*k[1] == best}
                        selected = [v for v in options if v.low <= q <= v.high]
                        self.assertEqual(wanted, {(v.singleton,v.full) for v in selected})
                        self.assertTrue(all(v.expected(q) == best for v in selected))

    def test_example(self):
        lines = optimize([18200, 21300, 15100, 15100])
        self.assertEqual([line.count for line in lines], [8, 24])
        self.assertEqual(lines[0].high, lines[1].low)
        self.assertEqual(lines[0].high, Fraction(34910, 36347))


if __name__ == '__main__':
    unittest.main()
