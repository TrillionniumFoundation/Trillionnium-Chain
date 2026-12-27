"""Offline provenance, shape, timing and cost-frontier checks. No model dependencies."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

from cost_plan import HERE,ARMS,encode,pins,reference,require,schedule,winner


def frontier(pairs,arm):
    rows,calls=pairs[arm]
    low=Fraction(0)
    high=None
    for count,other in pairs.values():
        if calls==other:
            if rows>count:
                return None
            continue
        threshold=Fraction(count-rows,calls-other)
        if calls>other:
            high=min(threshold,high) if high is not None else threshold
        else:
            low=max(low,threshold)
    if high is not None and high<low:
        return None
    return [[low.numerator,low.denominator],None if high is None else [high.numerator,high.denominator]]


def read_shapes(profile):
    original=reference()
    require(profile["source"]=="old72-new72" and profile["arms"]==ARMS and
            profile["pins"]==pins() and profile["clocks"]==["perf_counter_ns","process_time_ns"],
            "experiment identity")
    require(profile["flags"]==[v[2] for v in original["traces"]] and
            profile["outputs"][1]==original["answers_sha256"],"returned labels")
    trace=profile["shapes"]
    require(set(trace)==set(ARMS),"all arms")
    require([r[1:] for r in trace["batch1"]]==original["batches"],"prefix identity")
    rows={}
    for arm in ARMS:
        requests=0
        calls=0
        for i,(shape,ref) in enumerate(zip(trace[arm],original["traces"],strict=True)):
            n,cut,used=ref
            count=sum(shape[1:])
            require(shape[0]==n and all(type(s) is int and s>0 for s in shape),"input size")
            if arm=="parent":
                require(shape==[n],"single reference")
            elif arm=="full":
                require(shape==[n,n],"whole file")
            elif arm=="initial":
                require(shape==([n,n] if cut else [n]),"first decision")
            else:
                m=int(arm[5:])
                require(cut<=count<=n and (cut!=0 or count==0) and
                        count<=cut+m-1,"bounded suffix")
                if used:
                    require(count==n,"selected output")
                require(all(s>=m for s in shape[1:-1]),"batch minimum")
            requests+=count
            calls+=len(shape)-1
        rows[arm]=[requests,calls]
    require(rows["initial"]==original["single_batch_after_initial_test"] and
            rows["batch1"]==[331,79] and rows["full"]==[390,29],"base schedules")
    return rows


def metric(a,b):
    ratios=[Fraction(x,y) for x,y in zip(a,b,strict=True)]
    return [round(median(a)),round(1000000*median(ratios)),sum(v<1 for v in ratios),
            round(1000000*min(ratios)),round(1000000*max(ratios))]


def summarize(v):
    require(set(v)==set(ARMS),"complete")
    result={}
    for arm in ARMS:
        direct,seg=v[arm]
        require(len(direct)==len(seg)==8,"eight rotations")
        for record in direct+seg:
            require(all(type(k) is int and k>=0 for k in record) and min(record[:2])>0,"elapsed")
        require(all(len(k)==2 for k in direct),"direct pair")
        for k in seg:
            require(len(k)==17 and sum(k[2:])==k[0],"exact partition")
            require(min(k[2:8])>0 and min(k[14:])>0,"parent and service")
            if arm=="parent":
                require(sum(k[8:14])==0,"no alternative computation")
            else:
                require(min(k[8:14])>0,"all child stages")
        baseline=v["full"][0]
        def series(obs,i):
            return [row[i] for row in obs]
        result[arm]=dict(wall=metric(series(direct,0),series(baseline,0)),
                         cpu=metric(series(direct,1),series(baseline,1)),
                         tracer=metric(series(seg,0),series(direct,0)),
                         wall_partition_sum=[sum(series(seg,i)) for i in range(2,17)])
    return result


def read(folder):
    def load(name):
        data=(folder/(name+".json")).read_bytes()
        v=json.loads(data)
        require(data==encode(v),name)
        return v
    profile=load("profile")
    sizes=read_shapes(profile)
    first=load("first")
    reverse=load("reverse")
    selection=load("selection")
    require(selection==dict(arm=winner(first),first_sha256=sha256(encode(first)).hexdigest()),
            "frozen selection")
    points={k:v for k,v in sizes.items() if k!="parent"}
    return dict(sizes=sizes,frontier={k:frontier(points,k) for k in points},selected=winner(first),
                first=summarize(first),reverse=summarize(reverse),fastest_reverse=winner(reverse),
                checksums={k:sha256(encode(v)).hexdigest() for k,v in
                           (("profile",profile),("first",first),("reverse",reverse),("selection",selection))})


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("directory",nargs="?",type=Path,default=HERE/"sample")
    args=cli.parse_args()
    sys.stdout.buffer.write(encode(read(args.directory)))
