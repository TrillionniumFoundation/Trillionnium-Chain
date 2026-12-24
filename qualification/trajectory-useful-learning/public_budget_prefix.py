"""Supplementary fixed-tariff bound, separate from the preregistered fixed-length diagnostics."""
from fractions import Fraction as F
from itertools import accumulate
from math import sqrt

from public_budget_sample import CAPS, LENGTHS, LOG_BOUND, METHODS
from public_group import check


def guaranteed(n, charges):
    """Worst total of the most expensive reachable masks bounds every ordering of this length."""
    check(n in (6,24) and len(charges) == 2 and all(len(layer) == 4096 for layer in charges),
          "incomplete tariffs")
    possible = range(4096) if n == 24 else tuple(65*i for i in range(64))
    tariffs = [layer[m] for layer in charges for m in possible]
    check(all(type(t) is int and t > 0 for t in tariffs), "bad tariff")
    prefix = list(accumulate(sorted(tariffs,reverse=True), initial=0))
    result = {}
    for method in METHODS:
        batch = 1 if method == METHODS[0] else 2
        records = []
        for cap,seconds in CAPS:
            m = 0
            for k in range(1,LENGTHS[-1]//batch+1):
                possible_count = min(len(tariffs), 4+k*batch*n*(2 if n == 6 else 1))
                if possible_count > cap or prefix[possible_count] > seconds*10**9:
                    break
                m = k
            records.append(dict(evaluation_limit=cap, cpu_seconds_limit=seconds,
                                guaranteed_independent_units=m,
                                illustrative_radius_ppm=round(1e6*sqrt(float(2*LOG_BOUND/m)),6) if m else None))
        result[method] = records
    return result


def prefix_mean(draws, prices, budget):
    """Small synthetic fixed-tariff replay for exhaustive tests of the stopping argument."""
    seen, total, cost = set(), F(), 0
    for i, draw in enumerate(draws):
        added = 0 if draw in seen else prices[draw]
        if cost+added > budget:
            return total/i if i else None
        seen.add(draw)
        cost += added
        total += draw
    return total/len(draws)


def visibility(width, length, method):
    """Exact probability of seeing each given k-mask in the regional order of a path."""
    from math import comb
    check(type(width) is int and 1 <= width <= 12 and type(length) is int and 0 < length <= 128,
          "path coverage shape")
    batch = 1 if method == "independent" else 2
    check(method in METHODS and not length % batch, "incomplete pair")
    return tuple(F(1) if k in (0,width) else 1-(1-F(batch,comb(width,k)))**(length//batch)
                 for k in range(width+1))


def expected_work(n, charges):
    """Conditional expectation for a fixed price per mask, no CPU-dependent truncation."""
    check(n in (6,24), "owner count")
    width = n if n == 6 else 12
    totals, counts = [0]*(width+1),[0]*(width+1)
    for k in range(1<<width):
        mask = k*65 if n == 6 else k
        totals[k.bit_count()] += sum(layer[mask] for layer in charges)
        counts[k.bit_count()] += 2
    result = {}
    for method in METHODS:
        result[method] = {}
        for length in LENGTHS:
            weights = visibility(width,length,method)
            result[method][str(length)] = dict(
                expected_masks=round(float(sum(p*x for p,x in zip(weights,counts,strict=True))),6),
                expected_cpu_ns=round(sum(p*x for p,x in zip(weights,totals,strict=True))))
    return result
