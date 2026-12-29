"""Recompute the continuous terminal cost, round once per table entry, then allocate."""
from decimal import Decimal as D, localcontext, ROUND_HALF_EVEN
from functools import lru_cache
import json

from schedule import allocate

SCALE = 10**27


@lru_cache(maxsize=None)
def terminal(h, k):
    a = D(51)/160
    return (D(55)/144)**2 / 4 * ((-a*k/h).exp() - (-a/4).exp())**2


def observation():
    with localcontext() as ctx:
        ctx.prec = 60
        ctx.rounding = ROUND_HALF_EVEN
        terminal.cache_clear()
        a, k = D(51)/160, D(55)/144
        z = (-a/4).exp()
        critical = k*k*a*(1-z)/2
        curvature = k*k*a*a*(2-z)/2
        deps = tuple(frozenset((0, i)) for i in (1, 2, 3, 4))
        sizes = {0: 8, 1: 2, 2: 3, 3: 5, 4: 8}
        points = []
        for i in range(401):
            p = critical*i/400
            u = (z + (z*z+8*p/(k*k*a)).sqrt())/2
            q = -u.ln()/a
            opt = k*k*(u-z)**2+4*p*q
            points.append((p, opt))
        summary = []
        for h in (1, 2, 3, 4, 5, 8, 16, 32, 64, 128):
            upper = 2*curvature/h**2 + D(4)/SCALE
            largest, idle, all_four = D(0), 0, 0
            for i, (p, opt) in enumerate(points):
                row = [round((terminal(h, j)+p*j/h)*SCALE) for j in range(h+1)]
                chosen = allocate([row]*4, deps, sizes, sum(sizes.values()))
                cost = sum(terminal(h, j)+p*j/h for j in chosen.slots)
                assert abs(cost-D(chosen.cost)/SCALE) <= D(2)/SCALE + D('1e-55')
                gap = cost-opt
                assert -D('1e-55') <= gap <= upper
                largest = max(largest, gap)
                if i == 0:
                    free = chosen.slots
                    if h % 4 == 0:
                        assert free == (h//4,)*4
                idle += chosen.spent == 0
                all_four += all(chosen.slots)
            summary.append(dict(h=h, max_gap=str(+largest), bound=str(+upper),
                                free_price=free, all_idle=idle, all_active=all_four))
        examples = []
        h = 16
        p, _ = points[100]
        row = [round((terminal(h,j)+p*j/h)*SCALE) for j in range(h+1)]
        for warmed in ((), (0, 1)):
            table = {key: (0 if key in warmed else value) for key, value in sizes.items()}
            for cap in (0, 10, 13, 18, 26):
                plan = allocate([row]*4, deps, table, cap)
                examples.append(dict(warmed=warmed, cap=cap, **vars(plan)))
        return dict(meaning="conditional service example, no performance or quality claim",
                    units_per_cost=SCALE, price_count=len(points), critical_price=str(critical),
                    horizon_summary=summary, illustrative_chunk_units=sizes, cap_examples=examples)


if __name__ == "__main__":
    print(json.dumps(observation(), sort_keys=True, indent=2))
