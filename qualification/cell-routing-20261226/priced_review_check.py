"""Independent buyer-graph decision check over integer review price cells."""
from functools import cache
import json

from payout_check import ALL,BITS,PANELS,get,need
from robust_feedback_check import MASKS,POINTS,graph,optimal


def limit(f,d,cuts,p):
    steps,ends = graph(f,d)
    symbols = range(len(cuts)+1)
    signal = {n:sum(n>k for k in cuts) for n in range(1,25)}

    @cache
    def possible(g,pop,credit):
        book = {}
        for t,remaining in pop:
            if t not in ends[g]:
                break
            v,x = ends[g][t]
            if book.setdefault(v,x)!=x:
                break
        else:
            return True
        for h,nets in steps[g]:
            if any(t not in nets for t,left in pop):
                continue
            paid = credit>0 and all(nets[t]>p for t,left in pop)
            for charge in range(1+int(paid)):
                reports = {}
                for t,left in pop:
                    s = signal[nets[t]]
                    reports.setdefault(s,set()).add((t,left))
                    if not charge and left:
                        for k in symbols:
                            if k!=s:
                                reports.setdefault(k,set()).add((t,0))
                choices = {tuple(sorted(population)) for population in reports.values()}
                if all(possible(h,a,credit-charge) for a in sorted(choices,key=lambda a:-len(a))):
                    return True
        return False

    groups = [tuple((t,1) for t in PANELS if m>>t&1) for m in MASKS]
    result = [[possible(BITS,q,b) for q in groups] for b in range(5)]
    possible.cache_clear()
    return result


def verify(data):
    original = get("robust_feedback.json")
    need(data["schema"]=="paid-symbol-1" and data["above_all"]==25 and
         data["code"]=="ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    need(data["settlement"] is False and data["external"] is False)
    need(set(data["rows"])=={"bit","five","exact"})
    counts = [0]*3
    for s,regions in data["rows"].items():
        need(len(regions)==16)
        ref = original["rows"][s]["changed"]
        for d,decl in enumerate(regions):
            ceilings = decl["ceiling"]
            need(set(ceilings)=={"1","2"} and set(decl["changes"])=={"1","2","12"})
            expected = {fs:[[] for _ in range(5)] for fs in ("1","2","12")}
            for p in range(25):
                yes = {str(f):limit(f,d,POINTS[s],p) for f in (1,2)}
                for b in range(5):
                    ok = {}
                    for f,v in yes.items():
                        code = ceilings[f][b]
                        need(len(code)==127 and all(c in data["code"] for c in code))
                        need(v[b]==[ord(c)-65>p for c in code])
                        ok[f] = frozenset(m for m in MASKS if v[b][m-1])
                        counts[0] += 127
                    ok["12"] = ok["1"]&ok["2"]
                    for name,allowed in ok.items():
                        row = optimal(allowed)
                        if p==0:
                            need(row==ref[d][name]["labels"][b])
                            counts[2] += 1
                        old = expected[name][b]
                        if not old or old[-1][1:]!=row:
                            old.append([p,*row])
                        counts[1] += 1
            need(expected==decl["changes"])
            need(all(len(v)==5 for v in ceilings.values()))
    return dict(decisions=counts[0],plans=counts[1],free_matches=counts[2],
                partitions_per_case=877,external=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(verify(get("priced_review.json")),sort_keys=True,separators=(",",":")))
