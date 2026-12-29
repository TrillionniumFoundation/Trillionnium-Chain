"""Exact response minimization for a fixed partition and fresh receivers."""
import argparse
from functools import lru_cache
import json
from typing import NamedTuple

from frames import LIMIT, size


class Plan(NamedTuple):
    responses: int
    connections: int
    depth: int
    tree: object  # leaf index, or (left, right)


def price(payload):
    """Manifest, payload, per-chunk descriptor and nine-byte response headers."""
    if type(payload) is not int or payload <= 0:
        raise ValueError("expected a nonempty payload")
    chunks = (payload + 16383) // 16384
    connections = chunks + 1
    manifest = 5 + len(b"fixed-qr-readout") + 160 + 48 + 36 * chunks
    return payload + manifest + 9 * connections, connections


def optimize(shards, *, packed=True, ordered=False, depth=None):
    """Choose a full binary tree of shard indices. Input IDs need not be dense."""
    n = len(shards)
    if not 1 <= n <= (128 if ordered else 11):
        raise ValueError("expected 1..11 shards or 1..128 in ordered mode")
    if depth is not None and (type(depth) is not int or depth < (n - 1).bit_length()):
        raise ValueError("depth cannot fit these leaves")
    if any(not s for s in shards) or sum(map(len, shards)) > LIMIT:
        raise ValueError("nonempty shards and bounded row count required")
    owners = {}
    for i, shard in enumerate(shards):
        for row in shard:
            if type(row) is not int or not 0 <= row < 1 << 63 or row in owners:
                raise ValueError("expected disjoint nonnegative int64 row IDs")
            owners[row] = 1 << i
    # Each adjacency joins two consecutive row IDs. It survives in a union
    # exactly when both endpoints are present, including same-shard pairs.
    adjacent = {}
    for row, bit in owners.items():
        if row + 1 in owners:
            pair = bit | owners[row + 1]
            adjacent[pair] = adjacent.get(pair, 0) + 1

    @lru_cache(None)
    def edge(mask):
        rows = sum(len(shard) for i, shard in enumerate(shards) if mask >> i & 1)
        runs = rows - sum(num for pair, num in adjacent.items() if mask & pair == pair)
        return price(size(rows, runs, packed))

    def divisions(mask):
        first = mask & -mask
        rest = mask ^ first
        if ordered:
            # Only intervals can occur at entry in this mode.
            while rest:
                yield mask ^ rest, rest
                rest &= rest - 1
        else:
            right = rest
            while right:
                yield mask ^ right, right
                right = (right - 1) & rest

    @lru_cache(None)
    def solve(mask, budget):
        if mask.bit_count() == 1:
            return Plan(0, 0, 0, mask.bit_length() - 1)
        best = None
        for a, b in divisions(mask):
            if max(a.bit_count(), b.bit_count()) > 1 << (budget - 1):
                continue
            left = solve(a, min(budget - 1, a.bit_count() - 1))
            right = solve(b, min(budget - 1, b.bit_count() - 1))
            x, y = edge(a), edge(b)
            score = (left.responses + right.responses + x[0] + y[0],
                     left.connections + right.connections + x[1] + y[1],
                     1 + max(left.depth, right.depth))
            if best is None or score < best[:3]:
                best = Plan(*score, (left.tree, right.tree))
        if best is None:
            raise ValueError("no feasible binary tree")
        return best

    try:
        return solve((1 << n) - 1, n - 1 if depth is None else min(depth, n - 1))
    finally:
        edge.cache_clear()
        solve.cache_clear()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("rows", type=int, nargs="+", help="sizes of consecutive shards")
    cli.add_argument("--full", action="store_true")
    cli.add_argument("--ordered", action="store_true")
    cli.add_argument("--depth", type=int)
    args = cli.parse_args()
    if min(args.rows) <= 0 or sum(args.rows) > LIMIT:
        cli.error("expected positive sizes within the study bound")
    parts = []
    offset = 0
    for length in args.rows:
        parts.append(range(offset, offset + length))
        offset += length
    plan = optimize(parts, packed=not args.full, ordered=args.ordered, depth=args.depth)
    print(json.dumps(plan._asdict()))
