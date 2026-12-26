"""Deterministic sensitivity analysis on fixed native service observations."""
from itertools import product
from statistics import median
from replay import check


def timeline(service, p, w, lengths=None, budget=None):
    """One source, one FIFO link, one ordered receiver, p each way."""
    check(service and type(p) is int and p >= 0 and type(w) is int and w >= 1, "parameters")
    if lengths is None:
        check(budget is None, "missing lengths")
        lengths, budget = [1]*len(service), w
    check(len(lengths) == len(service) and all(type(b) is int and b>0 for b in lengths)
          and type(budget) is int and budget >= max(lengths), "packet budget")
    prior_s = prior_x = prior_r = 0
    oldest = charged = 0
    rows = []
    for i, (s, x, r) in enumerate(service):
        check(all(type(t) is int and t >= 0 for t in (s, x, r)), "service")
        charged += lengths[i]
        while charged > budget or i-oldest >= w:
            charged -= lengths[oldest]
            oldest += 1
        start = max(prior_s, rows[oldest-1][-1]+p if oldest else 0)
        source = start+s
        transmitted = max(source, prior_x)+x
        received = transmitted+p
        admitted = max(received, prior_r)
        observed = admitted+r
        rows.append((start, source, transmitted, received, admitted, observed))
        prior_s, prior_x, prior_r = source, transmitted, observed
    return rows


def fixed(n, s, x, r, p, w):
    """Exact last completion for identical packets and constant service."""
    check(n >= 1 and w >= 1 and min(s, x, r, p) >= 0, "fixed case")
    longest = max(s, x, r)
    cycle = s+x+r+2*p
    return s+x+r+p+(n-1)*longest + ((n-1)//w)*max(0, cycle-w*longest)


def grid():
    checked = 0
    for n, s, x, r, p, w in product(range(1, 10), range(4), range(4),
                                    range(4), range(4), range(1, 6)):
        check(timeline([(s, x, r)]*n, p, w)[-1][-1] == fixed(n,s,x,r,p,w), "constant case")
        checked += 1
    return checked


def byte_frontier(service, lengths, p, best):
    """Least whole-byte allowance giving at least 99% of the unrestricted model rate."""
    choices = sorted({sum(lengths[j:k]) for j in range(len(lengths))
                      for k in range(j+1,len(lengths)+1)})
    for cap in choices:
        if cap >= max(lengths):
            time = timeline(service, p, len(lengths), lengths, cap)[-1][-1]
            if 99*time <= 100*best:
                return cap
    raise ArithmeticError("full history must fit")


def sensitivity(traces, sizes):
    """Hypothetical payload links. No network parameters have been estimated."""
    results = {}
    for mbps, ms in [(0, 0), (1, 20), (10, 20), (100, 20), (100, 100)]:
        p = ms*1_000_000
        link = [(b*8000+mbps-1)//mbps if mbps else 0 for b in sizes]
        runs = []
        for trace in traces:
            service = [(a[2]-a[0], tx, a[7]-a[3]) for a,tx in zip(trace, link)]
            elapsed = [timeline(service, p, w)[-1][-1] for w in range(1, 17)]
            check(elapsed == sorted(elapsed, reverse=True), "window monotonicity")
            near = next(w for w,t in enumerate(elapsed, 1) if 99*t <= 100*elapsed[-1])
            fewest = byte_frontier(service, sizes, p, elapsed[-1])
            check(fewest <= near*max(sizes), "uniform reservation sufficient")
            runs.append(dict(w99=near, b99=fewest, times=elapsed))
        key = f"{mbps}Mbps-{ms}ms" if mbps else "no-link-cost"
        results[key] = {
            "total_serialization_ns": sum(link),
            "median_time_ns": {str(w): median(x["times"][w-1] for x in runs)
                               for w in (1,2,4,16)},
            "median_paired_ratio": {str(w): round(median(
                x["times"][0]/x["times"][w-1] for x in runs), 5) for w in (2,4,16)},
            "bytes_for_99pct_of_model_rate": [x["b99"] for x in runs],
            "windows_for_99pct_of_model_rate": [x["w99"] for x in runs]}
    return results
