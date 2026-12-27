"""Compare a fixed three-member selection to each proper nonempty subset, with no rescoring."""
import json
import sys

from paired_public import READOUT,digest,measure,verified
from paired_review import Pair,benefit,need,run

REPEATS = 128


def quant(values):
    a = sorted(values)
    need(len(a)==REPEATS,"seeds")
    return [sum(a),a[0],a[63],a[64],a[-1]]


def review(a,b,y,known):
    public = [Pair(x,z,g.bit_count() if known else 0) for x,z,g in zip(a,b,y,strict=True)]
    truth = sum(benefit(x,z,g) for x,z,g in zip(a,b,y,strict=True))
    bounds = [p.bounds() for p in public]
    lower,upper = map(sum,zip(*bounds,strict=True))
    need(lower<=truth<=upper,"range")
    uncertain = [i for i,(x,z) in enumerate(bounds) if x<z]
    results = dict(uncertain=len(uncertain),same=sum(x==z for x,z in zip(a,b,strict=True)),
                   start=[lower,upper],truth=truth)
    paths = {}
    for order in ("row","largest","random","weighted"):
        n = 1 if order in ("row","largest") else REPEATS
        seen,all_exact,limits = [],[],[]
        errors = 0
        for seed in range(n):
            used = []
            def visit(i):
                used.append(i)
                return y[i]
            record = run(public,visit,order,seed)
            need(record["direction"]==(1 if truth>0 else -1) and used==record["visits"]
                 and len(set(used))==len(used),"exact path")
            all_exact.append(len(used))
            stop = record["limit"]
            if stop is not None:
                need(0<stop<len(used) and order=="weighted","early")
                errors += truth<=0
                limits.append(stop)
            seen.append(used[:stop])
        counts = list(map(len,seen))
        results[order] = (dict(before=quant(counts),exact=quant(all_exact),passed=len(limits),
                               false=errors,paths=digest(seen)) if n>1 else counts[0])
        paths[order] = seen
    return results,paths,uncertain


def scenario(models,goals,known):
    results = {}
    used = {}
    open_set = set()
    data = [{"random":[set() for _ in range(REPEATS)],"weighted":[set() for _ in range(REPEATS)],
             "row":[set()],"largest":[set()]} for mode in READOUT]
    for j,mode in enumerate(READOUT):
        full = models["7"][mode]
        score = measure(full,goals)
        rows = {}
        for idx in range(1,7):
            other = models[str(idx)][mode]
            row,plans,missing = review(full,other,goals,known)
            old = measure(other,goals)
            need(row["truth"]==100*(score[4]-old[4])-(score[5]-old[5]),"price")
            open_set.update(missing)
            rows[str(idx)] = row
            for order,batch in plans.items():
                for acc,visits in zip(data[j][order],batch,strict=True):
                    acc.update(visits)
        results[mode] = rows
    for order in data[0]:
        sizes = [len(a|b) for a,b in zip(data[0][order],data[1][order],strict=True)]
        used[order] = quant(sizes) if len(sizes)>1 else sizes[0]
    return dict(review=results,unique=used,relevant=len(open_set))


def output(path):
    y,models,_,_ = verified(path)
    visible = scenario(models,y,True)
    hidden = scenario(models,y,False)
    for mode in READOUT:
        for i in range(1,7):
            known,unknown = (p["review"][mode][str(i)] for p in (visible,hidden))
            need(known["truth"]==unknown["truth"] and known["uncertain"]<=unknown["uncertain"],
                 "disclosure")
    return dict(repeats=REPEATS,visible=visible,hidden=hidden,actions=digest(models),labels=digest(y))


if __name__=="__main__":
    print(json.dumps(output(sys.argv[1]),sort_keys=True,separators=(",",":")))
