"""Freeze the three-way encoder selector before projecting any of the external panels."""
import argparse
import bz2
from dataclasses import dataclass
import json
import lzma
from pathlib import Path
import resource
import time
import zlib

import numpy as np

import public_transport_native as native
from public_transport_source import HERE, PARTS, PLAN, SOURCES, Sources, canonical, digest, require, verify_plan


MODES = ("zlib9", "bzip9", "xz0", "buckets")
POLICIES = (*MODES, "learned", "oracle")


def now():
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return (time.perf_counter_ns(), time.process_time_ns(), round(1e9*(children.ru_utime+children.ru_stime)))


def elapsed(before):
    after = now()
    wall, own, others = (b-a for a,b in zip(before,after,strict=True))
    return dict(wall_ns=wall, self_cpu_ns=own, child_cpu_ns=others, cpu_ns=own+others)


def encode(raw, method):
    require(type(raw) is bytes and len(raw)==native.SIZE, "encode bytes")
    require(type(method) is int and method in range(3),"method")
    if method==0:
        return zlib.compress(raw,9)
    if method==1:
        return bz2.compress(raw,compresslevel=9)
    return lzma.compress(raw,format=lzma.FORMAT_XZ,preset=0)


def sizes(raw):
    return tuple(len(encode(raw,k)) for k in range(3))


def shortest(costs):
    return min(range(3),key=costs.__getitem__)


def bucket(raw):
    return min(15, 16*(len(raw)-raw.count(0))//len(raw))


def vector(raw):
    # The final diagonal of the upper triangle equals the file's observation count.
    size = len(raw)
    stats = [(raw[native.N*(native.N+1)//2-1],64), (size-raw.count(0),size),
             (max(raw),64), (sum(a!=b for a,b in zip(raw,raw[1:])),size-1)]
    return bytes(16*value>=step*limit for value,limit in stats for step in range(1,17))


@dataclass(frozen=True)
class Batch:
    raw: tuple
    rows: tuple


def collect(files, seen, build):
    payloads, all_rows = [], []
    for file in files:
        mat = native.moments(build,"visibility",file.rows)
        raw = native.compact(mat)
        require(np.array_equal(native.restore(raw),mat), "round trip")
        if raw in seen:
            continue
        seen.add(raw)
        payloads.append(raw)
        all_rows.extend(file.rows)
    require(payloads, "empty panel")
    return Batch(tuple(payloads),tuple(all_rows))


def partition(stream,base,name,seen,build):
    start = now()
    files,report = stream.take(base,name)
    clocks = dict(projection=elapsed(start))
    start = now()
    batch = collect(files,seen,build)
    clocks["moments"] = elapsed(start)
    report.update(matrix_duplicates=len(files)-len(batch.raw), transported=len(batch.raw),
                  retained_rows=len(batch.rows), matrices=digest(b"".join(batch.raw)))
    return batch,report,clocks


def bucket_rule(raw,costs):
    require(raw and len(raw)==len(costs), "training inputs")
    totals = [sum(line[k] for line in costs) for k in range(3)]
    counts = [[0]*3 for _ in range(16)]
    for data,line in zip(raw,costs,strict=True):
        group = counts[bucket(data)]
        for k in range(3):
            group[k] += line[k]
    return [shortest(item if sum(item) else totals) for item in counts]


def predict(raw,policy,head,rule,build):
    require(policy in POLICIES, "unknown policy")
    if policy=="learned":
        return native.replay(build,"codec",head,[vector(x) for x in raw])
    if policy=="oracle":
        return [shortest(sizes(x)) for x in raw],None
    if policy=="buckets":
        return [rule[bucket(x)] for x in raw],None
    return [MODES.index(policy)]*len(raw),None


def summary(costs,selected):
    pairs = list(zip(costs,selected,strict=True))
    return dict(correct=sum(shortest(row)==method for row,method in pairs),
                bytes=sum(row[method] for row,method in pairs),
                choices=[selected.count(k) for k in range(3)])


def calibration(raw,costs,rule):
    scores = {p:summary(costs,predict(raw,p,None,rule,None)[0]) for p in MODES}
    refs = dict(accuracy=max(MODES,key=lambda k:scores[k]["correct"]),
                bytes=min(MODES,key=lambda k:scores[k]["bytes"]))
    return scores,refs


def show(data):
    return json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+"\n"


def pins():
    return {k:digest((HERE/k).read_bytes()) for k in (
        "public_transport_source.py","public_transport_native.py","public_transport_fit.py",
        "public_transfer_math.py","hia_residual_probe.py","hia_full_residual_probe.py")}


def setup(base,build,hepta,compiler):
    verify_plan()
    sources = pins()
    cache,stream = set(), Sources()
    panels,stats,times = {},{},{}
    for name in PARTS[:2]:
        panels[name],stats[name],times[name] = partition(stream,base,name,cache,build)
    start = now()
    train = panels["train"].raw
    tune = panels["calibration"].raw
    a,b = [list(map(sizes,p)) for p in (train,tune)]
    times["lengths"] = elapsed(start)
    start = now()
    fit = native.moments(build,"codec",[(vector(raw),shortest(c)) for raw,c in zip(train,a,strict=True)])
    head = native.solve(fit)
    rule = bucket_rule(train,a)
    times["fit"] = elapsed(start)
    start = now()
    scores,refs = calibration(tune,b,rule)
    predicted,logits = predict(tune,"learned",head,rule,build)
    scores["learned"] = summary(b,predicted)
    times["calibration"] = elapsed(start)
    start = now()
    proof,clocks = native.verify_hia(hepta,compiler,dict(codec=(fit,head)))
    times["verification"] = elapsed(start)
    times["hia_native_call_ns"] = clocks
    require(pins()==sources, "source drift")
    verify_plan()
    frozen = dict(schema=native.SCHEMA+"/fit", plan=PLAN, sources=sources, binary=native.BINS,
                  inventory=stats, commitments={k:native.identity(k) for k in native.ACTIONS},
                  dataset={k:v[0] for k,v in SOURCES.items()}, rule_digest=digest(bytes(rule)),
                  head=digest(canonical(head)), parameters=3*native.N, logits=logits,
                  calibration=scores, references=refs, hia=proof, external_panels_scored=0)
    return frozen,head,rule,stream,cache,times


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("inputs","build","toolchain","compiler","times"):
        parser.add_argument("--"+key,type=Path,required=True)
    return parser.parse_args()


if __name__=="__main__":
    args = arguments()
    frozen,_,_,_,_,times = setup(args.inputs,args.build,args.toolchain,args.compiler)
    with args.times.open("x") as destination:
        destination.write(show(times))
    print(show(frozen),end="")
