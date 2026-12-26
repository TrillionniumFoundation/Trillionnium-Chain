"""A post-holdout comparison with fixed deadline, including residual-preserving substitutions."""
import argparse
from bisect import bisect_right
from pathlib import Path
import sys

import verify_margin as v
from verify_margin import check,SECOND,D
import windows as q
import budget as b


def prefixes(limits,deadline):
    # Smallest number of acknowledged items needed for the next launch.
    j=0
    stock=0
    out=[]
    for i,u in enumerate(limits):
        check(0<u<=deadline,"a single item must fit")
        stock+=u
        while stock>deadline:
            stock-=limits[j]
            j+=1
        out.append(j)
    return out


def replay(due,slip,production,work,limits,deadline):
    required=prefixes(limits,deadline)
    sent=[]
    finished=[]
    for i,r in enumerate(required):
        earliest=max(due[i],sent[-1] if sent else 0,finished[r-1] if r else 0)
        release=earliest+slip[i]+production[i]
        sent.append(release)
        finished.append(max(release,finished[-1] if finished else 0)+work[i])
    return sent,finished


def fit(x,limits):
    rows,ready,work,waits=b.fifo.trace(x)
    bookings=x["tail"]["bookings"]
    plan=[p[0] for p,t in bookings]
    n=len(x["rows"])
    earliest=prefixes(limits,D)
    finish=[row[14] for row in rows]
    production=[]
    slip=[]
    for i,req in enumerate(earliest):
        check(req<=bookings[i][0][3]-n,"enough actual acknowledgements")
        t=max(plan[i],ready[i-1] if i else 0,finish[req-1] if req else 0)
        slip.append(rows[i][6]-t)
        production.append(ready[i]-rows[i][6])
    check(min(slip)>=0 and min(production)>0,"nonnegative residual")
    check(replay(plan,slip,production,work,limits,D)==(ready,finish),"every actual release and finish")
    return plan,slip,production,work


def summarize(parts,limits):
    due,slip,prod,work=parts
    release,done=replay(*parts,limits,D)
    results=q.comparison(release,work,due)
    maximum=max(j+1-bisect_right(done,r) for j,r in enumerate(release))
    valid=all(c<=u for c,u in zip(work,limits,strict=True))
    if valid:
        check(results["late_ready"]["6"]==0,"bounded FIFO service")
    return dict(results,valid=valid,peak_released=maximum,at_last_plan=q.stock(due,release,done,due[-1]),
                at_last_release=q.stock(due,release,done,release[-1]),
                at_last_cut=q.stock(due,release,done,due[-1]+D),max_wait=max(e-r for e,r in zip(done,release)),
                max_total=max(e-p for e,p in zip(done,due)),max_slip_ns=max(slip),worst_production_ns=max(prod),
                total_rate=round((len(due)//16*2560)*SECOND/(done[-1]-due[0]),6),
                excess_heights=[i+129 for i,(c,u) in enumerate(zip(work,limits)) if c>u])


def phases(x):
    stamps=x["tail"]["checks"]
    labels=("active_read","equality","state_root","ledger","group","confirmation_and_ids")
    rows,_,work,_=b.fifo.trace(x)
    segments=[]
    for i in range(0,320,80):
        chunk=slice(i,i+80)
        counts={k:0 for k in labels}
        for row,marks in zip(rows[chunk],stamps[chunk],strict=True):
            points=[row[12],*marks,row[13]]
            for name,t,u in zip(labels,points,points[1:]):
                counts[name]+=u-t
        old=q.decomposition(rows[chunk],work[chunk])
        check(old.pop("state_and_confirm")==sum(counts.values()),"exact state and confirmation time")
        values=dict(old,**counts)
        check(sum(values.values())==sum(work[chunk]),"non-overlapping timing")
        segments.append(values)
    return segments


def report(folder):
    data=v.read(folder)
    samples={"original":v.prior.recover(v.prior.HERE/"observations","middle_cap")[1:],"margin":data["margin"]}
    reserves={"original":v.p.costs(128,448),"margin":v.costs(128,448)}
    trials={}
    for name,(x,meta) in samples.items():
        measured=fit(x,reserves[name])
        pair={cost:summarize(measured,limits) for cost,limits in reserves.items()}
        a=replay(*measured,reserves["original"],D)
        b1=replay(*measured,reserves["margin"],D)
        check(all(u<=z for first,second in zip(a,b1) for u,z in zip(first,second)),"fixed-cost monotonicity")
        t=x["tail"]
        cpu=round((t["bookings"][-1][1]-x["prefix_cpu"])*SECOND/meta["ticks_per_s"])
        trials[name]=dict(observed=pair[name],substitution=pair["original" if name=="margin" else "margin"],
                          service_cpu_ns=cpu,first_sync_ns=x["rows"][-1][-1],
                          full_cpu_ns=meta["runs"][0]["cpu_ns"],full_wall_ns=meta["runs"][0]["wall_ns"],
                          waited=sum(p[2]<p[3] for p,_ in t["bookings"]),offered=len(t["trace"]),
                          all_positive=t["trace"][-1][15],credited_total=t["distinct"])
    return v.compact(dict(trials=trials,observed_phase_ns=phases(data["margin"][0])))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",nargs="?",type=Path,default=v.HERE/"observations")
    sys.stdout.buffer.write(report(p.parse_args().folder))
