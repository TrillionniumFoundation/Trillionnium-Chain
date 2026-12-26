"""Summarize inclusive walk time and paired effects separately from live service."""
import argparse
from pathlib import Path
from statistics import median
import sys

import verify_dependency as v
from verify_dependency import a,check,compact

ARMS=("native","checkout","retain")


def ratios(rows,base,alternative):
    old=[m[base][3] for m in rows]
    new=[m[alternative][3] for m in rows]
    dif=[y-x for x,y in zip(old,new,strict=True)]
    def effect(samples):
        diff=[t[alternative][3]-t[base][3] for t in samples]
        return dict(n=len(diff),wins=sum(d<0 for d in diff),change_ns=sum(diff),
                    total_ratio=round(sum(t[alternative][3] for t in samples)/
                                      sum(t[base][3] for t in samples),8))
    return dict(**effect(rows),median_paired_change_ns=median(dif),minimum_ns=min(dif),maximum_ns=max(dif),
                placed_before=effect([m for m in rows if m[alternative][1]<m[base][1]]),
                placed_after=effect([m for m in rows if m[alternative][1]>m[base][1]]),
                first_cycle=effect(rows[:6]),second_cycle=effect(rows[6:]))


def report(x,meta):
    t=x["tail"]
    history=t["trace"][-1][0]
    series=t["walks"][1:]
    rows=[{k[2]:k for k in series[j:j+3]} for j in range(0,len(series),3)]
    check(len(rows)==12 and all(len(m)==3 for m in rows),"triplet completeness")
    stats={}
    for i,label in enumerate(ARMS):
        times=[rounds[i][3] for rounds in rows]
        by_stage={k:sum(m[i][8][j] for m in rows)
                  for j,k in enumerate(v.v.prior.FIELDS) if k.endswith("_wall_ns")}
        stats[label]=dict(total_ns=sum(times),median_ns=median(times),minimum_ns=min(times),
                          maximum_ns=max(times),stage_sum_ns={k:n for k,n in by_stage.items() if n})
    d=dict(zip(v.v.prior.FIELDS,series[0][8],strict=True))
    count={k:d[k] for k in v.v.prior.COUNT_FIELDS}
    queries=t["dependencies"][-1][3:]
    live=t["trace"]
    return dict(height=history,initial=len(x["rows"]),onward=len(live),
                new_distinct_confirmed=live[-1][15],all_rechecked=t["distinct"],
                initial_and_live_checked_ns=t["checked"],extra_read_series_ns=t["walk_ns"],
                admission_ns=sum(s[11]-s[10] for s in live),
                activation_ns=sum(s[12]-s[11] for s in live),
                full_process_ns=meta["runs"][0]["wall_ns"],full_process_cpu_ns=meta["runs"][0]["cpu_ns"],
                peak_kib=t["peak"],calls_per_walk=queries,loop_queries=sum(queries),
                loop_callbacks=t["dependencies"][-1][2],callbacks=series[0][4],
                per_warmed_walk=count,retained_pools=series[0][-1],arms=stats,
                pairs={ARMS[other]+"_over_"+ARMS[base]:ratios(rows,base,other)
                       for base,other in ((0,1),(0,2),(1,2))})


def table(folder):
    return compact({k:report(x,m) for k,(x,m) in v.read(folder).items()})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,nargs="?",default=a.HERE/"observations")
    sys.stdout.buffer.write(table(parser.parse_args().folder))
