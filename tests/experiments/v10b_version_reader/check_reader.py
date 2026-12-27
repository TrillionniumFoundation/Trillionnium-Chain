"""Offline verification, paired timing and logical checks. No source checkout needed."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from reader_plan import CASES,HERE,PRIOR,NAMES,check,pins,encode,prior,schedule,totals


def verify_profile(meta):
    source=prior()
    old=json.loads((PRIOR/"evidence.json").read_bytes())["windows"]["receipts"]
    check(meta["pins"]==pins() and meta["cases"]==[list(c) for c in CASES],"fixed inputs")
    check(meta["artifacts"]==[old["artifacts"][k]["artifact"] for k in NAMES] and
          meta["releases"]==["fbdca77d361ac9a5975f3dd3813e2836f276cba4153d9e5c68559eea04a22925",
                             old["artifacts"]["new72"]["release"]] and
          meta["network"]==old["network"] and
          meta["family"]=="c092489b613cee048032b4ec7f00a731ae1cecbb0b917b43d233b0750d64bf50","local pair identity")
    check(meta["body"]=="b5a741797da7cc50c3d54df642aeb0da2481c6c7c510df021f36000fc9fb73f2" and
          meta["flags"]==source["flags"] and meta["outcomes"]==source["outputs"][1],"same application answers")
    check(set(meta["intermediate"])=={k for k,_ in CASES} and len(meta["counters"])==len(CASES),
          "all workloads")
    for (mode,cap),pair in zip(CASES,meta["counters"],strict=True):
        bound=2*((29+cap-1)//cap)
        calls,rows=totals(mode)
        check(pair==[[bound,bound,calls,0],[bound,bound,0,rows]],"observed checks")


def compare(samples,j):
    a=[sum(v[j] for c,v in zip(order,rows,strict=True) if c=="A") for order,rows in samples]
    b=[sum(v[j] for c,v in zip(order,rows,strict=True) if c=="B") for order,rows in samples]
    ratios=[Fraction(y,x) for x,y in zip(a,b)]
    return dict(blocks=len(a),faster=sum(x<1 for x in ratios),
                ppm=[round(1000000*x) for x in [min(ratios),median(ratios),max(ratios),Fraction(sum(b),sum(a))]])


def summary(samples):
    series={}
    for arm in "AB":
        rows=[v for order,values in samples for k,v in zip(order,values) if k==arm]
        series[arm]=dict(n=len(rows),medians_ns=[round(median(a[j] for a in rows)) for j in range(8)],
                         sums_ns=list(map(sum,zip(*rows))))
    series["wall"]=compare(samples,0)
    series["cpu"]=compare(samples,1)
    series["service"]=compare(samples,5)
    series["order"]={k:compare([s for s in samples if s[0]==k],0) for k in ("ABBA","BAAB")}
    return series


def read(folder):
    checksums={}
    def load(name):
        raw=(folder/(name+".json")).read_bytes()
        checksums[name]=sha256(raw).hexdigest()
        v=json.loads(raw)
        check(encode(v)==raw,name)
        return v
    meta=load("profile")
    verify_profile(meta)
    groups=[[] for _ in CASES]
    for i in range(8):
        entries=load("rotation-"+str(i))
        check([(k,o) for k,o,_ in entries]==schedule(i),"paired order")
        for k,order,rows in entries:
            check(len(rows)==4,"four passes")
            for v in rows:
                check(len(v)==8 and all(type(x) is int and x>=0 for x in v)
                      and min(v[0],v[1],v[3],v[5])>0 and sum(v[2:])==v[0],"wall partition")
            groups[k].append((order,rows))
    report=[]
    for (mode,cap),samples in zip(CASES,groups,strict=True):
        runs=(29+cap-1)//cap
        calls,rows=totals(mode)
        report.append(dict(mode=mode,files_per_open=cap,openings=runs,bytes_read=2*7758*runs,
                           calls=calls,predictions=rows,coefficient_scans=[6*runs+calls,6*runs],
                           paired=summary(samples)))
    return dict(digests=checksums,cases=report)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("folder",nargs="?",type=Path,default=HERE/"sample")
    args=cli.parse_args()
    sys.stdout.buffer.write(encode(read(args.folder)))
