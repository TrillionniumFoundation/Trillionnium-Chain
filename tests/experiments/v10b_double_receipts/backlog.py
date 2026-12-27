"""Count all arrivals, pending obligations at the split and actual terminal drain."""
import argparse
import json
from pathlib import Path
import read_horizon as c
from read_horizon import HERE,check
import retained as p
from retained import S


def interval(trace,start,end,period):
    planned=[trace[j][14]-10*S-j*period for j in range(start,end)]
    sent=[r[14]-r[8]for r in trace[start:end]]
    bind=[r[8]-r[7]for r in trace[start:end]]
    return dict(blocks=len(planned),peak=max(planned),late=sum(z>6*S for z in planned),
                peak_after_release=max(sent),release_late=sum(z>6*S for z in sent),
                last=planned[-1],binding=max(bind),over=sum(v>S for v in bind))


def one(row):
    name,k,ms,bill,x,_=row
    t=x["tail"]
    trace=t["trace"]
    n=len(trace)
    period=x["cadence"]
    check(n in (80,160)and k==120 and len(x["rows"])==128 and x["cadence"]==ms*10**6,
          "fixed prefix")
    h=t["switches"]
    m=len(h)
    check(n==16*m and sum(r["walked"]for r in h)==8*m*m-m,"triangular replay")
    record,storage=p.audit(x)
    check(len(record)==n*5//4 and len(set(a["origin"]for a in record))==n*5//8,"requests")
    first=interval(trace,0,80,period)
    second=interval(trace,80,n,period)if n>80 else None
    startup=x["rows"][-1][-1]
    blocks=interval(trace,0,n,period)
    boundary=10*S+80*period
    split=dict(previous_pending=sum(r[14]>boundary for r in trace[:80]),
               previous_unsent=sum(r[8]>boundary for r in trace[:80]),
               reader_behind=max(0,trace[79][14]-boundary),
               outstanding_due=sum(r["origin"]<=208 and r["due"]<=boundary<r["end"]for r in record),
               future_demand=sum(r["origin"]<=208 and boundary<r["due"]for r in record))
    read=sorted(r["end"]for r in record)
    check(t["served"]>max(read[-1],trace[-1][14]) and t["served"]>trace[-1][8]+8*S,
          "observed tail")
    output=dict(name=name,period_ms=ms,heights=n,cpu=bill["process_cpu_ns"],
                wall=bill["elapsed_ns"],peak=bill["service_peak_bytes"],
                startup=startup,projection="measured service only",first=first,second=second,
                overall=blocks,split=split,first_ok=startup<=6*S and first["late"]==first["over"]==0,
                combined=startup<=6*S and blocks["late"]==blocks["over"]==0,
                handoffs=m,packets=sum(y["walked"]for y in h),
                parent_bytes=sum(y["read_total"]for y in h),
                checkpoint=sum(y["bytes"]for y in h),backups=sum(y["copy_bytes"]for y in h),
                post_blocks_ns=t["served"]-trace[-1][14],total_live_ns=t["served"]-10*S,
                beyond_last_period_ns=max(0,t["served"]-(10*S+period*n)),
                last_response_ns=read[-1],unique_confirmations=n*160,
                queries=p.summary(record),**storage)
    check(output["unique_confirmations"]==trace[-1][15],"logical confirmations")
    return output


def report(rows):
    return dict(trials=[one(row)for row in rows],qualification="HOLD_NO_GO",production=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder",type=Path,default=HERE/"observations")
    a=parser.parse_args()
    print(json.dumps(report(c.collect(a.folder)),sort_keys=True,separators=(",",":")))
