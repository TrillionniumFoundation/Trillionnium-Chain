"""Read every viable tree under each true task and each legal report error."""
from collections import Counter
from fractions import Fraction as Q
import json

from label_check import catalog
from payout_check import ALL,BITS,PANELS,get,need
from priced_review import BUDGET,MASKS,SIGNALS,UNLIMITED,table
from robust_feedback_check import POINTS
from robust_feedback_replay import request
from sequential_check import price


def trace(tree,d,t,f,cuts,budget,cap):
    graphs,w,pay,tables = catalog(f-1)
    counts = Counter()
    # A sample inside the last feasible cell. Exact extrema are checked below.
    fee = Q(2*cap-1,2)
    least,peak = UNLIMITED,0

    def walk(heard,g,n,total,fault):
        nonlocal least,peak
        step = request(tree,d,heard)
        if step is None:
            x = request(tree,d,heard,total)
            need(x==pay[d][t] and total==graphs[d][g][0][t]==w[d][t][15])
            need(n<=budget and sum(x)-(total-fee*n)==fee*n)
            peak = max(n,peak)
            counts["wrong" if fault else "clean"] += 1
            counts["reviews"] += n
            counts["trades"] += len(heard)
            return
        i,m,a = step
        z = price(tables[t],i,m,f)
        h = g[:i]+(m,)+g[i+1:]
        need(h in graphs[d] and len(heard)<4 and n+a<=budget and 1<=z<=24)
        need(z-fee*a>0)
        if a:
            least = min(least,z)
        s = sum(z>p for p in cuts)
        walk(heard+(s,),h,n+a,total+z,fault)
        if not (fault or a):
            for bad in range(len(cuts)+1):
                if bad!=s:
                    walk(heard+(bad,),h,n,total+z,True)
    walk((),BITS,0,0,False)
    need(counts["clean"]==1)
    return counts,least,peak


def audit(record):
    all_cases = Counter()
    detail = {}
    for s in SIGNALS:
        counts = Counter()
        for d in ALL:
            decl = record["rows"][s][d]
            for f in (1,2):
                rows = table(f,d,s)
                seen = set()
                for b in BUDGET:
                    for mask in MASKS:
                        cap,node = rows[b][mask-1]
                        need(cap==ord(decl["ceiling"][str(f)][b][mask-1])-65)
                        if not node:
                            need(cap==0)
                            continue
                        counts["roots"] += 1
                        key = (mask,cap,json.dumps(node,sort_keys=True))
                        if key in seen:
                            continue
                        # Ascending budgets ensure the tightest budget is tested.
                        seen.add(key)
                        counts["distinct_roots"] += 1
                        least,most = UNLIMITED,0
                        for t in PANELS:
                            if mask>>t&1:
                                row,lo,hi = trace(node,d,t,f,POINTS[s],b,cap)
                                counts.update(row)
                                least,most = min(least,lo),max(most,hi)
                        need(least==cap and (most==0)==(cap==UNLIMITED))
                        if b==0 or rows[b-1][mask-1][0]<cap:
                            need(most==b)
                    for fs in (str(f),"12"):
                        for p,n,_,witness in decl["changes"][fs][b]:
                            need(len(witness)==n and sum(witness)==127)
                            need(all(sum(m>>t&1 for m in witness)==1 for t in PANELS))
                            need(all(rows[b][m-1][0]>p for m in witness))
                            counts["witnesses"] += 1
        all_cases.update(counts)
        detail[s] = dict(counts)
    return dict(detail=detail,totals=dict(all_cases),external=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(audit(get("priced_review.json")),sort_keys=True,separators=(",",":")))
