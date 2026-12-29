"""Independent finite integer oracles, also active under -O."""
from itertools import combinations_with_replacement, product
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from observation_bounds import gap_bounds, lease_bounds, nested_clock, ordered, publication_bounds, require


def ticks(pairs):
    return product(*(range(a, b+1) for a, b in pairs))


def exhaustive():
    gaps = placements = orderings = leases = 0
    for end in range(1, 10):
        for count in range(4):
            for seq in combinations_with_replacement(range(end+1), 2*count):
                pairs = list(zip(seq[::2], seq[1::2]))
                maxima = []
                for t in ticks(pairs):
                    times = (0, *t, end)
                    maxima.append(max(v-u for u, v in zip(times, times[1:])))
                require(gap_bounds(0, end, pairs) == [min(maxima), max(maxima)], "gap")
                gaps += 1
                placements += len(maxima)
    for w in product(list(combinations_with_replacement(range(4), 2)), repeat=3):
        ts = [t for t in ticks(w) if t[0] <= t[1] <= t[2]]
        if ts:
            require(ordered(w) == [[min(t), max(t)] for t in zip(*ts)], "marginals")
            orderings += 1
    for seq in combinations_with_replacement(range(6), 8):
        if seq[3] >= seq[4]:
            continue
        w = [list(s) for s in zip(seq[::2], seq[1::2])]
        result = lease_bounds(w[:2], w[2:], [3, 7])
        samples = [(max(c-a, d-b), 3*(c-a) + 7*(d-b), c-b) for a, b, c, d in ticks(w)]
        for values, key in zip(zip(*samples), ("max_age_ns", "total_byte_ns", "common_ns")):
            require(result[key] == [min(values), max(values)], key)
        leases += 1
    # Construct schedules by an independent event-by-event read of the current value.
    # Equal timestamps use a stable order chosen by each interleaving.
    merged = 0
    windows = list(combinations_with_replacement(range(4), 4))
    for s, h in product(windows, repeat=2):
        submits = [s[:2], s[2:]]
        scans = [h[:2], h[2:]]
        for g, k in combinations_with_replacement(range(3), 2):
            timeline = [*submits[:g], scans[0], *submits[g:k], scans[1], *submits[k:]]
            paths = [v for v in ticks(timeline) if list(v) == sorted(v)]
            if paths:
                pub, read = publication_bounds(submits, [[*scans[0], g], [*scans[1], k]])
                endpoints = [[min(col), max(col)] for col in zip(*paths)]
                require(endpoints == [*pub[:g], read[0], *pub[g:k], read[1], *pub[k:]],
                        "merged event bounds")
                maxima = [max(t[g], t[k+1]-t[g], 3-t[k+1]) for t in paths]
                require(gap_bounds(0, 3, read) == [min(maxima), max(maxima)], "merged gaps")
                merged += 1
    offsets = 0
    for end in range(1, 10):
        for a, c, s, t, d in combinations_with_replacement(range(end+1), 5):
            if a + d > end:
                continue
            result = nested_clock([a, end], [c, d], [s, t])
            origins = [v for v in range(end+1) if v >= a and v+d <= end]
            for shift, key in ((0, 'offset'), (s, 'start'), (t, 'end')):
                require(result[key] == [min(origins)+shift, max(origins)+shift], key)
            offsets += 1
    return dict(clock_windows=offsets, gap_windows=gaps, placements=placements, ordered_windows=orderings,
                lease_windows=leases, merged_schedules=merged)


if __name__ == "__main__":
    print(exhaustive())
