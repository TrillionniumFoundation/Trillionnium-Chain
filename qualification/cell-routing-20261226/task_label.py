"""Exact common label experiment. Each message is a nonempty subset of the seven panels."""
from functools import cache
from itertools import product
import json

from payout_floor import BITS,STATES,prepare,pinned,need


def parts(mask):
    # The block of the least remaining item determines the first message.
    if mask==0:
        yield ()
        return
    least = mask&-mask
    m = mask
    while m:
        if least&m:
            for rest in parts(mask^m):
                yield (m,)+rest
        m = (m-1)&mask


GROUPS = sorted(parts(127),key=lambda x:(len(x),x))
KEYS = ((0,),(1,),(0,1))


@cache
def candidates(e,strict):
    _,x,V,rows,_ = prepare(e)
    tables = list(pinned("sunk_offer.json")["gross"].values())
    menus = []
    for d,row in enumerate(rows):
        exact = []
        for j,table in enumerate(tables):
            exact.append({r.g for r in row if r.scores[j]==V[d][j] and
                          (not strict or all(b==m or table[i][str(m)]>
                          (1+e)*(m^b).bit_count() for i,(b,m) in enumerate(zip(BITS,r.g,strict=True))))})
        menu = {}
        for mask in range(1,128):
            ids = [i for i in range(7) if mask>>i&1]
            common = set.intersection(*(exact[j] for j in ids))
            if not common:
                continue
            decoder = {}
            if all(decoder.setdefault(V[d][j],x[d][j])==x[d][j] for j in ids):
                menu[mask] = [min(common),sorted(decoder.items())]
        menus.append(menu)
    return menus


def solve(fees,strict,late):
    sets = {e:candidates(e,strict) for e in fees}
    feasible = [set.intersection(*(set(r[d]) for r in sets.values())) for d in STATES]
    def pick(s):
        legal = [p for p in GROUPS if s.issuperset(p)]
        need(legal)
        return legal[0],[sum(len(p)==k for p in legal) for k in range(1,8)]
    if late:
        rows = [pick(s) for s in feasible]
    else:
        rows = [pick(set.intersection(*feasible))]*16
    count = max(len(p) for p,_ in rows)
    plans = [[[sets[e][d][m] for m in p] for d,(p,_) in enumerate(rows)] for e in fees]
    return dict(fees=[e+1 for e in fees],strict=strict,late=late,messages=count,
                bits=(count-1).bit_length(),groups=[p for p,_ in rows],
                counts=[n for _,n in rows],plans=plans)


def result():
    need(len(set(GROUPS))==len(GROUPS)==877)
    return dict(version=1,active=False,order=list(pinned("sunk_offer.json")["gross"]),
                records=[solve(*args) for args in product(KEYS,(False,True),(False,True))])


if __name__=="__main__":
    print(json.dumps(result(),sort_keys=True,separators=(",",":")))
