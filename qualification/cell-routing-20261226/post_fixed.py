"""Joint choice of the noisy pre-dispatch split and one globally fixed verified split."""
from functools import cache
from fractions import Fraction as Q
from itertools import combinations
import json
import sys

from information_offer import STATES,original,prepare,verify,ROOT
from noisy_signal import solve,rows,need
from signal_budget import EPS

MASKS=tuple(range(1,127,2))


def valid(scores,owed,b):
    return all(scores[j]!=scores[k] or owed[j]==owed[k] or (b>>j^b>>k)&1
               for j,k in combinations(range(7),2))


def run_one(data,prior,e):
    w,choices,pay=prepare(data,prior,e)
    values=[rows(w,choices,d,None) for d in STATES]
    @cache
    def game(d,gs,m):
        return solve({g:values[d][g] for g in gs},EPS,m)
    best=None
    cuts={}
    # Evaluation order only. Still require all 63 x 63 combinations or
    # a proof that the payment decoder fails for an entire post split.
    for a in sorted(MASKS,key=lambda a:a!=37):
        graphs=[tuple(g for g,v in menu if valid(v,pay[d],a)) for d,menu in enumerate(choices)]
        if not all(graphs):
            continue
        certs=[]
        for b in sorted(MASKS,key=lambda b:b!=(9 if e else 25)):
            high=None
            results=[None]*16
            for d in sorted(STATES,key=lambda d:(d!=15,-len(graphs[d]),d)):
                r=game(d,graphs[d],b)
                results[d]=r
                v=Q(r["value"])
                if high is None or v>high[0]:
                    high=v,d
                if best is not None and v>=best[0]:
                    break
            val,d=high
            certs.append([b,d,results[d]["dual"]])
            if best is None or val<best[0]:
                need(None not in results)
                best=val,a,b,results
        cuts[a]=sorted(certs)
        print(e,a,str(best[0]),game.cache_info(),file=sys.stderr,flush=True)
        game.cache_clear()
    val,a,b,records=best
    return dict(cost=e,post=a,pre=b,value=str(val),records=records,
                cuts=[[x,cuts[x]] for x in sorted(cuts)])


def main(e):
    data=original()
    prior=json.loads((ROOT/"available_offer.json").read_bytes())
    verify(prior,data)
    return dict(order=list(data),error=str(EPS),game=run_one(data,prior,e))


if __name__=="__main__":
    e=int(sys.argv[1])
    need(e in (0,1))
    sys.stdout.write(json.dumps(main(e),sort_keys=True,separators=(",",":"))+"\n")
