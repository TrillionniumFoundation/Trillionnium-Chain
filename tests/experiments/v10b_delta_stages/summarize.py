"""Summarize matched native, copy, timed and empty-timer trials. No speedup model."""
import argparse
from pathlib import Path
from statistics import median

import verify_delta as v

GROUPS={"sql":(0,1,2),"json":(3,4),"pool":(5,8,10,11),"leaf":(6,),"tree":(7,9)}
ARMS=("native","copy","timed","empty")
MEASURES={"walk_wall":lambda x:x[4],"walk_thread_cpu":lambda x:x[5],
          "delta_wall":lambda x:x[10][20],"delta_thread_cpu":lambda x:x[10][21]}


def ms(ns):
    return round(median(ns)/1e6,7)


def paired(x,y):
    # A ratio of measurements in the SAME round, preserving all signs.
    r=[a/b for a,b in zip(x,y,strict=True)]
    return [round(z,5) for z in (median(r),min(r),max(r))]


def regions(timed,empty,indices):
    a=[sum(x[11][1][i] for i in indices) for x in timed]
    b=[sum(x[11][1][i] for i in indices) for x in empty]
    total=[x[10][20] for x in timed]
    offset=[x-y for x,y in zip(a,b,strict=True)]
    return [ms(a),ms(b),ms(offset),*paired(a,total)]


def group(rounds,toggle):
    trials=[[r[toggle+mode] for r in rounds.values()] for mode in range(4)]
    native,_,timed,empty=trials
    delta=native[0][10]
    result={"rows_hits_misses": [delta[k] for k in (6,8,9)],"present":timed[0][11][0][3],
            "sample_pairs":len(native),"calls":timed[0][11][0],"clocks":{}}
    for name,key in MEASURES.items():
        x=[[key(t) for t in arm] for arm in trials]
        result["clocks"][name]={
            "median_ms":[ms(a) for a in x],
            "copy_over_native":paired(x[1],x[0]),
            "timed_over_copy":paired(x[2],x[1]),
            "empty_over_copy":paired(x[3],x[1]),
            "timed_over_native":paired(x[2],x[0])}
    original_wall=[x[4] for x in native]
    original_delta=[x[10][20] for x in native]
    other=[x-y for x,y in zip(original_wall,original_delta,strict=True)]
    result["native_delta_fraction"]=paired(original_delta,original_wall)
    result["native_other_median_ms"]=ms(other)
    result["regions"]={name:regions(timed,empty,[i]) for i,name in enumerate(v.FIELDS)}
    result["categories"]={name:regions(timed,empty,ii) for name,ii in GROUPS.items()}
    result["all_intervals"]=regions(timed,empty,range(len(v.FIELDS)))
    result["unassigned_ms"]=ms(t[10][20]-sum(t[11][1]) for t in timed)
    result["unassigned_fraction"]=paired([t[10][20]-sum(t[11][1]) for t in timed],
                                         [t[10][20] for t in timed])
    return result


def report(folder):
    output={"arms":list(ARMS),"ratio_fields":["median","min","max"],
            "regions_fields":["timed_median_ms","empty_median_ms","paired_difference_median_ms",
                              "timed_fraction_median","timed_fraction_min","timed_fraction_max"],
            "fields":list(v.FIELDS),"category_indices":GROUPS,"groups":{}}
    output["clear_vs_warm"]={}
    for batch,n,groups in v.read(folder):
        if n==16:
            continue
        for h,rounds in groups.items():
            shifts={}
            for key,metric in MEASURES.items():
                cold=[metric(r[4]) for r in rounds.values()]
                warm=[metric(r[0]) for r in rounds.values()]
                delta=[a-b for a,b in zip(cold,warm,strict=True)]
                shifts[key]={"cleared_over_warm":paired(cold,warm),
                             "positive":sum(a>0 for a in delta),"median_delta_ms":ms(delta)}
            output["clear_vs_warm"][f"{batch}-{h}"]=shifts
            for toggle,status in ((0,"warm"),(4,"cleared")):
                tag=f"{batch}-{h}-{status}"
                output["groups"][tag]=group(rounds,toggle)
    return v.prior.CALLER.compact(output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",nargs="?",type=Path,default=v.HERE/"observations")
    args=parser.parse_args()
    import sys
    sys.stdout.buffer.write(report(args.folder))
