"""Reconstruct each native run, verify identical work and compare paired timings."""
import argparse
import json
from pathlib import Path
from statistics import median

import measure as study
from archive import decode
from prepare import ORIGINAL, PATCHED, REV, check, digest
from verify import CALLER, FIELDS, packed, sample, valid, verified

HERE=study.HERE
OLD=study.SCALE/"observations"
STAGES=("packet","verify_history","publish","receiver","admission","activation","delta")
COUNTS=tuple(k for k in FIELDS if not k.endswith("_wall_ns"))


def copy_bounds(batch,hits,misses,volume):
    # The replay contains only two distinct packet lengths. The individual hit
    # lengths are absent. Use the smallest and largest feasible counts of full
    # packet hits, without relying on which historical row a call visited.
    count=hits+misses
    step=201*batch
    full,residue=divmod(volume-count*49508,step)
    check(residue==0 and 0<=full<=count,"two retained packet lengths")
    return [49508*hits+step*f for f in (max(0,full-misses),min(hits,full))]


def work(rows,batch):
    hits=misses=volume=low=high=0
    for row in rows:
        for side in ("admit","activate"):
            x=row[side]
            h,m,v=(x[k] for k in ("packet_hits","packet_computations","packet_bytes_observed"))
            lo,hi=copy_bounds(batch,h,m,v)
            low+=lo
            high+=hi
            hits+=h
            misses+=m
            volume+=v
    return dict(lookups=hits+misses,logical_bytes=volume,hit_calls=hits,miss_calls=misses,
                hit_input_bounds=[low,high],hit_share_bounds=[round(x/volume,6) for x in (low,high)])


def identical(rows,prior):
    for row,ref in zip(rows,prior,strict=True):
        check(row["h"]==ref["h"] and row["pools"]==ref["pools"],"all three pool snapshots")
        for phase in ("admit","activate"):
            for k in COUNTS:
                check(row[phase][k]==ref[phase][k],"counter mismatch "+phase+" "+k)


def elapsed(rows,s,r):
    d={k:sum(x[k+"_wall_ns"] for x in rows) for k in STAGES}
    for k in ("packet","verify_history","receiver"):
        for name,selected in (("early",rows[32:48]),("last",rows[-16:])):
            d[name+"_"+k]=sum(x[k+"_wall_ns"] for x in selected)
    d.update(cpu=r["cpu_ns"],process=r["wall_ns"],online=s["online"],reopen=s["reopened"])
    return d


def metrics(pairs):
    out={}
    for key in pairs[0]["base"]:
        values=[[g[k][key] for g in pairs] for k in study.ARMS]
        ratios=[a/b for a,b in zip(*values,strict=True)]
        first=[next(iter(g)) for g in pairs]
        by_order={k:[round(v,6) for v,label in zip(ratios,first,strict=True) if label==k]
                  for k in study.ARMS}
        out[key]=dict(first_in_pair=by_order,median_ms=[round(median(v)/1e6,5) for v in values],
                      base_over_copy=[round(x,6) for x in ratios],median_ratio=round(median(ratios),6),
                      median_base_less_copy_ms=round(median(a-b for a,b in zip(*values,strict=True))/1e6,5),
                      copy_faster=sum(x>1 for x in ratios))
    return out


def checked(folder):
    original,_=verified(OLD)
    code,prior=study.source()
    meta=packed(folder/"receipt.json")
    check(meta["script"]==prior.sha(HERE/"measure.py") and meta["prepare"]==study.PREP and
          meta["caller"]==digest(code)==study.CALLER and meta["prior"]==study.RUNNER and
          meta["flags"]==prior.FLAGS,"pinned scripts")
    runs=meta["runs"]
    check(meta["pairs"] in (2,4) and len(runs)==4*meta["pairs"],"complete trial count")
    builds=meta["builds"]
    archived=packed(OLD/"receipt.json")["build"]
    for k,reader in zip(study.ARMS,(ORIGINAL,PATCHED),strict=True):
        b=builds[k]
        check(b["revision"]==REV and b["reader"]==reader and b["profiles"]==archived["profiles"]
              and b["rustc"]==archived["rustc"],"same starting revision and toolchain")
        check(set(b["linked"])==set(prior.LIBS) and
              all(valid(x) for x in (b["binary"],b["cargo_json"],*b["linked"].values())),"artifact receipt")
    linked=[builds[k]["linked"] for k in study.ARMS]
    check(linked[0]["trnm_pon_node"]!=linked[1]["trnm_pon_node"],"distinct Node artifacts")
    flags=dict(unchanged_baseline=linked[0]==archived["linked"],
               equal_library_digests=sorted(k for k,v in linked[0].items() if v==linked[1][k]))
    groups={64:[],256:[]}
    for i,(batch,first) in enumerate(study.PLAN[:len(runs)//2]):
        hist=packed(OLD/f"history-{batch}.json")
        check(digest(CALLER.compact(hist))==study.INPUTS[batch],"retained history bytes")
        baseline=next(v for n,v in original if n==batch)
        group={}
        for j,arm in enumerate((first,1-first)):
            name=study.ARMS[arm]
            r=runs[2*i+j]
            check((r["arm"],r["pair"],r["batch"])==(name,i,batch),"pair order")
            raw=decode((folder/f"sample-{2*i+j}.z64").read_bytes())
            s=json.loads(raw)
            check(CALLER.compact(s)==raw,"exact sample")
            rows=sample(s,r,hist,128)
            identical(rows,baseline)
            group[name]=elapsed(rows,s,r)
        groups[batch].append(group)
    loads={}
    for n,g in groups.items():
        rows,other=[r for b,r in original if b==n]
        repeat={}
        for k in ("packet","verify_history","receiver"):
            for label,section in (("early_",slice(32,48)),("last_",slice(-16,None)),("",slice(None))):
                a,b=[sum(r[k+"_wall_ns"] for r in series[section]) for series in (rows,other)]
                repeat[label+k]=round(a/b,6)
        loads[str(n)]=dict(earlier_unmodified_first_over_second=repeat,
                           work=work(rows,n),early=work(rows[32:48],n),
                           last=work(rows[-16:],n),measured=metrics(g))
    return dict(artifacts=flags,processes=len(runs),counters_per_phase=len(COUNTS),loads=loads)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,nargs="?",default=HERE/"observations")
    print(json.dumps(checked(parser.parse_args().folder),indent=1,sort_keys=True))
