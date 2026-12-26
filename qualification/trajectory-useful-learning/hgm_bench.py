"""Verify HIA blocking variants. Selection uses only three maximal packets."""
from pathlib import Path
from statistics import median
from time import perf_counter_ns
import json
import sys
import random
import tempfile
import hgm
from hgm_block import generate

WIDTHS=(1,2,4,8)


def assemble(width,pin,base):
    repo,toolchain,binary=pin
    folder=base/str(width)
    folder.mkdir()
    _,executable,provenance=hgm.compiler.pinned_source(repo,toolchain,binary)
    raw=generate(width) if width>1 else (hgm.ROOT/"hgm.hepta").read_bytes()
    lib,info=hgm.compiler.build_kernel(raw,executable,folder)
    return lib,dict(source=hgm.digest(raw),build=info,provenance=provenance)


def max_new():
    rng=random.Random(212)
    y=[n%10 for n in range(256)]
    rng.shuffle(y)
    block=[([rng.randint(-4096,4096) for _ in range(48)]+[4096],i) for i in y]
    return "mixed",hgm.wire(block*64),hgm.SIZE+7,0,hgm.reference(block,64)


def check(mod,jobs):
    results,elapsed=hgm.worker(*mod,[job[:3] for job in jobs])
    digests={}
    calls={}
    for (k,x,n,expected,body),(status,out,wall) in zip(jobs,results,strict=True):
        hgm.require(status==expected and out==body+b"\xa5"*(n-len(body)))
        digests[k]=[status,hgm.digest(out)]
        calls[k]=wall
    return digests,dict(worker=elapsed,calls=calls,native=sum(calls.values()))


def evaluate(pin,out):
    out.mkdir()
    jobs=hgm.panel()+[max_new()]
    cases=[j for j in jobs if j[0] in ("maximum","cancellation","mixed")]
    records={}
    build={}
    timings={}
    modules={}
    for w in WIDTHS:
        start=perf_counter_ns()
        modules[w]=assemble(w,pin,out)
        build[w]=perf_counter_ns()-start
        d,t=check(modules[w],jobs)
        if w==1:
            expected=d
        hgm.require(d==expected)
        records[w]=modules[w][1]
        timings[w]=t
    history=[]
    for rotation in range(3):
        order=WIDTHS[rotation:]+WIDTHS[:rotation]
        measures={}
        for w in order:
            active=cases[rotation:]+cases[:rotation]
            _,measures[w]=check(modules[w],active)
            print(rotation,w,measures[w]["native"],flush=True,file=sys.stderr)
        history.append(dict(order=order,times=measures))
    medians={w:median(r["times"][w]["native"] for r in history) for w in WIDTHS}
    winner=min(WIDTHS,key=lambda w:(medians[w],w))
    with tempfile.TemporaryDirectory() as second:
        fresh=assemble(winner,pin,Path(second))
        hgm.require(fresh[1]==records[winner])
        v,elapsed=check(fresh,jobs)
        hgm.require(v==expected)
    return (dict(outputs=expected,modules=records),
            dict(build=build,initial=timings,trials=history,median=medians,winner=winner,repeat=elapsed))


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        result,t=evaluate([Path(p).resolve() for p in sys.argv[1:4]],Path(d)/"lib")
    Path(sys.argv[4]).write_text(json.dumps(t,sort_keys=True,indent=2)+"\n")
    print(json.dumps(result,sort_keys=True,indent=2))
