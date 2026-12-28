"""Offline two-phase transfer costing for a verified layout. Standard library only."""
import argparse
import json
import sys
from dataclasses import dataclass
from fractions import Fraction

LEAF = 16384


def require(ok, message):
    if not ok:
        raise ValueError(message)


@dataclass(frozen=True)
class Plan:
    upfront: int = 0
    requests: int = 0
    extra: int = 0
    more: int = 0
    map_now: bool = False
    map_later: bool = False
    actions: tuple = ()

    def __add__(self, other):
        return Plan(self.upfront + other.upfront, self.requests + other.requests,
                    self.extra + other.extra, self.more + other.more,
                    self.map_now or other.map_now, self.map_later or other.map_later,
                    self.actions + other.actions)

    def endpoints(self, fee):
        a = self.upfront + fee * self.requests
        return a, a + self.extra + fee * self.more

    def cost(self, fee, p):
        a, b = self.endpoints(fee)
        return a + p * (b - a)

    def report(self):
        return dict(now=[self.upfront, self.requests], add=[self.extra, self.more],
                    actions=list(self.actions))


def layout(data):
    """Expand file lengths into pieces. Normalize overlapping ranges to leaf sets."""
    width, sizes = data["width"], data["sizes"]
    require(type(width) is int and LEAF <= width <= 4 << 20 and not width & (width - 1),
            "power-of-two storage width")
    require(sizes and all(type(n) is int and n > 0 for n in sizes), "positive file lengths")
    cached = data.get("maps_cached", False)
    require(type(cached) is bool, "mapping state")
    pieces = {}
    for f, length in enumerate(sizes):
        count = (length + LEAF - 1) // LEAF
        proof = 109 + 32 * (count - 1).bit_length()
        for i, start in enumerate(range(0, length, width)):
            pieces[f, i] = (min(length - start, width), proof, set(), set())
    for f, a, b in data["ranges"]:
        require(all(type(x) is int for x in (f, a, b)) and
                0 <= f < len(sizes) and 0 <= a < b <= sizes[f], "half-open range")
        for leaf in range(a // LEAF, (b - 1) // LEAF + 1):
            piece, offset = divmod(leaf, width // LEAF)
            pieces[f, piece][2].add(offset)
    complete = {tuple(k) for k in data.get("complete", [])}
    require(complete <= pieces.keys(), "complete piece indices")
    for f, i, leaf in data.get("held", []):
        require(cached and (f, i) in pieces and (f, i) not in complete and
                type(leaf) is int and 0 <= leaf * LEAF < pieces[f, i][0], "held leaf")
        pieces[f, i][3].add(leaf)
    return pieces, complete, 0 if cached else 84 * len(sizes) + 32 * len(pieces)


def options(size, proof, wanted, held, retain):
    missing = set(range((size + LEAF - 1) // LEAF)) - held
    if not missing:
        yield Plan(actions=("assemble",))
        return

    def cost(indices):
        return sum(min(LEAF, size - i * LEAF) + proof for i in indices)

    now = wanted - held
    # Complete an expiring piece before losing previously paid leaves.
    if held and not retain and now != missing:
        yield Plan(cost(missing), len(missing), map_now=True, actions=("complete-early",))
    if not now:
        yield Plan(extra=size, more=1, actions=("later-block",))
        if retain:
            yield Plan(extra=cost(missing), more=len(missing),
                       map_later=True, actions=("later-leaves",))
        return
    yield Plan(size, 1, actions=("block",))
    rest = missing - now
    if not rest:
        yield Plan(cost(now), len(now), map_now=True, actions=("leaves-all",))
        return
    if retain:
        yield Plan(cost(now), len(now), cost(rest), len(rest), True, True, ("leaves-rest",))
    yield Plan(cost(now), len(now), size, 1, True, False, ("leaves-block",))


def prune(plans, fee, partial):
    # Only compare partial schedules with identical future mapping charges.
    groups = {}
    for plan in plans:
        key = (plan.map_now, plan.map_later) if partial else ()
        groups.setdefault(key, []).append(plan)
    for group in groups.values():
        minimum = None
        for plan in sorted(group, key=lambda s: (s.endpoints(fee), s.upfront,
                                                 s.requests, s.extra, s.actions)):
            end = plan.endpoints(fee)[1]
            if minimum is None or end < minimum:
                yield plan
                minimum = end


def frontier(data, fee=0, retain=True):
    require(type(fee) is int and fee >= 0, "nonnegative request fee")
    pieces, complete, mapping = layout(data)
    plans = [Plan()]
    for key, args in pieces.items():
        choices = ((Plan(actions=("hit",)),) if key in complete
                   else tuple(options(*args, retain)))
        plans = list(prune((p + c for p in plans for c in choices), fee, True))

    def settle(p):
        if mapping and p.map_now:
            return p + Plan(mapping, 1)
        if mapping and p.map_later:
            return p + Plan(extra=mapping, more=1)
        return p

    return list(pieces), list(prune(map(settle, plans), fee, False))


def bands(plans, fee):
    """Lower envelope ordered by increasing initial and decreasing final cost."""
    hull = []
    for plan in plans:
        a, b = plan.endpoints(fee)
        while hull:
            u, v = hull[-1][1].endpoints(fee)
            cross = Fraction(a - u, (v - u) - (b - a))
            if cross > hull[-1][0]:
                break
            hull.pop()
        hull.append((cross if hull else Fraction(0), plan))
    for i, (start, plan) in enumerate(hull):
        stop = hull[i + 1][0] if i + 1 < len(hull) else Fraction(1)
        yield start, stop, plan


def select(data, fee=0, probability=None, interval=(0, 1), retain=True):
    order, plans = frontier(data, fee, retain)
    if probability is None:
        lo, hi = map(Fraction, interval)
        require(0 <= lo <= hi <= 1, "probability interval")
        low = min(s.cost(fee, lo) for s in plans)
        high = min(s.cost(fee, hi) for s in plans)

        def score(s):
            return max(s.cost(fee, lo) - low, s.cost(fee, hi) - high)

        objective = "max_regret"
    else:
        p = Fraction(probability)
        require(0 <= p <= 1, "probability")

        def score(s):
            return s.cost(fee, p)

        objective = "expected_cost"
    chosen = min(plans, key=lambda s: (score(s), s.endpoints(fee), s.upfront, s.actions))
    return dict(order=order, selected=chosen.report(), metric=objective, value=str(score(chosen)),
                bands=[[str(a), str(b), s.report()] for a, b, s in bands(plans, fee)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fee", type=int, default=0)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--p", type=Fraction)
    group.add_argument("--interval", nargs=2, type=Fraction, default=(0, 1))
    parser.add_argument("--discard", action="store_true")
    args = parser.parse_args()
    report = select(json.load(sys.stdin), args.fee, args.p, args.interval, not args.discard)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
