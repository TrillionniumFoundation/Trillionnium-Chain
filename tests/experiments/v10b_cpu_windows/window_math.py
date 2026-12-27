"""Sharp bounds for nonnegative discrete increments between fixed cumulative samples."""
from bisect import bisect_left, bisect_right
from itertools import combinations


def check(ok, label):
    if not ok:
        raise ValueError(label)


def ceil(n, d):
    return (n+d-1)//d


def idle_threshold(deficit, n):
    """Least elapsed ns guaranteeing an earned deficit under n idle quarter-rate updates."""
    check(deficit >= 0 and n >= 1, "idle domain")
    return 0 if not deficit else 4*deficit + 3*(n-1)


def peak(values, width=None, period=None):
    if width:
        return max(b-a for a,b in zip(values,values[width:]))
    response = result = 0
    for a,b in zip(values, values[1:]):
        response = max(0,response-period) + b-a
        result = max(result,response)
    return result


def bounds(anchors, *, width=None, period=None):
    """Exact minimum and maximum peak. Check explicit witnesses matching every anchor."""
    at = sorted(anchors)
    n = at[-1]
    check(at[0] == 0 and anchors[0] == 0 and n > 0, "origin")
    check(all(type(i) is int and type(anchors[i]) is int for i in at), "integer time")
    check(all(anchors[a] <= anchors[b] for a,b in zip(at,at[1:])), "cumulative")
    check((width is None) != (period is None), "choose one objective")
    if width is not None:
        check(1 <= width <= n, "width")
        def necessary(size, delta):
            return ceil(delta, ceil(size, width))
        def penalty(m, size):
            return m*ceil(size, width) if size > 0 else 0
        candidates = ((i,i+width) for i in range(n-width+1))
    else:
        check(period >= 0, "period")
        def necessary(size, delta):
            return max(ceil(delta,size), delta-(size-1)*period)
        def penalty(m, size):
            return m+(size-1)*min(m,period) if size > 0 else 0
        candidates = combinations(range(n+1),2)
    low, a, b = max((necessary(j-i, anchors[j]-anchors[i]),i,j)
                    for i,j in combinations(at,2))
    witness = [min(anchors[k]+penalty(low,i-k) for k in at) for i in range(n+1)]
    before = [anchors[at[bisect_right(at,i)-1]] for i in range(n+1)]
    after = [anchors[at[bisect_left(at,i)]] for i in range(n+1)]
    high, left, right = max((after[j]-before[i]-(0 if width else (j-i-1)*period),i,j)
                            for i,j in candidates)
    # Realize the highest gain by placing each free jump inside this interval.
    extreme = [before[i] if i <= left else after[i] for i in range(n+1)]
    for expected, series in [(low,witness),(high,extreme)]:
        check(all(series[i] == anchors[i] for i in at), "retain every sample")
        check(all(x <= y for x,y in zip(series,series[1:])), "ordered witness")
        check(peak(series,width,period) == expected, "attained bound")
    return dict(peak=[low,high], forcing=[a,b], attaining=[left,right])


def envelope(anchors, wall=True):
    n = max(anchors)
    sizes = sorted({1,6,16,32,80,128,n})
    result = {str(w):bounds(anchors,width=w) for w in sizes if w<=n}
    if wall:
        p = 10**10
        queue = bounds(anchors,period=p)
        queue["max_wait_next"] = [max(0,t-p) for t in queue["peak"]]
        result["fifo_10s"] = queue
    return result
