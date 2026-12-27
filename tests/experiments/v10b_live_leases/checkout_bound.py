"""Find necessary per-checkout savings for measured earlier development schedules."""
import argparse
from itertools import product
from pathlib import Path
import sys

import analyze_lease as a
import reconcile
from verify_lease import compact,check,digest,HERE

sys.path.insert(0,str(HERE.parent/"v10b_history_scope"))
sys.path.insert(0,str(HERE.parent/"v10b_record_handoff"))
import verify_scope as vs
import verify_records as vr

INPUTS=(
    (vs,"control","033b86144b36da22631ee6a94d26764ab005243aefa824c0587e40becaf0266f"),
    (vr,"dense_plain","07b68629ca909d07b3a55fb9c7eb994031c506c533013ff2b7b979c894eda17b"),
    (vr,"wider_plain","f6f07073cd63f1a73311e235fe34a4d22b471162be1c5a4446cf0961d3dfd41e"),
)
SECOND=1_000_000_000


def finish(data,budget,denom=1):
    start,release,other,history,eligible=data
    end=start
    cut=0
    visits=[]
    for i,(arrival,u,h,n) in enumerate(zip(release,other,history,eligible,strict=True)):
        if arrival>=end:
            end=arrival
            cut=i
        end+=u+max(h-budget*n//denom,0)
        visits.append((end,cut))
    return visits


def trial(data,deadlines,budget):
    all_steps=finish(data,budget)
    bad=[i for i,d in enumerate(deadlines) if d is not None and all_steps[i][0]>d]
    if not bad:
        return None
    k=bad[0]
    end,cut=all_steps[k]
    return dict(count=len(bad),last=k,first=cut,over_ns=end-deadlines[k])


def minimum(data,deadlines):
    # Saturating every eligible cost gives an absolute bound in this model.
    upper=max((h+n-1)//n for h,n in zip(*data[3:],strict=True))
    bad=trial(data,deadlines,upper)
    if bad:
        return dict(minimum_ns=None,witness=bad,saturating_ns=upper)
    lower=-1
    while upper-lower>1:
        mid=(upper+lower)//2
        if trial(data,deadlines,mid):
            lower=mid
        else:
            upper=mid
    previous=trial(data,deadlines,lower) if lower>=0 else None
    check((lower<0 or previous) and not trial(data,deadlines,upper),"minimal integer budget")
    return dict(minimum_ns=upper,witness=previous)


def study(module,name,pin,short):
    raw,x,m=module.recover(module.HERE/"observations",name)
    check(digest(raw)==pin and len(x["rows"])==128,"independent control")
    q=reconcile.parts(x)
    ready,initial=q["release_and_initial"]
    other=[a+b for a,b in zip(q["owner_residual"],q["other_service"],strict=True)]
    rows=x["tail"]["trace"]
    reduced=[15*t[0]-8 for t in rows]
    data=(initial,ready,other,q["history"],reduced)
    check([e for e,j in finish(data,0)]==q["end"],"unmodified baseline times")
    calibrated=[e for e,j in finish(data,*short)]
    results={}
    for basis,clock in (("planned",q["due"]),("released",ready)):
        for seconds in (6,8):
            for kind in ("step","transfer"):
                # Every group of 16 holds 10 loaded blocks followed by
                # 6 empty blocks. The last inclusion matures in the last step.
                due=[t+seconds*SECOND for t in clock]
                if kind=="transfer":
                    due=[due[i-6] if i%16>=6 else None for i in range(len(rows))]
                threshold=minimum(data,due)
                if threshold["witness"]:
                    w=threshold["witness"]
                    w["first_height"]=rows[w.pop("first")][0]
                    w["last_height"]=rows[w.pop("last")][0]
                count=lambda finish:sum(d is not None and t>d for d,t in zip(due,finish,strict=True))
                multiple=256 if kind=="transfer" else 1
                results[f"{basis}_{kind}_{seconds}"]=dict(
                    base_late=multiple*count(q["end"]),scaled_late=multiple*count(calibrated),
                    **threshold)
    return dict(input=pin,scheduled_ns=x["cadence"],eligible=sum(reduced),
                original_ns=q["end"][-1]-q["due"][0],scaled_ns=calibrated[-1]-q["due"][0],
                conditions=results)


def report():
    sample=a.v.read(HERE/"short/observations",True)
    summary={k:a.totals(x,m) for k,(x,m) in sample.items()}
    left,right=(summary["smoke_"+k] for k in ("native","leased"))
    early=left["native"]["verify_history_wall_ns"]-right["native"]["verify_history_wall_ns"]
    avoided=sum(right["projection_reads"])-sum(right["projection_checkouts"])
    check(early>0 and avoided==46048,"measured calibration pair")
    controls={k:study(m,k,pin,(early,avoided)) for m,k,pin in INPUTS}
    return compact(dict(short_change_ns=early,short_avoided=avoided,controls=controls))


def finite():
    count=0
    for n in (1,2,3):
        for initial,release,other,history,units in product((0,2),product((0,2),repeat=n),
                product((0,1),repeat=n),product((1,4),repeat=n),product((1,3),repeat=n)):
            release=list(release)
            for i in range(1,n):
                release[i]+=release[i-1]
            data=(initial,release,other,history,units)
            for limit in (1,4,8):
                due=[r+limit for r in release]
                for k in (0,1):
                    cut=[d if i>=k else None for i,d in enumerate(due)]
                    bound=minimum(data,cut)
                    brute=next((b for b in range(5) if not trial(data,cut,b)),None)
                    check(bound["minimum_ns"]==brute,"exhaustive check")
                    count+=1
    return count


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--finite",action="store_true")
    if parser.parse_args().finite:
        print(finite())
    else:
        sys.stdout.buffer.write(report())
