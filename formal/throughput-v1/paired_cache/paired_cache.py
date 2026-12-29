"""Plan two waves with a fresh, persistent receiver cache for each selected pair."""
from collections import Counter
from functools import lru_cache
from itertools import product
import json
from pathlib import Path
import sys


def demand(rows):
    """Each row is a list of [chunk identity, positive byte length] positions."""
    sizes = {}
    sets = []
    for pieces in rows:
        if not isinstance(pieces, list) or not pieces:
            raise ValueError("one nonempty chunk list per member")
        unique = set()
        for tag, size in pieces:
            if type(size) is not int or size < 1 or type(tag) is not str or not tag:
                raise ValueError("chunk identity and positive integer length")
            if sizes.setdefault(tag, size) != size:
                raise ValueError("inconsistent length for identity")
            unique.add(tag)
        sets.append(unique)
    return sizes, sets


def schedule(sources, pairs):
    # Each source and each cache has two incident jobs. Search the bounded
    # orientation choices in deterministic order, including parallel edges.
    count = len(pairs)
    for order in product((0, 1), repeat=count):
        waves = [[pair[side ^ step] for pair, side in zip(pairs, order, strict=True)]
                 for step in range(2)]
        if all(len({sources[i] for i in wave}) == count for wave in waves):
            return waves
    raise ArithmeticError("two-regular bipartite assignment required")


def solve(sources, rows):
    if not isinstance(rows, list) or not 2 <= len(rows) <= 16 or len(rows) % 2:
        raise ValueError("two to sixteen members in pairs")
    if not isinstance(sources, list) or len(sources) != len(rows):
        raise ValueError("source list length")
    if any(type(s) is not int or s < 0 for s in sources) or set(Counter(sources).values()) != {2}:
        raise ValueError("two members at each nonnegative source index")
    sizes, sets = demand(rows)

    def total(tags):
        return sum(sizes[t] for t in tags)

    count = len(rows)
    cold = sum(total(s) for s in sets)
    overlap = [[total(a & b) for b in sets] for a in sets]

    @lru_cache(None)
    def best(mask):
        if not mask:
            return 0, ()
        left = mask & -mask
        i = left.bit_length() - 1
        remaining = mask ^ left
        answer = None
        for j in range(i+1, count):
            if remaining & (1 << j):
                cost, pairs = best(remaining ^ (1 << j))
                candidate = (cost - overlap[i][j], ((i, j),) + pairs)
                if answer is None or candidate < answer:
                    answer = candidate
        return answer

    negative_gain, pairs = best((1 << count) - 1)
    waves = schedule(sources, pairs)
    payload = sum(total(sets[i] | sets[j]) for i, j in pairs)
    if payload != cold + negative_gain:
        raise ArithmeticError("cost accounting")
    return dict(isolated_bytes=cold, payload_bytes=payload, saved_bytes=-negative_gain,
                distinct_bytes=sum(sizes.values()), pairs=[list(p) for p in pairs], waves=waves)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 paired_cache.py PLAN.json")
    plan = json.loads(Path(sys.argv[1]).read_bytes())
    print(json.dumps(solve(plan["sources"], plan["members"]), indent=2))
