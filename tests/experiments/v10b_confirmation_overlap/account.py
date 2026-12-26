"""Conserve queries, wall intervals and distinct transfer identities across three schedules."""
import argparse
from pathlib import Path
from statistics import median
import sys

import verify_pairs as v


def bound(sample):
    calls=[row[i:i+2] for row in sample["rows"] for i in (8,10) if row[i]]
    potential=sum(min(q) for q in calls)
    slower=sum(max(q) for q in calls)
    checked=sample["checked"]
    final=min(sample["requery"])
    v.check(len(calls)==160 and potential+slower+sum(sample["requery"])<=checked,
            "serial source preservation")
    return dict(online_overlap_limit_ns=potential,online_slower_ns=slower,
                max_uniform_online_overhead_ns=(potential-1)//len(calls),
                post_reopen_overlap_limit_ns=final,checked_ns=checked,
                online_only_fraction=round(potential/checked,6),
                including_reopen_fraction_cap=round((potential+final)/checked,6))


def historical():
    folder=v.c.BASE/"observations"
    prior=v.prior.verified(folder)[0]
    return [dict(index=i,batch=b,**bound(v.prior.packed(folder/f"sample-{i}.json")))
            for i,(b,rows) in enumerate(prior)]


def stages(timers):
    measured=[v.occupancy(t) for t in timers]
    left,right,shared,outside,span=map(sum,zip(*measured,strict=True))
    ideal=sum(min(x[:2]) for x in measured)
    v.check(span==left+right-shared+outside and shared<=ideal,"matched intervals")
    return dict(n=len(measured),overlapping=sum(x[2]>0 for x in measured),
                left=left,right=right,overlap=shared,outside=outside,span=span,
                simultaneous_limit=ideal)


def metrics(trial):
    rec,sample,timers=trial
    q=sample["confirmed"]
    rows=sample["rows"]
    # Same batch size for every populated block. Weight per-origin lags equally.
    lags=sorted(rows[h+6-1][-1]-row[-1] for h,row in enumerate(rows,1) if v.prior.populated(h))
    v.check(len(lags)==80 and q==80*sample["batch"],"deduplicated populations")
    result={k:rec[k] for k in ("batch","round","slot","mode","wall_ns","cpu_ns")}
    result.update(distinct=q,checked_ns=sample["checked"],online_ns=sample["online"],
                  process_per_s=round(q*1e9/rec["wall_ns"],4),
                  online_per_s=round(q*1e9/sample["online"],4),
                  observed_lag_p50_ns=median(lags),observed_lag_p95_ns=lags[75],
                  online=stages([t for t in timers if t[0]==0]),
                  reopen=stages([t for t in timers if t[0]==1]),total=stages(timers))
    v.check(result["online"]["n"]==160 and result["reopen"]["n"]==80,"all query pairs")
    return result


def contrast(original,paired):
    a,b=original["total"],paired["total"]
    owner_change=b["left"]+b["right"]-a["left"]-a["right"]
    outside_change=b["outside"]-a["outside"]
    saving=b["overlap"]-owner_change-outside_change
    extra=(paired["wall_ns"]-b["span"])-(original["wall_ns"]-a["span"])
    net=original["wall_ns"]-paired["wall_ns"]
    v.check(a["overlap"]==0 and saving==a["span"]-b["span"] and net==saving-extra,
            "actual time decomposition")
    ratio=lambda x,y:round(x/y,6)
    return dict(reference=original["mode"],overlap=b["overlap"],
                owner_change=owner_change,outside_change=outside_change,
                query_saving=saving,other_process_extra=extra,net_saving=net,
                query_ratio=ratio(b["span"],a["span"]),wall_ratio=ratio(paired["wall_ns"],original["wall_ns"]),
                cpu_ratio=ratio(paired["cpu_ns"],original["cpu_ns"]),
                lag_p95_ratio=ratio(paired["observed_lag_p95_ns"],original["observed_lag_p95_ns"]))


def report(folder):
    groups={}
    for (batch,n,r,slot,mode),trial in v.read(folder).items():
        if n!=128:
            continue
        arms=groups.setdefault(f"{batch}-{r}",{})
        arms[mode]=metrics(trial)
    pairs={key:[contrast(g[m],g["paired"]) for m in ("direct","queued")] for key,g in groups.items()}
    aggregate={}
    for batch in (64,256,None):
        match=lambda g: batch is None or g["direct"]["batch"]==batch
        selected=[g for g in groups.values() if match(g)]
        out={}
        for i,control in enumerate(("direct","queued")):
            rows=[items[i] for key,items in pairs.items() if match(groups[key])]
            online=[g["paired"]["online_ns"]/g[control]["online_ns"] for g in selected]
            out[control]={"median_"+k:round(median(row[k] for row in rows),6)
                          for k in ("query_ratio","wall_ratio","cpu_ratio","lag_p95_ratio")}
            out[control].update(median_online_ratio=round(median(online),6),
                                paired_online_faster=sum(x<1 for x in online),
                                paired_process_faster=sum(x["net_saving"]>0 for x in rows))
        out["paired_intersections"]=sum(g["paired"]["total"]["overlapping"] for g in selected)
        if batch:
            out["mode_medians"]={mode:{k:median(g[mode][k] for g in selected)
                                       for k in ("process_per_s","online_per_s","observed_lag_p95_ns")}
                                 for mode in v.c.MODES}
        aggregate[str(batch or "all")]=out
    return v.compact(dict(historical_limits=historical(),groups=groups,comparisons=pairs,
                          aggregates=aggregate))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path,nargs="?",default=v.HERE/"observations")
    sys.stdout.buffer.write(report(p.parse_args().folder))
