"""Exact cold-read application bytes for small, ordered object partitions."""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from itertools import permutations
import json


PIECE = 16384


def fee(length, first, stop):
    """Body plus bidirectional application bytes for positions [first, stop)."""
    count = (length + PIECE - 1) // PIECE
    if not 0 <= first < stop <= count <= 11:
        raise ValueError("expected a positive contiguous interval within 1..11 pieces")
    body = min(length, stop * PIECE) - first * PIECE
    owners = Counter(pos % 3 for pos in range(first, stop))
    sessions = sum((n + 1) // 2 for n in owners.values())
    info = 146 + len(str(length))
    fixed = 139 + 178 + info + (count + 7) // 8
    return body + fixed * sessions + 30 * (stop - first)


@dataclass(frozen=True)
class Solution:
    low: Fraction
    high: Fraction
    full: int
    singleton: Fraction
    count: int
    example: tuple

    def expected(self, full_share):
        """Use an integer or Fraction for exact expected application bytes."""
        return self.singleton + full_share * (self.full - self.singleton)


def optimize(lengths, *, weights=None, scope="whole", minimum=3):
    """Return all cost lines minimal somewhere on 0 <= full-read share <= 1.

    A group is an ordered list of items. Permuting the groups is immaterial.
    Singleton weights are nonnegative integers and are normalized internally.
    'cover' computes a range-read budget only, not a whole-object delivery.
    """
    lengths = tuple(lengths)
    n = len(lengths)
    weights = (1,) * n if weights is None else tuple(weights)
    if not n or any(type(x) is not int or x <= 0 for x in lengths):
        raise ValueError("positive integer lengths required")
    if (len(weights) != n or any(type(x) is not int or x < 0 for x in weights)
            or not sum(weights)):
        raise ValueError("specify one nonnegative weight per item and positive total")
    if scope not in {"whole", "cover"} or type(minimum) is not int or not 1 <= minimum <= 11:
        raise ValueError("choose whole or cover and a piece minimum from 1 to 11")
    scale = sum(weights)

    @lru_cache(None)
    def solve(items):
        # Key: integer (weighted singleton sum, full). Value: multiplicity and witness.
        if not items:
            return {(0, 0): (1, ())}
        table = {}
        bits = items
        while bits:
            # The group containing the least remaining ID is the unique next group.
            if bits & (items & -items):
                ids = tuple(i for i in range(n) if bits & (1 << i))
                size = sum(lengths[i] for i in ids)
                pieces = (size + PIECE - 1) // PIECE
                if minimum <= pieces <= 11:
                    full = fee(size, 0, pieces)
                    rest = solve(items ^ bits)
                    for order in permutations(ids):
                        single = 0
                        offset = 0
                        for i in order:
                            end = offset + lengths[i]
                            cost = full if scope == "whole" else fee(
                                size, offset // PIECE, (end + PIECE - 1) // PIECE)
                            single += weights[i] * cost
                            offset = end
                        for (other, total), (ways, witness) in rest.items():
                            key = (single + other, full + total)
                            layout = (order,) + witness
                            old, best = table.get(key, (0, layout))
                            table[key] = (old + ways, min(best, layout))
            bits = (bits - 1) & items
        return table

    table = solve((1 << n) - 1)
    lines = []
    for (a, b), (count, example) in sorted(table.items()):
        low, high = Fraction(0), Fraction(1)
        for c, d in table:
            # a + p*(scale*b-a) <= c + p*(scale*d-c)
            slope = scale * (b - d) + c - a
            if slope > 0:
                high = min(high, Fraction(c - a, slope))
            elif slope < 0:
                low = max(low, Fraction(c - a, slope))
            elif a > c:
                break
        else:
            if low <= high:
                lines.append(Solution(low, high, b, Fraction(a, scale), count, example))
    return lines


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("lengths", type=int, nargs="+")
    parser.add_argument("--weights", type=int, nargs="+")
    parser.add_argument("--scope", choices=["whole", "cover"], default="whole")
    parser.add_argument("--minimum", type=int, default=3)
    args = parser.parse_args()
    options = optimize(**vars(args))
    print(json.dumps([dict(low=str(x.low), high=str(x.high), full=x.full,
                           singleton=str(x.singleton), count=x.count, example=x.example)
                      for x in options], indent=2))
