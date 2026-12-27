"""Report measured handovers and planned timing, then recompute original participation."""
import argparse
import json
from pathlib import Path
import observe as o
from observe import HERE,check,read
import successive as s
S=10**9


def costs(rows):
    out=[]
    for label,_,_,charge,x,_ in rows[2:]:
        trace=x["tail"]["trace"]
        cuts=x["tail"]["switches"]
        delays=[z[14]-10*S-j*S for j,z in enumerate(trace)]
        bound=[z[8]-z[7] for z in trace]
        switches=[c["times"][-1]-c["times"][0]for c in cuts]
        gaps=[c["times"][-1]-c["times"][1]for c in cuts]
        reb=[c["restored"]-c["times"][3] for c in cuts]
        turns=[bound[6+j*16]for j in range(5)]
        open_ns=x["rows"][-1][-1]
        k=x["tail"]["mode"]
        extractions=5*(5 if k=="reuse" else 7)
        row=dict(label=label,mode=k,exported_replies=35,additional_native_producer_calls=extractions,
                 startup=open_ns,wall=charge["elapsed_ns"],cpu=charge["process_cpu_ns"],
                 peak=charge["service_peak_bytes"],binding=max(bound),cut_binding=sum(turns),
                 switch=sum(switches),longest_gap=max(gaps),restore=sum(reb),worst=max(delays),
                 misses=sum(z>6*S for z in delays),peak_position=delays.index(max(delays)),
                 scheduled_ok=max(open_ns,max(delays))<=6*S,eligible=max(bound)<=S,
                 walk_count=sum(c["walked"]for c in cuts),wire_bytes=sum(c["read_total"]for c in cuts),
                 checkpoint_bytes=sum(c["bytes"]for c in cuts))
        check(row["walk_count"]==195 and row["wire_bytes"]==16600620 and
              row["checkpoint_bytes"]==20189005 and len(delays)==80,"fixed workload")
        out.append(row)
    return out


def paired(rows):
    pairs=[]
    for a,b in zip(rows[::2],rows[1::2],strict=True):
        first,second=(a,b)if a["mode"]=="repeat"else (b,a)
        check(first["mode"]=="repeat" and second["mode"]=="reuse","matched pair")
        diff={k:second[k]-first[k]for k in
              ("wall","cpu","peak","binding","cut_binding","switch","longest_gap","restore","worst","misses")}
        pairs.append(dict(first=a["mode"],repeat=first["label"],reuse=second["label"],reuse_minus_repeat=diff))
    return pairs


def full(rows,source=None):
    measure=costs(rows)
    previous=s.report(rows,source)
    for r,f in zip(measure,previous["trials"],strict=True):
        check(r["label"]==f["id"]and r["binding"]==f["max_binding_ns"]and r["worst"]==f["worst_due"]
              and r["startup"]==f["plan"]["b_ns"]and r["misses"]==f["plan"]["budgets"][0]["misses"]
              and r["switch"]==f["total_switch_ns"]and r["longest_gap"]==f["largest_gap_ns"],"two readers")
        check(all((not r["eligible"])==v.get("gamma_exceeded",False)for _,_,v in f["members"]),"gamma")
    return dict(observed=measure,paired=paired(measure),projections=previous,
                production=False,qualification="HOLD_NO_GO")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--folder",type=Path,default=HERE/"observations")
    a=p.parse_args()
    print(json.dumps(full(o.collect(a.folder),a.source),sort_keys=True,separators=(",",":")))
