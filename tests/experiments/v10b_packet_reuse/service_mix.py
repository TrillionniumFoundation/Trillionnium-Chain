"""Account once for disjoint costs, decode work, deadlines and exact sufficient inequalities."""
import argparse
from itertools import permutations
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
PREVIOUS=HERE.parent/"v10b_record_handoff"
sys.path.insert(0,str(PREVIOUS))
import effects as prior
import frontier as bound
import settlement as clocks
sys.path.insert(0,str(HERE))
import verify_view as p
from verify_view import check,compact,a

FIELDS=p.v.prior.FIELDS
CLOCKS=("record","packet","delta","commit","remaining")
GROUPS=("dense","wider")


def phase(raw,elapsed,j):
    keys=("record_wall_ns","packet_wall_ns","delta_wall_ns",
          ("admission_persistence_wall_ns","atomic_wall_ns")[j])
    obs=[raw[FIELDS.index(k)] for k in keys]
    residual=elapsed-sum(obs)
    check(residual>=0,"exclusive nonnegative wall")
    return dict(zip(CLOCKS,[*obs,residual],strict=True))


def intervals(x):
    rows,ready,costs,ages=prior.trace(x)
    result=[]
    for row,meter,w in zip(rows,x["tail"]["meters"],costs,strict=True):
        actual=prior.w.decomposition([row],[w])
        items=[]
        for j,k in enumerate(("admit","activate")):
            items.append(phase(meter[3+j],actual[k],j))
        outside=sum(actual[k] for k in ("dispatch","decode_target","state_and_confirm","postcheck_and_switch"))
        inner={k:items[0][k]+items[1][k] for k in CLOCKS}
        check(sum(inner.values())+outside==w,"one service per step")
        result.append(dict(**inner,outside=outside))
    return x["rows"][-1][-1],ready,costs,result


def total(x,start=0,end=None):
    rows,ready,costs,ages=prior.trace(x)
    selection=slice(start,end)
    r=rows[selection]
    m=x["tail"]["meters"][selection]
    w=costs[selection]
    steps=prior.w.decomposition(r,w)
    owners={}
    for j,k in enumerate(("admit","activate")):
        parts=[phase(z[3+j],s[11+j]-s[10+j],j) for s,z in zip(r,m,strict=True)]
        owners[k]={n:sum(q[n] for q in parts) for n in CLOCKS}
        check(sum(owners[k].values())==steps[k],"disjoint owner time")
    merged={k:owners["admit"][k]+owners["activate"][k] for k in CLOCKS}
    merged["outside"]=sum(w)-steps["admit"]-steps["activate"]
    check(sum(merged.values())==sum(w),"partition whole service")
    count=lambda name:sum(t[FIELDS.index(name)] for z in m for t in z[3:5])
    calls={key:count(key) for key in ("packet_computations","packet_hits","packet_calls","packet_bytes_observed",
          "record_computations","record_calls","delta_rows_observed","verify_history_calls","verify_history_wall_ns")}
    return dict(first=r[0][0],last=r[-1][0],whole_ns=sum(w),external_ns=steps,phase_ns=owners,
                disjoint_ns=merged,counts=calls)


def rate(count,span):
    return round(count*prior.SECOND/span,6)


def assess(x,ends):
    t=x["tail"]
    plans=[u[0] for u,tick in t["bookings"]]
    ages=[e-r for e,r in zip(ends,plans,strict=True)]
    positives=[sum(a[4] for a in row[16] if a[3]) for row in t["trace"]]
    late=sum(z>prior.b.D for z in ages)
    timely=sum(n for n,z in zip(positives,ages,strict=True) if z<=prior.b.D)
    span=ends[-1]-plans[0]
    return dict(over6=late,over8=sum(z>8*prior.SECOND for z in ages),
                timely=timely,late_positive=sum(positives)-timely,span_ns=span,timely_per_s=rate(timely,span))


def projections(x):
    initial,ready,service,items=intervals(x)
    plans=[q[0] for q,tick in x["tail"]["bookings"]]
    truth=[r[14] for r in x["tail"]["trace"]]
    out={}
    for keys in [(),("record",),("packet",),("record","packet"),("record","commit"),
                 ("record","delta"),("packet","delta"),("commit","packet"),("record","packet","delta")]:
        removed=[sum(r[k] for k in keys) for r in items]
        left=[c-n for c,n in zip(service,removed,strict=True)]
        end=bound.finish(initial,ready,left,removed,0,1)
        if not keys:
            check(end==truth,"actual trajectory")
        out["+".join(keys) or "observed"]=assess(x,end)
    thresholds={}
    packet=[r["packet"] for r in items]
    for label,excluding in (("measured_record",False),("ideal_record",True)):
        fixed=[s-r["packet"]-(r["record"] if excluding else 0) for s,r in zip(service,items,strict=True)]
        thresholds[label]=bound.limit(initial,ready,fixed,packet,[q+prior.b.D for q in plans])
        thresholds[label]["packet_ns"]=thresholds[label].pop("record_ns")
    return dict(zero_cost=out,packet_scale=thresholds)


def starting_point():
    raw,x,meta=prior.p.recover(PREVIOUS/"observations","dense_plain")
    evidence=bound.study(x)["plan"]["6"]
    check(evidence["late_at_1"]==145 and evidence["late_at_0"]==110 and
          evidence["positive_late_at_0"]==17920,"reproduce the 110 late-step starting point")
    j,i=[evidence["ceiling"][k] for k in ("start_index","end_index")]
    proof=total(x,j,i+1)
    measured=total(x)
    check(proof["whole_ns"]-proof["disjoint_ns"]["record"]==evidence["ceiling"]["fixed_ns"],
          "unchanged residual interval")
    result=projections(x)
    check(result["zero_cost"]["record"]["over6"]==110,"independent record subtraction")
    return dict(prior_sha256=p.digest(raw),prior=measured,witness=proof,
                witness_record=evidence,projections=result)



def activity(x,m):
    t=x["tail"]
    n=len(t["trace"])
    complete=total(x)
    mode=a.STAGES[m["stage"]][-1]
    periodic=[total(x,i,i+n//4) for i in range(0,n,n//4)]
    for component in ("external_ns","disjoint_ns","counts"):
        for key,k in complete[component].items():
            check(sum(part[component][key] for part in periodic)==k,"coverage of all four periods")
    rss=[z[2] for z in t["meters"]]+[t["peak"]]
    grouped=[]
    for j in range(2):
        u=[sum(z[j][i] for z in t["meters"]) for i in range(5)]
        packets,transactions,body,proof,shadow=u
        loaded=transactions//256
        check(loaded<=packets,"fixed loaded blocks")
        # 256 leaf labels and 255 two-child labels become one each
        # on every loaded packet. Empty packets have one unchanged tag.
        grouped.append(dict(packets=packets,loaded=loaded,transactions=transactions,
                            payload_bytes=body,proof_bytes=proof,shadow_reparses=shadow,
                            projected_view_descriptors=transactions,
                            omitted_payload_copies=(transactions+packets if mode==1 else 0),
                            omitted_payload_bytes=(body+proof if mode==1 else 0),
                            omitted_label_formats=(509*loaded if mode==1 else 0)))
    total_view={k:sum(d[k] for d in grouped) for k in grouped[0]}
    check(not mode or total_view["packets"]==complete["counts"]["packet_computations"],"full projection")
    return dict(total=complete,periods=periodic,view_by_phase=grouped,view_total=total_view,
                peak_rss_kib=max(rss),last_rss_sample_kib=rss[-1],mode=mode,
                prefix_wall_ns=x["rows"][-1][-1],timing=prior.measure(x,m),clocks=clocks.study(x),
                projections=projections(x))


def compare(data,group):
    old,view=[data[group+"_"+k][0] for k in ("plain","view")]
    check([w[0][0] for w in old["tail"]["bookings"]]==[w[0][0] for w in view["tail"]["bookings"]],
          "identical release plans")
    arms=(old,view)
    sources=[intervals(q) for q in arms]
    choices=[]
    for start in range(2):
        for packet in range(2):
            for commit in range(2):
                for other in range(2):
                    initial,ready=sources[start][:2]
                    cost=[q-p["packet"]-p["commit"]+u["packet"]+v["commit"] for q,p,u,v in
                          zip(sources[other][2],sources[other][3],sources[packet][3],sources[commit][3],strict=True)]
                    end=bound.finish(initial,ready,cost,[0]*len(cost),0,1)
                    measured=start==other==packet==commit
                    if measured:
                        check(end==[r[14] for r in arms[start]["tail"]["trace"]],"diagonal reproduction")
                    choices.append(dict(start=start,packet=packet,commit=commit,other=other,
                                        measured=measured,**assess(old,end)))
    return choices


def allocation(cases):
    # An exact decomposition of a four-factor trace comparison, with no
    # assumption that the counterfactual trajectories are physically separable.
    dimensions=("start","packet","commit","other")
    table={tuple(row[k] for k in dimensions):row for row in cases}
    check(len(table)==16,"complete assignment")
    paths=list(permutations(range(4)))
    result={}
    for key in ("over6","timely","span_ns","late_positive"):
        total=table[(1,1,1,1)][key]-table[(0,0,0,0)][key]
        ranges={k:[] for k in dimensions}
        for path in paths:
            state=[0]*4
            for axis in path:
                old=table[tuple(state)][key]
                state[axis]=1
                ranges[dimensions[axis]].append(table[tuple(state)][key]-old)
        check(sum(sum(v) for v in ranges.values())==total*len(paths),"telescoping effects")
        result[key]=dict(full_difference=total,orders=len(paths),components={
            name:dict(sum_over_orders=sum(v),minimum=min(v),maximum=max(v))
            for name,v in ranges.items()})
    return result


def reports(folder):
    data=p.read(folder)
    runs={name:activity(x,m) for name,(x,m) in data.items()}
    sets={}
    for key in ("periods","projections","clocks"):
        sets[key]={name:value.pop(key) for name,value in runs.items()}
    sets["summary"]=runs
    sets["contrasts"]={group:compare(data,group) for group in GROUPS}
    sets["allocation"]={group:allocation(cases) for group,cases in sets["contrasts"].items()}
    sets["starting_point"]=starting_point()
    return {k:compact(v) for k,v in sets.items()}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,nargs="?",default=HERE/"observations")
    parser.add_argument("--table",default="summary")
    args=parser.parse_args()
    sys.stdout.buffer.write(reports(args.folder)[args.table])
