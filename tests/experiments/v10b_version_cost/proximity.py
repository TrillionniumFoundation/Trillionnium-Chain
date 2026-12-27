"""Prespecified supplementary direct timing on adjacent full and cutoff passes."""
from hashlib import sha256
from pathlib import Path
from fractions import Fraction
from statistics import median
import argparse
import json
import sys
from cost_plan import HERE,encode,require


def manifests():
    refs={"measure_cost.py":"e39cc98e51e30b2249686cb3f9a44fe9e23e772f36850e3ec44d7423fba24a04",
          "cost_plan.py":"fe8c698529dfc68180daaddb97c6d3c6e9742fe4f6344f684b729304f979de31",
          "PROXIMITY.md":"cffe5ebe755d8849b3f162d09787c14f6576345a05a37ce1edd2937cd4118dc5",
          "summary.json":"63cfa5e31304339840fe8473dd099705c5a1c97234d02b119499abb570da4f84"}
    for name,h in refs.items():
        require(sha256((HERE/name).read_bytes()).hexdigest()==h,"pinned "+name)
    return refs


def orders():
    return ["ABBA","BAAB"]*8


def run(repo,out):
    from measure_cost import Experiment,restore
    refs=manifests()
    trial=Experiment(restore(repo))
    setup=trial.warmup()
    base=json.loads((HERE/"sample/profile.json").read_bytes())
    require(all(setup[k]==base[k] for k in ("outputs","shapes","pins","flags","source","arms")),
            "fixed prior setup")
    blocks=[]
    for i,s in enumerate(orders()):
        values=[trial.once("full" if a=="A" else "batch1",0) for a in s]
        blocks.append([s,values])
        print("block",i+1,s,"complete",flush=True)
    with out.open("xb") as f:
        f.write(encode(dict(pins=refs,python=setup["python"],blocks=blocks)))


def paired(blocks,j):
    a=[sum(row[j] for letter,row in zip(s,rows) if letter=="A") for s,rows in blocks]
    b=[sum(row[j] for letter,row in zip(s,rows) if letter=="B") for s,rows in blocks]
    ratios=[Fraction(v,u) for u,v in zip(a,b)]
    return dict(faster=sum(v<1 for v in ratios),blocks=len(ratios),
                full_ns=sum(a),cutoff_ns=sum(b),
                ppm=[round(1000000*r) for r in (min(ratios),median(ratios),max(ratios),Fraction(sum(b),sum(a)))])


def read(path):
    data=json.loads(path.read_bytes())
    require(data["pins"]==manifests(),"supplement pins")
    blocks=data["blocks"]
    require([s for s,_ in blocks]==orders(),"all alternating blocks")
    for s,values in blocks:
        require(len(values)==4 and all(len(v)==2 and all(type(z) is int and z>0 for z in v) for v in values),
                "complete observations")
    return {k:[paired(points,j) for j in range(2)]
            for k,points in (("all",blocks),("ABBA",blocks[::2]),("BAAB",blocks[1::2]))}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--file",type=Path,default=HERE/"sample"/"proximity.json")
    opts=parser.parse_args()
    if opts.repo:
        require(opts.out is not None and not opts.out.exists(),"fresh file")
        run(opts.repo.resolve(),opts.out)
    else:
        sys.stdout.buffer.write(encode(read(opts.file)))
