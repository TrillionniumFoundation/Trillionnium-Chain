"""Compute paired whole-run totals and matched retained-history walk ratios."""
import argparse
from pathlib import Path
from statistics import median
import sys

import verify_layout as v

BOTH=("rowid","keyed")
COMMIT=("admission_persistence","atomic","reorg_step","reorg_termination")
WALKS={"walk_wall":lambda x:x[4],"walk_cpu":lambda x:x[5],
       "delta_wall":lambda x:x[10][20],"delta_cpu":lambda x:x[10][21]}


def stats(info,sample):
    rows=sample["rows"]
    phases=[phase for point in sample["probes"] for phase in point[2:4]]
    def total(key):
        i=v.prior.FIELDS.index(key)
        return sum(p[i] for p in phases)
    totals={
        "receiver":sum(x[5]+x[6] for x in rows),
        "producer_legacy":sum(x[2]+x[3] for x in rows),
        "producer_make":sum(x[1] for x in rows),
        "admit":sum(x[5] for x in rows),"activate":sum(x[6] for x in rows),
        "insert_loop":sum(t for _,t in info["inserts"]),
        "delta":total("delta_wall_ns"),"history":total("verify_history_wall_ns"),
        "sql_commits":sum(total(k+"_wall_ns") for k in COMMIT),
        "close_receiver":info["receiver_close"],"reopen_receiver":info["receiver_reopen"],
        "requery_receiver":sample["requery"][1],
        "online_fixture":sample["online"]}
    totals["outside_delta"]=totals["receiver"]-totals["delta"]
    counts={"transactions":sample["confirmed"],"inserted":info["rows"],
            "observed_delta_rows":total("delta_rows_observed"),
            "observed_delta_payload":total("delta_payload_bytes_observed"),
            "calls":{key:total(key+"_calls") for key in ("delta","verify_history",*COMMIT)}}
    return totals,counts


def pages(info):
    meta=info["final"]
    _,initial,free0=info["initial"]
    size,count,free=meta["sizes"]
    result={"size":size,"initial_used":initial-free0,"total":count,"free":free,
            "used":count-free,"used_growth":count-free-initial+free0}
    if meta["dbstat"]:
        by_object={}
        for name,kind,n,size,payload,unused in meta["pages"]:
            by_object[name]=by_object.get(name,0)+n
        result.update(delta_pages=sum(by_object.values()),objects=by_object,
                      delta_payload_bytes=sum(x[4] for x in meta["pages"]),
                      delta_unused_bytes=sum(x[5] for x in meta["pages"]))
    return result


def ms(n):
    return round(n/1e6,7)


def comparison(x,y):
    # Always keyed / rowid on the same transfer load and process pair.
    return [ms(x),ms(y),round(y/x,6)]


def walks(data,h,mask):
    observed=[t[2] for t in data]
    out={}
    for name,fn in WALKS.items():
        x,y=[[fn(arm[h,r,mask]) for r in range(8)] for arm in observed]
        ratios=[b/a for a,b in zip(x,y,strict=True)]
        out[name]=[ms(median(x)),ms(median(y)),round(median(ratios),6),
                   sum(z<1 for z in ratios),round(min(ratios),6),round(max(ratios),6)]
    return out


def report(folder):
    trials=v.read(folder)
    output={"layouts":BOTH,"timing_fields":["rowid_ms","keyed_ms","ratio_keyed_over_rowid"],
            "walk_fields":["rowid_median_ms","keyed_median_ms","median_paired_ratio",
                           "keyed_lower_count","min_ratio","max_ratio"],"groups":{}}
    for b in (64,256):
        for pair in range(2):
            arms={k[-1]:z for k,z in trials.items() if k[1:4]==(b,128,pair)}
            data=[arms[layout] for layout in BOTH]
            (x,c),(y,d)=[stats(i,s) for i,s,t in data]
            v.check(c==d and all(z>0 for z in [*x.values(),*y.values()]),"same run counts")
            result={"counts":c,"timing":{k:comparison(x[k],y[k]) for k in x},
                    "pages":{layout:pages(arms[layout][0]) for layout in BOTH},
                    "walks":{f"{h}-{name}":walks(data,h,toggle) for h in (48,128)
                             for toggle,name in ((0,"warm"),(4,"cleared"))}}
            saved=x["delta"]-y["delta"]
            extra=y["outside_delta"]-x["outside_delta"]
            gain=x["receiver"]-y["receiver"]
            v.check(saved-extra==gain,"exact wall decomposition")
            result["receiver_difference_ms"]={"delta_saved":ms(saved),"outside_delta_extra":ms(extra),
                                              "net_saved":ms(gain)}
            output["groups"][f"{b}-{pair}"]=result
    return v.prior.CALLER.compact(output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,nargs="?",default=v.HERE/"observations")
    sys.stdout.buffer.write(report(parser.parse_args().folder))
