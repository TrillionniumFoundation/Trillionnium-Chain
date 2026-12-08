#!/usr/bin/env python3
"""Conditional placement and bandwidth bounds; no native service claim."""
import itertools
import json

placements = list(itertools.product(range(3), repeat=6))
worst_survivors = [min(p.count(d) for d in range(3)) for p in placements]
assert len(placements) == 729
assert max(worst_survivors) == 2
assert not any(w >= 4 for w in worst_survivors)
print(json.dumps({
    "assignments_enumerated": len(placements),
    "best_worst_surviving_distinct_indices": max(worst_survivors),
    "assignments_surviving_all_two_domain_losses": sum(w >= 4 for w in worst_survivors),
    "window_rtt_upper_bounds_mib_s": {
        str(w): w * 16384 / 0.02 / 2**20 for w in (1, 8, 64)
    },
    "scope": "Finite conditional arithmetic; no storage, WAN, CPU or independence evidence.",
}, indent=2))
