"""Follow each loaded batch from its inclusion step through the native positive answer."""
import argparse
from pathlib import Path
import sys

import effects as z
from effects import check


def study(x):
    t=x["tail"]
    q=t["trace"]
    plans=[k[0] for k,tick in t["bookings"]]
    groups=[]
    for i,r in enumerate(q):
        if i%16>=10:
            continue
        j=i+6
        positive=q[j]
        check(positive[0]==r[0]+6 and sum(a[4] for a in positive[16] if a[3])==256,"one full batch")
        for depth in (5,6):
            observed=q[i+depth][16]
            matches=[a for a in observed if a[0]==r[0]]
            check(len(matches)==1 and matches[0][1]==r[0]+depth and matches[0][4]==256 and
                  matches[0][3]==(depth==6),"one pending and one confirmed response")
        end=positive[14]
        plan=end-plans[i]
        ready=end-r[8]
        acknowledged=end-r[14]
        plan_gap=plans[j]-plans[i]
        release_gap=positive[8]-r[8]
        check(plan_gap==6*x["cadence"] and plan==plan_gap+end-plans[j],"scheduled age")
        check(ready==release_gap+end-positive[8] and ready>=acknowledged>=0,"release age")
        groups.append(dict(including_plan=plan,including_ready=ready,including_ack=acknowledged,
                           confirming_plan=end-plans[j],confirming_ready=end-positive[8],
                           scheduled_gap=plan_gap,actual_gap=release_gap))
    check(len(groups)*256==q[-1][15],"all first positives")
    span=q[-1][14]-plans[0]
    def distribution(key):
        ages=sorted(g[key] for g in groups)
        def cutoff(percent):
            return ages[(len(ages)*percent+99)//100-1]
        within={str(s):256*sum(a<=s*z.SECOND for a in ages) for s in (6,8)}
        return dict(median_ns=cutoff(50),p95_ns=cutoff(95),max_ns=ages[-1],within=within,
                    rate_within_six=round(within["6"]*z.SECOND/span,6))
    stats={k:distribution(k) for k in groups[0]}
    check(stats["including_plan"]["within"]["6"]<=stats["confirming_plan"]["within"]["6"],
          "earlier start cannot raise the timely numerator")
    return dict(transfers=256*len(groups),batches=len(groups),schedule_to_drain_ns=span,clocks=stats)


def report(folder):
    return z.compact({k:study(x) for k,(x,m) in z.p.read(folder).items()})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",nargs="?",type=Path,default=z.p.HERE/"observations")
    args=parser.parse_args()
    sys.stdout.buffer.write(report(args.folder))
