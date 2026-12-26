"""Apply the short-history width choice to separately measured long-history classes."""
import argparse
from itertools import product
from pathlib import Path
from statistics import median
import sys
import analyze_walks as z
from analyze_walks import check,v

PIN="97c81db33a267863d0a2fc61d9e0748d9a47daf461463bc1b316143df3ad5e9d"


def choose(data):
    return {k:min(data[k],key=lambda w:(data[k][w]["sum_ns"],w)) for k in z.LABELS}


def combine(table,policy):
    selected=[table[k][policy[k]] for k in z.LABELS]
    sums=[sum(row) for row in zip(*(q["samples_ns"] for q in selected),strict=True)]
    base=table["summed"][1]["samples_ns"]
    check(len(sums)==len(base)==6,"six paired orders")
    return dict(policy=policy,queries=sum(q["queries"] for q in selected),
                returned=sum(q["typed_rows"] for q in selected),
                samples_ns=sums,wins=sum(a<b for a,b in zip(sums,base,strict=True)),
                median_ns_x2=int(2*median(sums)),sum_ns=sum(sums),
                relative_to_points=round(sum(sums)/sum(base),9))


def evaluate(table,choice):
    all_plans=[combine(table,dict(zip(z.LABELS,ww,strict=True))) for ww in product((1,8,32),repeat=4)]
    check(len(all_plans)==81 and len({q["returned"] for q in all_plans})==1,"common denominator")
    oracle=choose(table)
    best=combine(table,oracle)
    check(best["sum_ns"]==min(plan["sum_ns"] for plan in all_plans),"separable total-time optimum")
    held=combine(table,choice)
    delta=held["sum_ns"]-best["sum_ns"]
    return dict(selected=held,retrospective=best,excess_total_ns=delta,
                alternatives_strictly_lower=sum(q["sum_ns"]<held["sum_ns"] for q in all_plans))


def report(folder):
    check(v.digest((v.HERE/"HELD_OUT.md").read_bytes())==PIN,"frozen width rule")
    tables={name:z.table(x) for name,(x,m) in v.read(folder).items()}
    picked=choose(tables["smoke"])
    check(picked==dict(record=32,block=1,parent=32,delta=8),"observed short selection")
    return v.compact({name:evaluate(table,picked) for name,table in tables.items()})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",nargs="?",type=Path,default=v.HERE/"observations")
    args=parser.parse_args()
    sys.stdout.buffer.write(report(args.folder))
