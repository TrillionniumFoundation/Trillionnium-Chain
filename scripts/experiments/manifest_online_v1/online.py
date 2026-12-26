"""Select layouts at release boundaries using completed opportunities only."""
from fractions import Fraction
import json
from pathlib import Path
import sys

from build import BASE, FIT, pinned
from cpu import HORIZON, PANELS, READERS, SIZES, STEPS, TRIALS, agree, evaluate, intervals, require

SPANS = intervals()
INDEX = {pair: j for j, pair in enumerate(SPANS)}
PAYLOAD = [sum(SIZES[a:b]) for a,b in SPANS]
INFLOW = [[(a, k) for k, (a, j) in enumerate(SPANS) if j == b] for b in range(49)]
FROZEN = json.loads(pinned(BASE / "certificates.json", FIT))["plans"]
EXPERTS = ("fit", "six", "three", "lag1", "lag2", "mean8")
METHODS = (*EXPERTS, "leader", "past")


def shortest(cost):
    value = [0]
    prev = [-1]
    for b in range(1, 49):
        x, a = min((value[i] + cost[k], i) for i, k in INFLOW[b])
        value.append(x)
        prev.append(a)
    b = 48
    back = []
    while b:
        back.append(INDEX[prev[b], b])
        b = prev[b]
    return value[-1], tuple(reversed(back))


def layout(name):
    ends = FROZEN[name]
    require(ends[-1] == 48, "coverage")
    return tuple(INDEX[a,b] for a,b in zip([0] + ends[:-1], ends, strict=True))


def fee(cost, path):
    return sum(cost[i] for i in path)


def diff(one, two):
    return [a-b for a,b in zip(one, two, strict=True)]


def bounds(delta):
    return -shortest([-x for x in delta])[0] - shortest(delta)[0]


def table(counts, n, d):
    require(len(counts) == len(SPANS), "counter coverage")
    result = []
    for (read, pub, miss), size in zip(counts, PAYLOAD, strict=True):
        require(all(type(v) is int for v in (read, pub, miss)), "integer counters")
        require(1 <= pub <= STEPS and 0 <= miss <= min(n*pub, read) and read <= n*STEPS, "bounds")
        result.append((7257*read + 10597*pub)*d + (358+size)*miss)
    return result


def selection(i, history, best, sums, d, paid):
    """Return a complete decision before any access to the next row."""
    require(i == len(history) == len(best), "history")
    fit = layout(f"d{d}")
    paths = dict(fit=fit, six=layout("fixed6"), three=layout("fixed3"),
                 lag1=best[-1] if i else fit, lag2=best[-2] if i >= 2 else fit,
                 mean8=shortest(list(map(sum, zip(*history[-8:], strict=True))))[1] if i else fit)
    winner = min(EXPERTS, key=paid.get)
    paths["leader"] = paths[winner]
    paths["past"] = shortest(sums)[1] if i else fit
    return paths, winner


def trial(costs, d):
    history = []
    best = []
    sums = [0]*len(SPANS)
    paid = dict.fromkeys(METHODS, 0)
    changes = dict.fromkeys(METHODS, 0)
    leaders = dict.fromkeys(EXPERTS, 0)
    previous = {}
    dynamic = stability = drift = start_gap = 0
    # The scorer alone has access to the current row and future rows.
    for t in range(len(costs)):
        paths, winner = selection(t, history, best, sums, d, paid)
        leaders[winner] += 1
        cost = costs[t]
        price = {k: fee(cost, p) for k,p in paths.items()}
        least, optimum = shortest(cost)
        require(0 < least <= min(price.values()) and fee(cost, optimum) == least, "minimum")
        dynamic += least
        for k, v in price.items():
            paid[k] += v
            changes[k] += int(t > 0 and paths[k] != previous[k])
        following = min(EXPERTS, key=paid.get)
        stability += price[winner] - price[following]
        require(paid["leader"] - min(paid[k] for k in EXPERTS) <= stability, "leader bound")
        if history:
            delta = diff(cost, history[-1])
            gap = bounds(delta)
            require(price["lag1"] - least <= gap, "drift bound")
            drift += gap
        else:
            start_gap = price["lag1"] - least
        previous = paths
        sums = [a+b for a,b in zip(sums, cost, strict=True)]
        history.append(cost)
        best.append(optimum)
    fixed, cuts = shortest(sums)
    require(dynamic <= fixed == fee(sums, cuts) <= min(paid[k] for k in EXPERTS[:3]), "fixed")
    require(paid["lag1"]-dynamic <= start_gap+drift, "total drift")
    return dict(dynamic=dynamic, fixed=fixed, paid=paid, changes=changes, leaders=leaders,
                stability=stability, lag_bound=start_gap+drift, lead=fixed-paid["leader"])


def score(tables):
    results = []
    require(tables.shape == (len(TRIALS)*len(PANELS), HORIZON, 3, len(SPANS), 3), "table shape")
    for i, seed in enumerate(TRIALS):
        for j, panel in enumerate(PANELS):
            c = tables[i*len(PANELS)+j]
            require((c[:,:, :,1] == c[:, :1, :,1]).all(), "publication count")
            require((c[:,1:] >= c[:,:-1]).all(), "reader subsets")
            for u, n in enumerate(READERS):
                raw = c[:, u].tolist()
                for d in (1,4):
                    obs = trial([table(r,n,d) for r in raw], d)
                    results.append(dict(seed=seed, panel=panel, readers=n, directories=d, **obs))
    return results


def report(rows):
    for panel in PANELS:
        selected = [r for r in rows if r["panel"] == panel]
        require(len(selected) == 18, "panel size")
        good = [r for r in selected if r["lead"] > 0]
        worst = {k:max(Fraction(r["paid"][k], r["dynamic"]) - 1 for r in selected) for k in METHODS}
        margins = [Fraction(r["lead"], r["changes"]["leader"]) for r in good]
        print(panel, len(good), "/", len(selected), "strict wins against hindsight fixed")
        print("worst excess (%)", {k: round(100*float(x), 4) for k, x in worst.items()})
        print("min margin among wins (bytes/change)", min(margins, default=None))


if __name__ == "__main__":
    require(len(sys.argv) == 2, "GPU observation path required")
    data, windows = evaluate()
    agree(sys.argv[1], data)
    results = score(windows)
    report(results)
    require(results == json.loads(Path(__file__).with_name("scores.json").read_bytes()), "scores")
