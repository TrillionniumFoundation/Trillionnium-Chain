"""Four independent senders. Exact covering certificates for participating coalitions."""
from functools import cache
from itertools import combinations,product
from fractions import Fraction as F
from coalition_data import guard

B = (1,2,4,8)
FIXED = (1,1,1,3)


def members(m):
    return [i for i,b in enumerate(B) if b&m]


def total(v,m):
    return sum(v[i] for i in members(m))


@cache
def graphs():
    # An element at position j is the recipient of j's offer. Retention means idle.
    result = []
    for destinations in product(range(4),repeat=4):
        masks = list(B)
        for j,d in enumerate(destinations):
            masks[d] |= B[j]
        if all(m.bit_count()<=3 for m in masks):
            result.append(tuple(masks))
    guard(len(result)==len(set(result))==240,"quota graphs")
    return sorted(result)


def offers(g):
    return sum(m^b for m,b in zip(g,B,strict=True))


def values(rows,component=None):
    result = []
    for b,r in zip(B,rows,strict=True):
        f = lambda m:r[m] if component is None else r[m][component]
        delta = {k:2*(f(k)-f(b))-(k^b).bit_count() for k in r if k.bit_count()<=3}
        guard(len(delta)==7 and delta[b]==0 and all(k&b for k in delta),"access")
        result.append(delta)
    return result


def demand(val,prices):
    guard(len(prices)==4 and min(prices)>=0,"prices")
    req,top = [],[]
    for row,b in zip(val,B,strict=True):
        net = {k:v-total(prices,k^b) for k,v in row.items()}
        high = max(net.values())
        req.append(sorted(m for m in net if net[m]==high))
        top.append(high)
    return req,top


def clearing(val,p):
    req,u = demand(val,p)
    out = [g for g in graphs() if all(a in r for a,r in zip(g,req,strict=True))
           and total(p,15^offers(g))==0]
    return req,u,out


def auction(val):
    # Ask all maximal bundles, try to match them, then raise overloaded first choices.
    p = [0]*4
    log = []
    while True:
        req,_,ok = clearing(val,p)
        items = [r[0]^b for r,b in zip(req,B,strict=True)]
        load = [sum(int(bool(i&b)) for i in items) for b in B]
        log.append([list(p),req,load])
        if ok or max(load)<=1:
            return dict(rounds=log,clears=ok)
        for j,n in enumerate(load):
            if n>1:
                p[j] += 1
        guard(max(p)<=1+max(max(r.values()) for r in val),"price cap")


def score(val,g):
    return sum(r[m] for r,m in zip(val,g,strict=True))


def market(val):
    allg = graphs()
    point = {g:score(val,g) for g in allg}
    opt = max(point.values())
    return opt,[g for g in allg if point[g]==opt],[
        max(v for g,v in point.items() if not offers(g)&b) for b in B]


def worth(val):
    out = [0]*16
    for s in range(1,16):
        alone = [g for g in graphs() if offers(g)&s==offers(g)
                 and all((b&s) or m==b for m,b in zip(g,B,strict=True))]
        out[s] = max(score(val,g) for g in alone)
    return out


def solve(a,b):
    x = [[F(t) for t in r]+[F(v)] for r,v in zip(a,b,strict=True)]
    n = len(x)
    for j in range(n):
        pivot = next((i for i in range(j,n) if x[i][j]),None)
        if pivot is None:
            return None
        x[pivot],x[j] = x[j],x[pivot]
        d = x[j][j]
        x[j] = [t/d for t in x[j]]
        for i in range(n):
            if j!=i and x[i][j]:
                f = x[i][j]
                x[i] = [a-f*b for a,b in zip(x[i],x[j],strict=True)]
    return [r[-1] for r in x]


@cache
def vertices():
    # Each basis solves four tight coalition equations and A^T z = 1.
    cases = []
    for keys in combinations(range(1,16),4):
        a = [[int(bool(b&m)) for b in B] for m in keys]
        z = solve(list(zip(*a)),[1]*4)
        if z is not None and min(z)>=0:
            cases.append((keys,a,z))
    return cases


def certificate(w):
    guard(len(w)==16 and w[0]==0 and min(w)>=0,"table")
    for keys,a,z in vertices():
        x = solve(a,[w[m] for m in keys])
        if not all(total(x,m)>=w[m] for m in range(1,16)):
            continue
        guard(all(sum(v for m,v in zip(keys,z,strict=True) if m&b)==1 for b in B),"balanced")
        guard(sum(x)==sum(w[m]*v for m,v in zip(keys,z,strict=True)),"duality")
        return dict(amount=str(sum(x)),payout=list(map(str,x)),active=keys,dual=list(map(str,z)))
    raise ArithmeticError("no certificate")


def assess(val,g,w,price=FIXED):
    req,top = demand(val,price)
    buy = [r[k]-total(price,k^b) for k,r,b in zip(g,val,B,strict=True)]
    paid = [t+int(bool(offers(g)&b))*p for t,b,p in zip(buy,B,price,strict=True)]
    regret = [a-b for a,b in zip(top,buy,strict=True)]
    blocks = [w[m]-total(paid,m) for m in range(16)]
    guard(sum(paid)==score(val,g) and min(regret)>=0,"balance")
    return dict(graph=g,net=sum(paid),buyers=buy,owners=paid,regret=regret,
                excess=max(blocks),worst=blocks.index(max(blocks)),blocking=sum(t>0 for t in blocks),
                passed=min(paid)>=0 and max(regret)==max(blocks)==0)


def evaluate(scores):
    v = values(scores["dev"])
    high,best,drop = market(v)
    req,u,settled = clearing(v,FIXED)
    guard(best==settled and high==sum(u)+sum(FIXED),"development support")
    w = worth(v)
    result = dict(optimum=high,without=drop,prices=FIXED,demands=req,surplus=u,auction=auction(v),
                  worth=w,certificate=certificate(w),best=[assess(v,g,w) for g in best])
    panels = {}
    for k,rows in scores.items():
        if k=="dev":
            continue
        tests = {}
        for j,name in enumerate(("seen","new")):
            v = values(rows,j)
            high,opts,remove = market(v)
            w = worth(v)
            guard(w[15]==high,"pool")
            check = [assess(v,g,w) for g in best]
            c = certificate(w)
            tests[name] = dict(optimum=high,without=remove,attaining=len(opts),worth=w,required=c,
                               gap=str(F(c["amount"])-check[0]["net"]),cases=check)
        panels[k] = tests
    return dict(development=result,tests=panels)
