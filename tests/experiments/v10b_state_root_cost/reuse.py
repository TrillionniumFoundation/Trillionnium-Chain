"""Finite cache accounting over the same parent, with a measured seed charge per process."""
import argparse
from itertools import combinations
import json
from pathlib import Path
from statistics import median
from verify import HERE, NAMES, check, verify_folder, verify_trial


def reuse(traces):
    """Each trace gives one seed duration and four pairs of (cold, prior) call times."""
    check(len(traces)==4,"four process histories")
    totals=[]
    for seed,pairs in traces:
        check(seed>0 and len(pairs)==4 and all(min(c,w)>0 for c,w in pairs),"measured timed calls")
        cold,warm=0,seed
        prefix=[]
        for c,w in pairs:
            cold+=c
            warm+=w
            prefix.append((cold,warm))
        totals.append(prefix)
    rows={}
    for count in (1,2,3,4):
        costs=[t[count-1] for t in totals]
        savings=[sum(c-w for c,w in chosen)-seed for seed,pairs in traces
                 for chosen in combinations(pairs,count)]
        rows[str(count)]=dict(
            all_subsets=dict(trials=len(savings),faster_with_seed=sum(s>0 for s in savings),
                             savings_ns_range=[min(savings),max(savings)]),
            cold_ns=[x for x,_ in costs],
            seeded_ns=[y for _,y in costs],
            median_cold_over_seeded=round(median(x/y for x,y in costs),4),
            faster_with_seed=sum(x>y for x,y in costs))
    return rows


def evaluate(folder):
    verify_folder(folder)
    records=json.loads((folder/"receipt.json").read_bytes())["runs"]
    traces={}
    for i,record in enumerate(records):
        fixed,samples=verify_trial((folder/f"run-{i}.jsonl").read_bytes(),record)
        for c,(seed,groups) in samples.items():
            key=f'{fixed[c]["state_keys"][0]}_{NAMES[c%4]}'
            traces.setdefault(key,[]).append((seed,[(g[2][2],g[3][2]) for g in groups]))
    check(len(traces)==8,"all cohorts")
    return {k:reuse(v) for k,v in traces.items()}


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path,nargs="?",default=HERE/"observations")
    print(json.dumps(evaluate(cli.parse_args().folder),sort_keys=True,indent=2))
