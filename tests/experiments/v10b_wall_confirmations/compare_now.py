"""Separate view metadata from application time and current response cost."""
import argparse
from pathlib import Path
import json
import collect_query as c
from collect_query import HERE,check,S
import release_rate as rates


def group(seq):
    lat=sorted(x["elapsed"]for x in seq)
    at=sum(x["actual"]==x["control"]for x in seq)
    early=sum(x["actual"]<x["control"]for x in seq)
    return dict(n=len(seq),bytes=sum(x["bytes"]for x in seq),
                confirmed=sum(x["confirmed"]for x in seq),
                earlier=early,equal=at,later=len(seq)-early-at,
                minimum_relative=min(x["actual"]-x["control"]for x in seq),
                maximum_relative=max(x["actual"]-x["control"]for x in seq),
                p95=lat[(95*len(lat)-1)//100],worst=lat[-1],sum=sum(lat))


def one(row):
    x=row[4]
    t=x["tail"]
    n=len(x["rows"])
    last=t["trace"][-1][0]
    events=c.release_queries(x,n,last,c.H.history(n,256)["timestamp"])
    groups={role:group([r for r in events if r["role"]==role])
            for role in sorted({r["role"]for r in events})}
    close=[]
    for a,b in (("old","new"),("source-reopened","reader-reopened")):
        old=[z for z in events if z["role"]==a]
        new=[z for z in events if z["role"]==b]
        changes=[]
        for i,j in zip(old,new,strict=True):
            check(all(i[key]==j[key]for key in ("origin","h","confirmed","bytes","control")),"same request")
            check((i["actual"]==j["actual"])==(i["digest"]==j["digest"]),"time-specific receipt")
            changes.append(j["actual"]-i["actual"])
        close.append(dict(roles=[a,b],n=len(changes),different=sum(x!=0 for x in changes),
                          minimum=min(changes),maximum=max(changes)))
    report=rates.trial(row)
    report.update(all_queries=group(events),role_counts=groups,paired=close)
    return report


def report(rows):
    return dict(trials=[one(row)for row in rows],control_wall_limit_s=1100,
                absolute_wall_epoch=False,production=False,qualification="HOLD_NO_GO")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder",type=Path,default=HERE/"observations")
    print(json.dumps(report(c.collect(p.parse_args().folder)),sort_keys=True,separators=(",",":")))
