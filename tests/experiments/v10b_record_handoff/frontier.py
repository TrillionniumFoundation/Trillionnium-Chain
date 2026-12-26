"""Conditional fixed-trace bound, keeping all non-record cost exactly as observed."""
import argparse
from fractions import Fraction
from itertools import product
from pathlib import Path
import sys

import effects as z
from effects import check


def finish(initial,ready,other,record,num,den):
    # Units are one / den nanosecond. No rounding at intermediate steps.
    end=initial*den
    out=[]
    for a,u,w in zip(ready,other,record,strict=True):
        end=max(end,a*den)+u*den+w*num
        out.append(end)
    return out


def limit(initial,ready,other,record,deadlines):
    check(len(ready)==len(other)==len(record)==len(deadlines)>0,"full trace")
    check(min(record)>0 and min(other)>=0,"nonnegative disjoint timings")
    best=None
    for i,due in enumerate(deadlines):
        u=w=0
        for j in range(i,-1,-1):
            u+=other[j]
            w+=record[j]
            start=ready[j] if j else max(initial,ready[j])
            slack=due-start-u
            if best is None or slack*best[1]<best[0]*w:
                best=(slack,w,j,i,start,u,due)
    slack,w,j,i,start,u,due=best
    f=Fraction(slack,w)
    if slack>=0:
        at=finish(initial,ready,other,record,f.numerator,f.denominator)
        check(all(a<=d*f.denominator for a,d in zip(at,deadlines,strict=True)) and
              at[i]==due*f.denominator,"all deadlines and tight witness")
        beyond=finish(initial,ready,other,record,f.numerator+1,f.denominator)
        check(beyond[i]>due*f.denominator,"increasing the factor misses the witness")
    return dict(nonnegative_feasible=(slack>=0),num=f.numerator,den=f.denominator,
                start_index=j,end_index=i,ready_ns=start,fixed_ns=u,record_ns=w,due_ns=due)


def study(x):
    initial,ready,other,record=z.intervals(x)
    rows=x["tail"]["trace"]
    assigned=[v[0] for v,_ in x["tail"]["bookings"]]
    actual=finish(initial,ready,other,record,1,1)
    check(actual==[r[14] for r in rows],"all measured timestamps")
    # Zero duration is a mathematical lower envelope, never a test mode.
    lower=finish(initial,ready,other,record,0,1)
    out={}
    for k,times in (("plan",assigned),("release",ready)):
        span={}
        for seconds in (6,8):
            due=[t+seconds*z.SECOND for t in times]
            result=limit(initial,ready,other,record,due)
            late_zero=[i for i,t in enumerate(lower) if t>due[i]]
            late_now=[i for i,t in enumerate(actual) if t>due[i]]
            check((not late_zero)==result["nonnegative_feasible"] and
                  (not late_now)==(result["num"]>=result["den"]),"frontier identities")
            positives=sum(a[4] for i in late_zero for a in rows[i][16] if a[3])
            span[str(seconds)]=dict(late_at_1=len(late_now),late_at_0=len(late_zero),
                                    positive_late_at_0=positives,ceiling=result,
                                    first_height=rows[result["start_index"]][0],
                                    last_height=rows[result["end_index"]][0])
        out[k]=span
    return out


def report(folder):
    return z.compact({k:study(x) for k,(x,m) in z.p.read(folder).items()})


def finite():
    cases=0
    for n in (1,2,3):
        for gaps,costs,parts in product(product((0,2),repeat=n),product((0,1),repeat=n),
                                         product((1,3),repeat=n)):
            releases=[]
            for d in gaps:
                releases.append((releases[-1] if releases else 0)+d)
            for initial,d in product((0,3),(1,3,7)):
                due=[r+d for r in releases]
                result=limit(initial,releases,costs,parts,due)
                for a,b in ((0,1),(1,4),(1,2),(1,1),(2,1),(3,1)):
                    done=finish(initial,releases,costs,parts,a,b)
                    ok=all(t<=b*deadline for t,deadline in zip(done,due,strict=True))
                    check(ok==(a*result["den"]<=b*result["num"]),"small-domain replay")
                    cases+=1
    return cases


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",nargs="?",type=Path,default=z.p.HERE/"observations")
    args=parser.parse_args()
    sys.stdout.buffer.write(report(args.folder))
