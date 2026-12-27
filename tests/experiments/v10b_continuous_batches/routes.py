"""Price the complete finite services and bracket the first fresh positive response."""
from pathlib import Path
import json
import argparse

import collect_batches as b
from collect_batches import check,HERE,S
import release_rate as rates


def spread(values):
    seq=sorted(values)
    check(seq and min(seq)>=0,"nonnegative spans")
    return dict(minimum=seq[0],median_low=seq[(len(seq)-1)//2],p95=seq[(95*len(seq)-1)//100],
                maximum=seq[-1],sum=sum(seq))


def measure(row,dense):
    name,keep,ms,bill,x,_=row
    n=len(x["rows"])
    t=x["tail"]
    last=t["trace"][-1][0]
    trace={r[0]:r for r in t["trace"]}
    version=b.H.history(n,256)
    control=b.c.release_queries
    events=(b.queries if dense else control)(x,n,last,version["timestamp"])
    marks=[r for r in t["clocks"]if r[0]in ("read-start","read-finish")]
    check(len(marks)==2*len(events),"event count")
    observed={}
    for i,ev in enumerate(events):
        if ev["role"]!="active":
            continue
        origin=ev["origin"]
        h=ev["h"]
        lo,hi=marks[i*2:i*2+2]
        check(lo[1]==hi[1]==h and lo[3]<hi[2],"wall samples")
        depth=h-origin
        check(depth in (5,6)and ev["confirmed"]==(depth==6),"boundary depth")
        if depth==5:
            check(origin not in observed,"first negative")
            observed[origin]=None
        else:
            check(origin in observed and observed[origin]is None,"one first positive")
            a=trace[origin]
            birth_start,birth_end,ready=a[6:9]
            check(birth_start<birth_end<ready<lo[2]<=lo[3]<hi[2]<=hi[3]<=trace[h][13],"causal clocks")
            due=rates.ideal(origin-n,ms*10**6)["due"]
            observed[origin]=dict(min_from_creation=hi[2]-birth_end,max_from_creation=hi[3]-birth_start,
                                  from_release_plan=hi[3]-due,from_packet=hi[3]-ready,
                                  finish_offset=hi[3],response_bytes=ev["bytes"])
    origins=[h for h,r in trace.items() if r[2]>49508]
    check(list(observed)==origins and all(observed.values()),"all positive batches")
    per=len(origins)*256
    result=rates.trial(row)
    check(result["confirmed"]==per and n==128 and keep==120,"active batches")
    blocks=last-n
    expected=(blocks-6 if dense else 10*blocks//16)
    check(len(origins)==expected,"tail occupancy")
    delivered=list(observed.values())
    measured={key:spread([o[key]for o in delivered])for key in delivered[0]}
    active_time=trace[last][14]
    check(0<delivered[-1]["finish_offset"]<=active_time<t["checked"]<bill["elapsed_ns"],"tail within job")
    check(all(r["min_from_creation"]<=r["max_from_creation"]for r in delivered),"bracket")
    tx_s=lambda ns:round(per*S/ns,8)
    terminal=rates.ideal(blocks,ms*10**6)["due"]
    return dict(name=name,dense=dense,blocks=blocks,batches=len(origins),unique_transfers=per,
                eligible_in_horizon=blocks-6,period_ms=ms,handoffs=len(t["switches"]),
                counts=dict(fresh=len(events),equal_time=sum(z["actual"]==z["control"]for z in events),
                            calls_to_admit_or_activate=result["call_argument_checks"],
                            positive_at_6=len(delivered),over_6s_from_creation=sum(z["min_from_creation"]>6*S for z in delivered),
                            over_60s_from_creation=sum(z["min_from_creation"]>60*S for z in delivered),
                            at_most_60s_from_creation=sum(z["max_from_creation"]<=60*S for z in delivered)),
                clocks_ns=measured,resources=bill,service_done_ns=active_time,after_recheck_ns=t["checked"],
                release_calendar_ns=terminal,tx_per_second=dict(planned=tx_s(terminal),live=tx_s(active_time),
                with_reopens=tx_s(t["checked"]),whole_run=tx_s(bill["elapsed_ns"]),
                group_cpu=tx_s(bill["service_cpu_us"]*1000)),
                packet_bytes=sum(r[2]for r in trace.values()),all_fresh_response_bytes=sum(e["bytes"]for e in events),
                whole_fresh_ns=sum(z["elapsed"]for z in events),phases=result["phases"],combined=result["combined"],
                startup=result["startup"],ideal_misses=result["ideal_misses"])


def report(folder):
    prev=b.c.collect(b.c.HERE/"observations")
    old=[measure(r,False)for r in prev[2:]]
    cur=[measure(r,True)for r in b.collect(folder)]
    pairs=[]
    for target in cur[1:]:
        baseline=next(k for k in old if k["period_ms"]==target["period_ms"])
        a,z=baseline,target
        check(a["blocks"]==z["blocks"]==80 and a["handoffs"]==z["handoffs"]==5,"same horizon")
        check(z["unique_transfers"]-a["unique_transfers"]==6144 and
              z["packet_bytes"]-a["packet_bytes"]==6144*201,"increment")
        pairs.append(dict(previous=a["name"],now=z["name"],period_ms=z["period_ms"],extra=6144,
                          change_in_fresh_response_bytes=z["all_fresh_response_bytes"]-a["all_fresh_response_bytes"],
                          change_in_elapsed_ns=z["resources"]["elapsed_ns"]-a["resources"]["elapsed_ns"],
                          change_in_group_cpu_us=z["resources"]["service_cpu_us"]-a["resources"]["service_cpu_us"],
                          relative={k:round(z["tx_per_second"][k]/v,6)for k,v in a["tx_per_second"].items()}))
    return dict(previous=old,trials=cur,comparisons=pairs,production=False,qualification="HOLD_NO_GO")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder",type=Path,default=HERE/"observations")
    print(json.dumps(report(p.parse_args().folder),separators=(",",":"),sort_keys=True))
