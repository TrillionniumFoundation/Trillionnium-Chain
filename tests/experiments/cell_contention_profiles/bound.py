"""Enumerate allocation bounds for the specific 4-client cold-transfer fixture."""
from fractions import Fraction
from itertools import combinations_with_replacement
import json

CHUNKS = 16
BLOCK = 16384 + 9
MANIFEST = 820
INVENTORY = 11
BUDGET = 3 * (MANIFEST + INVENTORY + CHUNKS * BLOCK)


def allocations(manifests, inventories):
    # Ignore unused allowance, partial frames and retries when taking the upper bound.
    # A committed unique chunk in this fixture required its own complete response.
    remaining = BUDGET - MANIFEST * manifests - INVENTORY * inventories
    limit = min(CHUNKS * manifests, remaining // BLOCK)
    candidates = []
    for active in combinations_with_replacement(range(CHUNKS + 1), manifests):
        if sum(active) == limit:
            candidates.append((0,) * (4 - manifests) + active)
    if not candidates:
        raise ValueError("unattainable abstract block count")
    best = max(candidates, key=lambda xs: Fraction(sum(xs) ** 2, 4 * sum(x*x for x in xs)))
    most_finished = max(candidates, key=lambda xs: xs.count(CHUNKS))
    return {
        "manifests": manifests, "inventory_frames": inventories, "budget": BUDGET,
        "max_blocks": limit, "max_complete_upper_bound": limit // CHUNKS,
        "max_jain_example": best, "complete_in_max_jain_example": best.count(CHUNKS),
        "most_complete_example": most_finished,
        "unallocated_bytes_at_max_blocks": remaining - BLOCK * limit,
    }


if __name__ == "__main__":
    print(json.dumps([allocations(m, n) for m in (3, 4) for n in (0, m)], indent=2))
