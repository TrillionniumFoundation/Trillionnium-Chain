"""Finite arithmetic regression checks, not a machine proof of the universal statement."""
import json
from fractions import Fraction as F
from itertools import product, accumulate
from bounds import Stage, Bounds, bounds, prefix, virtual, required_burst, peak_pending, require

# Explicit parents and per-item service costs, measured in synthetic ticks.
NETWORKS = [
    [((), 1)],
    [((), 1), ((0,), 2)],
    [((), 2), ((0,), 1)],
    [((), 2), ((0,), 2)],
    [((), 1), ((0,), 3), ((1,), 2)],
    [((), 3), ((0,), 2), ((1,), 2), ((2,), 1)],
    [((), 2), ((), 1), ((0, 1), 3)],
    [((), 2), ((0,), 1), ((0,), 3), ((1, 2), 2)],
    [((), 1), ((0,), 2), ((), 0), ((1, 2), 3)],
    [((), 1), ((), 3), ((0,), 1), ((2,), 2), ((1, 3), 1)],
    [((), 0), ((0,), 0)],
]


def enumerate_paths(graph):
    paths = []
    for v in graph:
        upstream = [p for k in v.parents for p in paths[k]] or [()]
        paths.append([p + (v,) for p in upstream])
    return [x for group in paths for x in group]


def simulate(graph, arrivals, weights, mode):
    times = []
    for n, v in enumerate(graph):
        release = [max((times[k][i] for k in v.parents), default=a)
                   for i, a in enumerate(arrivals)]
        first = prefix(release)
        limits = [v.t + max(first[i] + v.c * sum(weights[i:j+1]) for i in range(j+1))
                  for j in range(len(first))]
        require(limits == [v.t + x for x in virtual(first, weights, v.c)], "virtual recurrence")
        ends = []
        for i, r in enumerate(release):
            if mode == "max":
                d = limits[i]
            elif mode == "fifo":
                d = max(r, ends[-1] if i else r) + weights[i] * v.c
                if i == 0 or r > ends[-1]:
                    d += v.t
            elif mode == "unordered":
                # Simulated parallel completion strictly within the declared envelope.
                d = limits[i] if (i+n) % 2 == 0 else r + v.c * weights[i]
            require(d >= r and d <= limits[i], "service condition")
            ends.append(d)
        times.append(ends)
    return [max(t) for t in zip(*times)], any(r != prefix(r) for r in times)


def run():
    traces = cases = reorder = pending_tight = delay_tight = 0
    for network in NETWORKS:
        for mode in ("max", "fifo", "unordered"):
            graph = [Stage(p, c, 0 if mode == "max" else 1 + k % 3)
                     for k, (p, c) in enumerate(network)]
            costs = [(sum(v.t for v in path), sum(v.c for v in path), max(v.c for v in path))
                     for path in enumerate_paths(graph)]
            # Common denominator for all numeric probes in this graph.
            q = 2 * max([1] + [v.c for v in graph])
            for count in range(1, 5):
                for gaps in product((0, 1, 3), repeat=count-1):
                    arrivals = list(accumulate((0, *gaps)))
                    for weights in product((1, 2), repeat=count):
                        size = max(weights)
                        ends, unordered = simulate(graph, arrivals, weights, mode)
                        traces += 1
                        reorder += int(unordered)
                        actual = max(d-a for a, d in zip(arrivals, ends))
                        pending = peak_pending(arrivals, ends, weights)
                        brute = max(sum(w for a, d, w in zip(arrivals, ends, weights)
                                        if a <= t < d) for t in arrivals)
                        require(brute == pending, "pending sweep")
                        for num in (0, 1, 2):
                            # Compute bursts as integer work multiples of 1/q, keeping tick units.
                            sigma = max(q * sum(weights[i:j+1]) - num * (arrivals[j]-arrivals[i])
                                        for j in range(count) for i in range(j+1))
                            scaled = [q*w for w in weights]
                            require(required_burst(arrivals, scaled, num) == sigma,
                                    "closed-index burst recurrence")
                            # Convert to the original work units for the independent DAG routine.
                            burst = F(sigma, q)
                            rate = F(num, q)
                            got = bounds(graph, size, burst, rate)
                            E = max(t + size * s for t, s, c in costs)
                            D = max(q*(t + size * s) + (sigma - q*size)*c for t, s, c in costs)
                            B = sigma + num*E
                            require(got == Bounds(F(D, q), F(B, q), E), "DAG vs path enumeration")
                            require(q * actual <= D and q * pending <= B, "conditional bound")
                            delay_tight += int(q * actual == D)
                            pending_tight += int(q * pending == B)
                            cases += 1
    require(traces == 11*3*(2+12+72+432) and cases == traces*3 and reorder > 0,
            "finite coverage")
    return dict(networks=len(NETWORKS), traces=traces, traces_with_reordering=reorder,
                envelope_checks=cases, delay_equal=delay_tight, pending_equal=pending_tight)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
