"""An ideal calendar bound and measured demand debt for each actually released block."""
import argparse
from pathlib import Path
import json
import collect_release as c
from collect_release import S,HERE,check
from time_fit import fit


def ideal(j,period,allowance=120*S,budget=6*S):
    # j starts at 1. Integer nanoseconds for all offsets.
    due=10*S+(j-1)*period
    earliest=max(due,10*S*j-allowance)
    debt=earliest-due
    return dict(due=due,earliest=earliest,debt=debt,above=debt>budget)


def horizon(period,allowance=120*S,budget=6*S):
    if period>=10*S:
        return None
    return 1+(allowance+budget)//(10*S-period)


def trial(row):
    name,keep,ms,bill,x,_=row
    n=len(x["rows"])
    t=x["tail"]
    trace=t["trace"]
    last=trace[-1][0]
    calls=c.wall_rows(x,n,last,c.H.history(n,256)["timestamp"])
    samples=t["clocks"]
    p=ms*10**6
    bands=fit([(w-b,w-a)for m,h,a,b,w in samples])
    unit=[[r["header"]-u for u in r["native_now"]]for r in calls]
    changes=sum(len(set(r["native_now"]))>1 for r in calls)
    summary=[]
    ideal_over=0
    for j,(r,a)in enumerate(zip(trace,calls,strict=True),1):
        cal=ideal(j,p)
        check(a["planned"]==cal["due"]and max(a["planned"],a["bound"])==cal["earliest"],
              "calendar")
        ideal_over+=int(cal["above"])
        before=a["test_begin"]-a["planned"]
        sample=a["started"]-a["test_begin"]
        after=a["finished"]-a["started"]
        lag=a["finished"]-a["planned"]
        check(min(before,sample,after)>=0 and lag==before+sample+after,"decomposition")
        summary.append(dict(planned=lag,post_release=after,post_ready=r[14]-r[8],
                            after_ideal=a["finished"]-cal["earliest"],binding=r[8]-r[7],
                            before=before,test_to_start=sample))
    width=horizon(p)
    check(ideal_over==(0 if width is None else max(0,len(trace)-width)),"horizon formula")
    report={k:dict(peak=max(s[k]for s in summary),total=sum(s[k]for s in summary),
                   misses=sum(s[k]>(S if k=="binding"else 6*S)for s in summary))for k in summary[0]}
    return dict(name=name,n=n,k=keep,period_ms=ms,blocks=len(calls),handoffs=len(t["switches"]),
                ideal_max_prefix_without_strict_miss=width,ideal_misses=ideal_over,
                delayed=sum(r["attempts"]>1 for r in calls),retries=sum(r["attempts"]-1 for r in calls),
                distinct_call_times_within_height=changes,
                call_argument_checks=4*len(calls),header_minus_argument=[min(map(min,unit)),max(map(max,unit))],
                wall_samples=len(samples),wall_fit=bands,wall_steps_back=sum(
                    b[4]<a[4]for a,b in zip(samples,samples[1:])),
                phases=report,first_wait=next((r["h"]for r in calls if r["attempts"]>1),None),
                last_ideal=ideal(len(trace),p),last_observed=calls[-1],
                first_miss=next((r["h"]for r in calls if r["finished"]-r["planned"]>6*S),None),
                startup=x["rows"][-1][-1],confirmed=trace[-1][15],resources=bill,
                combined=x["rows"][-1][-1]<=6*S and report["binding"]["misses"]==0 and
                report["planned"]["misses"]==0)


def report(rows):
    return dict(trials=[trial(row)for row in rows],control_wall_limit_s=1100,
                absolute_wall_epoch=False,production=False,qualification="HOLD_NO_GO")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder",type=Path,default=HERE/"observations")
    print(json.dumps(report(c.collect(p.parse_args().folder)),sort_keys=True,separators=(",",":")))
