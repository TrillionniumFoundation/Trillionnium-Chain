"""Two-owner service value under two observationally identical teaching rules."""
from fractions import Fraction as F
import json
import sys

from sdk_verify import PIN, check, read, verify

CASES = {"same": ("forward", "forward"), "opposite": ("forward", "reverse"),
         "complement": ("left", "right")}
FEES = (F(0), F(1, 10), F(1, 4))


def sub(a, b):
    return tuple(x-y for x, y in zip(a, b, strict=True))


def net(row, c):
    return row[0]-c*row[1]


def region(gaps):
    """Intersection of strict half-lines a-bc>0 for a nonnegative query fee c."""
    lower, upper = None, None
    for a, b in gaps:
        if b > 0:
            upper = F(a, b) if upper is None else min(upper, F(a, b))
        elif b < 0:
            lower = F(a, b) if lower is None else max(lower, F(a, b))
        elif a <= 0:
            return None
    zero_ok = lower is None or lower < 0
    start = F(0) if zero_ok else lower
    if upper is not None and upper <= start:
        return None
    return [str(start), zero_ok, str(upper) if upper is not None else None]


def compare(gaps):
    return dict(lines=gaps, positive=region(gaps),
                gaps=[str(min(net(g, fee) for g in gaps)) for fee in FEES])


def attribution(a, b, pair):
    """Raw Deltas from no service. Unit of price is one completed task."""
    points = []
    for c in FEES:
        first = [net(a, c), net(b, c)]
        total = net(pair, c)
        last = [total-first[1], total-first[0]]
        average = [(v+w)/2 for v, w in zip(first, last)]
        check(sum(average) == total)
        points.append(dict(fee=str(c), first=list(map(str, first)), last=list(map(str, last)),
                           average=list(map(str, average)), total=str(total)))
    return points


def service(row, world):
    return row[world], row[2]


def evaluate(data):
    score = verify(data)
    zero = (0, 0)
    games = {}
    for pair, owners in CASES.items():
        for method in ("bag", "first", "unique", "union"):
            trends, ceilings = [], {}
            for w in range(2):
                a, b, both = [service(score[key][method], w) for key in (*owners, pair)]
                trends.append(attribution(a, b, both))
                alternatives = {"stop": [zero], "keep_one": [zero, a, b],
                                "table": [zero, service(score[pair]["union"], w)],
                                "interface": [zero, service(score[pair]["manual"], w)]}
                for k, opts in alternatives.items():
                    ceilings.setdefault(k, []).append([sub(both, v) for v in opts])
            games[pair+"/"+method] = dict(attribution=trends, outside={
                k: [compare(x), compare(y), compare(x+y)] for k, (x, y) in ceilings.items()})
    return dict(source=PIN, sdk_paths=600, only_fixture=True, eligible=False, payout=False,
                totals=score, games=games)


if __name__ == "__main__":
    print(json.dumps(evaluate(read(sys.argv[1])), separators=(",", ":"), sort_keys=True))
