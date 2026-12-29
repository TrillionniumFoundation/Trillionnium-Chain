"""Boolean feasibility on buyer-generated graphs for every allowed exposure set."""
from functools import cache
import json

from label_check import PARTITIONS,catalog
from payout_check import ALL,BITS,PANELS,get,need
from robust_feedback_check import POINTS,graph,MASKS

FULL = (1<<128)-1
ALLOW = tuple(sum(1<<m for m in MASKS if m>>t&1) for t in PANELS)


def permitted(f,d,cuts,p):
    steps,finish = graph(f,d)
    report = {v:sum(v>c for c in cuts) for v in range(1,25)}
    symbols = range(len(cuts)+1)

    @cache
    def evaluate(g,pop,credit):
        payments = {}
        for j,left in pop:
            if j not in finish[g]:
                break
            value,x = finish[g][j]
            if payments.setdefault(value,x)!=x:
                break
        else:
            return FULL
        result = 0
        for h,z in steps[g]:
            if any(j not in z for j,left in pop):
                continue
            for paid in range(1+credit):
                good = FULL
                children = {}
                for j,left in pop:
                    if paid:
                        good &= ALLOW[j] if z[j]>p else 0
                    true = report[z[j]]
                    children.setdefault(true,set()).add((j,left))
                    if not paid and left:
                        for s in symbols:
                            if s!=true:
                                children.setdefault(s,set()).add((j,0))
                if not good:
                    continue
                cases = {tuple(sorted(q)) for q in children.values()}
                for q in sorted(cases,key=lambda v:(-len(v),v)):
                    good &= evaluate(h,q,credit-paid)
                    if not good:
                        break
                result |= good
            if result==FULL:
                break
        return result

    answer = {m:evaluate(BITS,tuple((j,1) for j in PANELS if m>>j&1),1) for m in MASKS}
    evaluate.cache_clear()
    return answer


def combine(left,right):
    result = [0]*8
    for partition in PARTITIONS:
        good = FULL
        for m in partition:
            good &= left[m]&right[m]
        result[len(partition)] |= good
    for k in range(1,8):
        result[k] |= result[k-1]
    return result[1:]


def expand(family):
    return sum(1<<a for a in range(128) if any(m&~a==0 for m in family))


def verify(info):
    base = get("priced_review.json")
    need(info["schema"]=="review-exposure-1" and not info["settlement"] and
         info["prices"]==list(range(5)) and list(info["signals"])==["bit","five","exact"]
         and set(info["signals"])==set(info["data"]) and not info["external"])
    details = {}
    checks = edges = 0
    for f in (1,2):
        catalog(f-1)
    for signal,supplies in info["data"].items():
        need(len(supplies)==16)
        out = []
        for d,hist in enumerate(supplies):
            cap = base["rows"][signal][d]["ceiling"]
            prices = [x[0] for x in hist]
            need(prices and prices[0]==0 and prices==sorted(set(prices)) and prices[-1]<=4)
            old = [FULL]*7
            for p in range(5):
                _,entries = next(x for x in reversed(hist) if x[0]<=p)
                roots = [permitted(f,d,POINTS[signal],p) for f in (1,2)]
                for f,feasible in enumerate(roots,1):
                    for m,bits in feasible.items():
                        for limit,index in ((0,0),(1,127)):
                            code = ord(cap[str(f)][limit][m-1])-65
                            need(bool(bits>>index&1)==(code>p))
                            edges += 1
                new = combine(*roots)
                counts = []
                for k,(bits,(family,tree)) in enumerate(zip(new,entries,strict=True),1):
                    need(not bits&~old[k-1] and expand(family)==bits and
                         family==sorted(set(family)) and
                         all(not any(x!=y and x&y==x for x in family) for y in family))
                    checks += 128
                    if not family:
                        need(not tree)
                        counts.append(None)
                        continue
                    need(0<len(tree)<=k and tuple(a for a,b,c in tree) in PARTITIONS)
                    active = 0
                    for m,l,r in tree:
                        need(not ((l|r)&~m) and roots[0][m]>>l&1 and roots[1][m]>>r&1)
                        active |= l|r
                    want = min(family,key=lambda x:(x.bit_count(),x))
                    need(active==want)
                    counts.append(want.bit_count())
                old = new
                out.append([p,d,counts])
        table = {}
        for p in range(5):
            part = [q for a,b,q in out if a==p]
            table[str(p)] = dict(full=part[-1],worst=[None if None in z else max(z)
                 for z in zip(*part,strict=True)],by_supply_five=[v[4] for v in part])
        details[signal] = table
    return dict(schema="review-exposure-audit-1",decisions=checks,endpoint_checks=edges,
          partitions=3*16*5*877,coalitions=3360,withdrawals=5166,summary=details,
          settlement=False,external=False)


if __name__=="__main__":
    print(json.dumps(verify(get("review_exposure.json")),sort_keys=True,separators=(",",":")))
