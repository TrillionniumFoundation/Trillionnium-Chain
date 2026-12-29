"""Check free task signals using independent buyer menus and integer payoffs."""
from fractions import Fraction
from functools import cache
from itertools import product
import json

from payout_check import ALL, BITS, PANELS, bounds, get, need, subtotal


@cache
def catalog(e):
    menus,w,credits = bounds(e)
    raw = list(get("sunk_offer.json")["gross"].values())
    rate = Fraction(1,2) if e else Fraction(3,5)
    tests = 0
    for d,k in product(ALL,PANELS):
        x = credits[d][k]
        need(all(type(v) is int and v>=0 for v in x) and sum(x)==w[d][k][15])
        for s in range(1,16):
            need(subtotal(x,s)>=w[d][k][s])
            sub = d&s
            while sub:
                r = d^sub
                delta = w[d][k][15]-w[r][k][15]
                need(delta>=0 and subtotal(x,s)-subtotal(credits[r][k],s)>=
                     max(rate*delta,int(delta>0)))
                tests += 1
                sub = (sub-1)&(d&s)
    need(tests==2583)
    return menus,w,credits,raw


@cache
def buyers(e,k,g):
    table = catalog(e)[3][k]
    return tuple(table[i][str(t)]-(e+1)*(t.bit_count()-1)
                 for i,t in enumerate(g) if t!=BITS[i])


@cache
def compatible(e,strict,d):
    # Test dispatch for each graph. Propagate feasible sets to all
    # submasks sharing an unambiguous (label, realized total) decoder.
    menus,w,x,_ = catalog(e)
    out = {}
    for g,(z,_,_) in menus[d].items():
        good = 0
        for j in PANELS:
            v = buyers(e,j,g)
            need(sum(v)==z[j])
            if z[j]==w[d][j][15] and (not strict or min(v,default=1)>0):
                good |= 1<<j
        mask = good
        while mask:
            loader = {}
            if all(loader.setdefault(z[k],x[d][k])==x[d][k] for k in PANELS if mask>>k&1):
                best = out.get(mask)
                if best is None or g<best[0]:
                    out[mask] = (g,loader)
            mask = (mask-1)&good
    return out


def partitions():
    rows = [(1,)]
    for j in range(1,7):
        bit = 1<<j
        rows = [p[:i]+(p[i]|bit,)+p[i+1:] for p in rows for i in range(len(p))]+[
            p+(bit,) for p in rows]
    need(len(rows)==len(set(rows))==877)
    return rows


PARTITIONS = partitions()


def verify_body(allowed,late,counts,groups):
    sets = allowed if late else [set.intersection(*allowed)]*16
    for permitted,stored,part in zip(sets,counts,groups,strict=True):
        legal = [p for p in PARTITIONS if all(m in permitted for m in p)]
        histogram = [sum(len(p)==k for p in legal) for k in range(1,8)]
        need(all(type(k) is int for k in stored+part))
        need(stored==histogram and tuple(part)==min(legal,key=lambda p:(len(p),p)))


def check_plan(groups,policy,e,strict):
    menus,w,x,_ = catalog(e)
    wrong = unknown = gap = peak = bad = buyer_loss = negative = attempts = silent = 0
    realized = decisions = 0
    for d,masks,entries in zip(ALL,groups,policy,strict=True):
        choice = {}
        for m,(graph,pay) in zip(masks,entries,strict=True):
            expected,actual = compatible(e,strict,d)[m]
            g = tuple(graph)
            need(all(type(i) is int for i in graph) and g==expected)
            need(all(type(v) is int and all(type(i) is int for i in y) for v,y in pay))
            need([(v,tuple(y)) for v,y in pay]==sorted(actual.items()))
            for j in PANELS:
                if m>>j&1:
                    choice[j] = m,g,actual
        need(len(choice)==7)
        for j,(m,g,decoder) in choice.items():
            z = menus[d][g][0][j]
            need(decoder[z]==x[d][j] and sum(decoder[z])==z==w[d][j][15])
            realized += z
            decisions += int(g!=BITS)
            for other,(tag,h,book) in choice.items():
                if tag==m:
                    continue
                attempts += 1
                v = menus[d][h][0][j]
                cost = z-v
                need(cost>=0 and sum(buyers(e,j,h))==v)
                bad += int(cost>0)
                negative += int(v<0)
                gap += cost
                peak = max(peak,cost)
                buyer_loss += int(min(buyers(e,j,h),default=0)<0)
                if v not in book:
                    unknown += 1
                elif book[v]!=x[d][j]:
                    wrong += 1
                    silent += int(cost==0)
    return dict(cost=e+1,fulfilled=realized,trades=decisions,wrong_labels=attempts,
                no_decoder=unknown,decoded_wrong=wrong,zero_gap_wrong=silent,
                short=bad,total_gap=gap,max_gap=peak,negative=negative,buyer_loss=buyer_loss,
                promises=448,coalitions=1680,withdrawals=2583)


def audit(data):
    need(data["active"] is False and type(data["version"]) is int and data["version"]==1)
    need(data["order"]==list(get("sunk_offer.json")["gross"]))
    reports = []
    cases = product(((1,),(2,),(1,2)),(False,True),(False,True))
    for (fees,strict,late),item in zip(cases,data["records"],strict=True):
        need(all(type(v) is int for v in item["fees"]) and tuple(item["fees"])==fees)
        need(item["strict"] is strict and item["late"] is late)
        permitted = [set.intersection(*(set(compatible(v-1,strict,d)) for v in fees))
                     for d in ALL]
        groups = item["groups"]
        verify_body(permitted,late,item["counts"],groups)
        sizes = list(map(len,groups))
        n = max(sizes)
        need(type(item["messages"]) is type(item["bits"]) is int and n==item["messages"]
             and item["bits"]==(n-1).bit_length())
        ledgers = [check_plan(groups,p,k-1,strict)
                   for k,p in zip(fees,item["plans"],strict=True)]
        reports.append(dict(costs=list(fees),strict=strict,late=late,messages=n,
                            bits=item["bits"],sizes=sizes,ledgers=ledgers))
    return dict(scope="offline replay only",active=False,cases=reports)


if __name__=="__main__":
    output = audit(get("task_labels.json"))
    print(json.dumps(output,separators=(",",":"),sort_keys=True))
