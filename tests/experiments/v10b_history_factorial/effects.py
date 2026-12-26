"""Balanced within-round cache contrasts. Only the two complete histories enter timings."""
import argparse
import json
from statistics import median
from pathlib import Path

from verify_raw import HERE, check, expected, records

LABELS=("records","packets","both_records_packets","deltas",
        "both_records_deltas","both_packets_deltas","three_way")


def sign(mask,subset):
    value=1
    for bit in (1,2,4):
        if bit&subset:
            value*=1 if mask&bit else -1
    return value


def contrasts(y):
    check(set(y)==set(range(8)),"one duration for each treatment")
    # Numerators in ns before division by four. Verify exact inverse.
    v=[sum(sign(m,k)*y[m] for m in range(8)) for k in range(8)]
    check(4*(y[7]-y[0])==v[1]+v[2]+v[4]+v[7],"odd contrasts recover endpoint difference")
    for m in range(8):
        check(sum(sign(m,k)*v[k] for k in range(8))==8*y[m],"inverse")
    return v


def duration(values):
    return round(median(values)/1e6,6)


def detail(trials,clock):
    # Outer wall and calling-thread CPU occupy fields 4 and 5.
    current=[{k:v[clock] for k,v in trial.items()} for trial in trials]
    effects=[contrasts(y) for y in current]
    out={}
    for subset,label in enumerate(LABELS,1):
        delta=[v[subset]/4 for v in effects]
        result=dict(median_ms=duration(delta),positive=sum(t>0 for t in delta))
        if subset in (1,2,4):
            location={1:14,2:17,4:20}[subset]+clock-4
            own=[{k:v[-1][location] for k,v in trial.items()} for trial in trials]
            result["own_stage_median_ms"]=duration([contrasts(y)[subset]/4 for y in own])
            result["round_ms"]=[round(t/1e6,6) for t in delta]
        out[label]=result
    inside={}
    for k,index in (("records",14),("packets",17),("deltas",20)):
        nested=[t[0][-1][index+clock-4] for t in trials]
        inside[k]=dict(median_ms=duration(nested),
                       median_share=round(median(x/y[0] for x,y in zip(nested,current,strict=True)),7))
    ratios=[y[7]/y[0] for y in current]
    return dict(all_retained_ms=duration([y[0] for y in current]),
                all_cleared_ms=duration([y[7] for y in current]),
                cleared_over_retained=round(median(ratios),6),
                cleared_higher=sum(t>1 for t in ratios),contrasts=out,retained_stages=inside)


def summary(folder):
    values={}
    for batch,n,groups in records(folder):
        if n==16:
            check(len(groups[16])==1,"smoke omitted from main estimator")
            continue
        result={}
        for h,rounds in sorted(groups.items()):
            check(list(rounds)==list(range(8)),"complete rotations")
            trial=[rounds[i] for i in range(8)]
            model=expected(h,batch)
            fields=dict(callbacks=trial[0][0][6],retained_pool_state=trial[0][0][7],
                        logical_bytes=[trial[0][0][-1][i] for i in (0,3,7)],
                        additional_computations=[a-b for a,b in zip(model["warm"],model["cold"],strict=True)])
            fields["wall"]=detail(trial,4)
            fields["thread"]=detail(trial,5)
            result[str(h)]=fields
        values[str(batch)]=result
    return dict(loads=values,timed_walks=512,smoke_walks=8,replicates_per_cell=8)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,nargs="?",default=HERE/"observations")
    print(json.dumps(summary(parser.parse_args().folder),indent=1,sort_keys=True))
