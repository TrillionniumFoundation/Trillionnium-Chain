"""Two local decisions, with fixed group order and untouched transaction bytes."""
from itertools import accumulate


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sizes(groups):
    """Cumulative resources of a complete prefix."""
    check(len(groups) >= 1, "empty prefix")
    for r, b in groups:
        check(type(r) is int and type(b) is int and min(r, b) >= 1, "invalid demand")
    return [(0, 0)] + list(accumulate(groups, lambda a, b: (a[0]+b[0], a[1]+b[1])))


def send(groups, ready, requests, peak):
    """Contiguous groups available to one authorized sender before each block."""
    table = sizes(groups)
    check(type(requests) is int and requests >= 1, "positive request limit")
    check(all(type(x) is int and x >= 0 for x in peak) and len(peak) == 2, "invalid peak")
    k = last = 0
    result = []
    for permitted in ready:
        check(type(permitted) is int and last <= permitted <= len(groups), "readiness")
        stop = min(permitted, k+requests)
        start = table[k]
        while k < stop and all(table[k+1][i]-start[i] <= peak[i] for i in (0, 1)):
            k += 1
        result.append(k)
        last = permitted
    return result


def serve(groups, admitted, hard, released, width, limit):
    """Earliest feasible ordered prefix with cumulative and rolling limits.

    Vectors count records and raw bytes. hard is a nontransferable upper
    bound at each height. released is the fresh, transferable allowance.
    Output entries give total groups, the usable local cap and actual usage.
    """
    table = sizes(groups)
    check(len(hard) == len(released) == len(admitted) > 0, "horizon")
    check(type(width) is int and width >= 1, "positive rolling width")
    for cap in (*hard, *released, limit):
        check(len(cap) == 2 and all(type(x) is int and x >= 0 for x in cap), "invalid budget")
    k = last = 0
    history = [(0, 0)]
    budget = (0, 0)
    output = []
    for t, (available, peak, income) in enumerate(zip(admitted, hard, released), 1):
        check(type(available) is int and last <= available <= len(groups), "admissions")
        budget = tuple(budget[i] + income[i] for i in (0, 1))
        past, prev = history[max(0, t-width)], history[-1]
        ceiling = tuple(min(prev[i]+peak[i], budget[i], past[i]+limit[i]) for i in (0, 1))
        cap = tuple(ceiling[i]-prev[i] for i in (0, 1))
        while k < available and all(table[k+1][i] <= ceiling[i] for i in (0, 1)):
            k += 1
        history.append(table[k])
        used = tuple(table[k][i]-prev[i] for i in (0, 1))
        output.append((k, cap, used))
        last = available
    return output


def fixture(label, groups=(2, 3, 1, 2), horizon=10):
    """Development scenarios. Each input group represents a separate submission."""
    check(label in ("one", "fill", "hard", "carry", "flat"), "unknown scenario")
    demands = [(r, 199*r) for r in groups]
    all_ready = [len(groups)]*horizon
    sent = (send(demands, all_ready, 1 if label == "one" else 2, (3, 597))
            if label in ("one", "fill") else all_ready)
    released = [(4, 796 if h % 2 else 398) for h in range(1, horizon+1)]
    hard = {"hard": released, "carry": [(4, 796)]*horizon}.get(label, [(4, 597)]*horizon)
    packed = serve(demands, sent, hard, released, 2, (8, 1194))
    return sent, packed


def dominates(left, right):
    """Per-cutoff non-regression in the same retained transaction order."""
    check(len(left) == len(right), "different horizons")
    return all(a >= b for a, b in zip(left, right))
