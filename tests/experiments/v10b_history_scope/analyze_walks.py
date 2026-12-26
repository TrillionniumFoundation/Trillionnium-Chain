"""Original walk overlap, mandatory observed work and isolated extraction timings."""
import argparse
from pathlib import Path
from statistics import median
import sys

import verify_scope as v
from verify_scope import a,check,compact

LABELS=("record","block","parent","delta")
OBS=("scope","enabled","consumed","nominated","gates_before","iterations","progress",
     "records","blocks","parents","delta","genesis","record_bytes","packet_bytes","delta_bytes",
     "observed_ns","matched","gates","eligible","consumed_gates")
COST=OBS[5:16]


def project(frame):
    return dict(zip(OBS,frame,strict=True))


def fold(rows):
    return {k:sum(q[k] for q in rows) for k in COST}


def role_table(triples):
    names=("publication","old_active","new_active")
    roles={}
    for index,key in enumerate(names):
        fields=[t[index] for t in triples]
        counts={}
        for q in fields:
            tag=(int(q["scope"]!=0),q["enabled"],q["consumed"],q["nominated"])
            counts[tag]=counts.get(tag,0)+1
        roles[key]=dict(cost=fold(fields),flags=[[*k,n] for k,n in sorted(counts.items())],
                        gates_before=sum(q["gates_before"] for q in fields),
                        gates_after=sum(q["gates"]-q["gates_before"] for q in fields),
                        maximum_ineligible=max(q["gates"]-q["eligible"] for q in fields))
    return roles


def scope(x):
    readings=x["tail"]["meters"]
    if not readings[0][0]:
        return None
    triples=[tuple(map(project,(r[0][0],r[0][1],r[1][0]))) for r in readings]
    positive=separate=compared=eligible=0
    for first,second,third in triples:
        same=first["scope"]>0 and first["scope"]==second["scope"]
        positive+=same
        separate+=same and third["scope"]>0 and third["scope"]!=second["scope"]
        if same:
            check(first["gates"]==second["gates"] and first["eligible"]==second["eligible"],
                  "same observations of this scope")
        eligible+=same and first["enabled"] and second["enabled"] and first["eligible"]==first["gates"] and (
            first["gates_before"]<second["gates_before"]<second["gates"])
        compared+=second["matched"]
    roles=role_table(triples)
    full=fold([q for row in triples for q in row])
    overlap=roles["old_active"]["cost"]
    fractions={k:round(overlap[k]/full[k],9) for k in COST if k!="observed_ns" and full[k]}
    check(compared==sum(overlap[k] for k in OBS[5:12]),"all compared events")
    heights=[r[0] for r in x["tail"]["trace"]]
    check(full["iterations"]==sum(3*h+2 for h in heights) and overlap["iterations"]==sum(heights),
          "three exact walk lengths")
    check(full["records"]==sum(6*h+1 for h in heights) and overlap["records"]==sum(2*h-1 for h in heights),
          "parent lookups and self reads")
    check(overlap["packet_bytes"]==sum(v.volume(h-1) for h in heights),"duplicated packet volume")
    return dict(same_admission_scope=positive,bracketed_and_eligible=eligible,
                distinct_activation_scope=separate,exact_compared_events=compared,
                role=roles,combined=full,overlap_share=fractions)


def owners(x,m):
    t=x["tail"]
    cuts=t["meters"]
    all_fields=v.v.prior.FIELDS
    sums={}
    for j,phase in enumerate(("admit","activate")):
        chosen=("record_calls","record_bytes_observed","packet_calls","packet_bytes_observed",
                "delta_rows_observed","verify_history_calls","verify_history_wall_ns",
                "admission_persistence_calls","atomic_calls")
        sums[phase]={k:sum(r[j+3][all_fields.index(k)] for r in cuts) for k in chosen}
    return dict(rows=len(cuts),first=t["trace"][0][0],last=t["trace"][-1][0],
                positive=t["trace"][-1][15],recovered=t["distinct"],handover_count=len(t["progress"]),
                native=sums,scope=scope(x),extract_ns=t["extract_ns"],checked_ns=t["checked"],
                process_cpu_ns=m["runs"][0]["cpu_ns"],process_wall_ns=m["runs"][0]["wall_ns"],
                rss_kib=max([t["peak"]]+[r[2] for r in cuts]))


def table(x):
    tail=x["tail"]
    count=v.extraction(tail)
    out={}
    full={width:[0]*6 for width in (1,8,32)}
    for j,label in enumerate(LABELS):
        scanned={}
        series={}
        for width in full:
            subset=[r for r in tail["extracts"] if r[0]==j and r[3]==width]
            check(len(subset)==6 and [r[1] for r in subset]==list(range(6)),"complete rotations")
            values=[r[7] for r in subset]
            series[width]=values
            full[width]=[l+r for l,r in zip(full[width],values,strict=True)]
            scanned[width]=dict(key_positions=subset[0][4],queries=subset[0][5],typed_rows=count[j])
        out[label]=compare(series,scanned)
    totals={key:{name:sum(out[label][key][name] for label in LABELS)
                 for name in ("queries","typed_rows","key_positions")} for key in full}
    out["summed"]=compare(full,totals)
    return out


def compare(series,counts):
    result={}
    for width,vv in series.items():
        base=series[1]
        result[width]=dict(**counts[width],samples_ns=vv,median_ns_x2=int(2*median(vv)),sum_ns=sum(vv),
                           wins=sum(b>a for a,b in zip(vv,base,strict=True)),
                           total_ratio=round(sum(vv)/sum(base),9),
                           paired_median_ratio=round(median(a/b for a,b in zip(vv,base,strict=True)),9))
    return result


def reports(folder):
    runs=v.read(folder)
    totals={name:owners(x,m) for name,(x,m) in runs.items()}
    extraction={name:table(x) for name,(x,m) in runs.items()}
    return {"summary":compact(totals),"extraction":compact(extraction)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",nargs="?",type=Path,default=a.HERE/"observations")
    parser.add_argument("--table",choices=("summary","extraction"),default="summary")
    args=parser.parse_args()
    sys.stdout.buffer.write(reports(args.folder)[args.table])
