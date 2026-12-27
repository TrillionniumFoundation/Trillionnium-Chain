"""Exact timing reconciliation on two measured diagonals and conditional FIFO mixes."""
import argparse
from itertools import permutations
import math
from pathlib import Path
import sys

import analyze_lease as a
from analyze_lease import compact,check,v

FACTORS=("release_and_initial","history","owner_residual","other_service")


def parts(x):
    t=x["tail"]
    rows=t["trace"]
    due=[b[0] for b,ticks in t["bookings"]]
    ready=[r[8] for r in rows]
    end=[r[14] for r in rows]
    prefix=x["rows"][-1][-1]
    starts=[max(last,release) for last,release in zip([prefix]+end[:-1],ready,strict=True)]
    work=[stop-start for start,stop in zip(starts,end,strict=True)]
    nested=v.v.prior.FIELDS.index("verify_history_wall_ns")
    history=[m[3][nested]+m[4][nested] for m in t["meters"]]
    owner=[r[12]-r[10] for r in rows]
    residual=[s-h for s,h in zip(owner,history,strict=True)]
    other=[w-s for w,s in zip(work,owner,strict=True)]
    check(min(history+residual+other)>=0,"disjoint service intervals")
    return dict(due=due,end=end,release_and_initial=(ready,prefix),history=history,
                owner_residual=residual,other_service=other)


def replay(q,observed):
    ready,now=q["release_and_initial"]
    done=[]
    for values in zip(ready,q["history"],q["owner_residual"],q["other_service"],strict=True):
        when,*service=values
        now=max(now,when)+sum(service)
        done.append(now)
    if observed is not None:
        check(done==observed,"all original diagonal timestamps")
    due=q["due"]
    def count(start):
        return 256*sum(done[i+6]-start[i]<=6*a.SECOND for i in range(len(done)) if i%16<10)
    return dict(span_ns=done[-1]-due[0],late_steps=sum(t-d>6*a.SECOND for t,d in zip(done,due,strict=True)),
                within_inclusion_due=count(due),within_inclusion_ready=count(ready))


def mix(left,right):
    check(left["due"]==right["due"],"identical plan")
    arms=(left,right)
    outcomes=[]
    for mask in range(16):
        q={k:arms[(mask>>i)&1][k] for i,k in enumerate(FACTORS)}
        measured=mask in (0,15)
        y=replay(dict(q,due=left["due"]),arms[int(mask==15)]["end"] if measured else None)
        outcomes.append(dict(mask=mask,measured=measured,**y))
    stats=("span_ns","late_steps","within_inclusion_due","within_inclusion_ready")
    effects={k:{t:0 for t in stats} for k in FACTORS}
    for order in permutations(range(4)):
        start=0
        for i in order:
            stop=start | (1<<i)
            for name in stats:
                effects[FACTORS[i]][name]+=outcomes[stop][name]-outcomes[start][name]
            start=stop
    for name in stats:
        check(sum(effects[k][name] for k in FACTORS)==
              math.factorial(4)*(outcomes[-1][name]-outcomes[0][name]),"exact telescoping")
    return dict(factors=FACTORS,divisor=24,sum_marginals=effects,cases=outcomes)


def report(folder,smoke_only=False):
    data={key:parts(x) for key,(x,m) in v.read(folder,smoke_only).items()}
    return compact({name:mix(data[name+"_native"],data[name+"_leased"]) for name in (("smoke",) if smoke_only else a.GROUPS)})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",nargs="?",type=Path,default=a.a.HERE/"observations")
    p.add_argument("--smoke-only",action="store_true")
    args=p.parse_args()
    sys.stdout.buffer.write(report(args.folder,args.smoke_only))
