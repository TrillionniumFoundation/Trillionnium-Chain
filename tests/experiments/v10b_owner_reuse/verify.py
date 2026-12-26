"""Reconstruct every stdout and project cumulative, nested Node counters by phase."""
import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import sys

from run import (DECODE, HISTORY, HERE, HISTORIES, REPLAY, ROOTS, SCRIPTS, SITES, STAGES, check, digest,
                 generated, load_original, order)

LABELS=("steady","steady_probes","restart","restart_probes")
MATH=HISTORY+ROOTS+["decode_"+k for k in DECODE]
FIELDS=MATH+[k+"_"+suffix for k in STAGES+SITES for suffix in ("calls","wall_ns")]
STEPS=("admission","activation")
SQL=("admission_persistence","atomic")


def mid(xs):
    return round(median(xs),5)


def natural(x):
    return type(x) is int and 0<=x<2**64-1


def interval(values,phase,elapsed):
    check(len(values)==len(FIELDS) and all(map(natural,values)),"native counter vector")
    d=dict(zip(FIELDS,values,strict=True))
    check(d["delta_rows_observed"]==d["delta_leaf_hits"]+d["delta_leaf_computations"],"delta coverage")
    check(d["decode_calls"]==d["decode_exact_hits"]+d["decode_original_decodes"],"account coverage")
    check(d["complete_commitment_calls"]==d["complete_hits"]+d["complete_computations"],"complete byte checks")
    check(d["execution_parent_binding_calls"]==sum(d[n] for n in HISTORY[-3:]),"parent binding coverage")
    for name in STAGES+SITES:
        n,wall=d[name+"_calls"],d[name+"_wall_ns"]
        check((n>0 or wall==0) and wall<=elapsed,"same stage interval "+name)
    check([d[k+"_calls"] for k in STEPS]==[int(j==phase) for j in range(2)],"one top-level call")
    check([d[k+"_calls"] for k in SITES]==[int(j==phase) for j in range(4)],"commit sites")
    check(d[SQL[phase]+"_wall_ns"]<=d[STEPS[phase]+"_wall_ns"],"nested commit")
    return d


def unpack(sample,arm):
    measured=arm%2==1
    restart=arm>=2
    check(sample["arm"]==arm and sample["producer"]=="legacy" and sample["workers"]==8,
          "fixed producer, receiver, workers")
    check(len(sample["probes"])==len(sample["rows"])==16,"heights")
    rows=[]
    opening=observing=0
    last=0
    for h,((reload_ns,probe_ns,left,right),values) in enumerate(zip(sample["probes"],sample["rows"]),1):
        check(natural(reload_ns) and (reload_ns>0)==(restart and h>1),"scheduled handle change")
        check(natural(probe_ns) and reload_ns+probe_ns+sum(values[:-1])<=values[-1]-last,
              "disjoint timer windows")
        last=values[-1]
        opening+=reload_ns
        observing+=probe_ns
        if measured:
            rows.append((interval(left,0,values[5]),interval(right,1,values[6])))
        else:
            check(left==right==[],"no extra observation on controls")
    if measured:
        observed=[sum(m[k] for pair in rows for m in pair) for k in HISTORY[-5:]]
        check(observed==sample["authenticated_bindings"],"independent owner binding count")
    return dict(phase=rows,restarts=opening,observation=observing,
                receiver=sum(r[5]+r[6] for r in sample["rows"]),
                online=sample["online"],bindings=sample["authenticated_bindings"])


def checked_rows(folder):
    old=load_original(REPLAY)
    load=lambda n: json.loads((folder/n).read_bytes())
    meta=load("receipt.json")
    check(meta["scripts"]=={k:old.sha(HERE/k) for k in SCRIPTS} and
          meta["caller"]==digest(generated(REPLAY)) and meta["flags"]==old.FLAGS,"caller")
    previous=json.loads((REPLAY/"observations/receipt.json").read_bytes())["builds"]["candidate"]
    build=meta["build"]
    check(all(build[k]==previous[k] for k in ("revision","profiles","rustc")),"same candidate profile")
    check(set(build["linked"])==set(old.LIBS) and all(len(bytes.fromhex(tag))==32 for tag in
          (build["cargo_json"],build["binary"],*build["linked"].values())),"artifact hashes")
    reused={key:build[key]==previous[key] for key in ("linked","cargo_json")}
    check(len(meta["runs"])==32,"complete experiment")
    inputs=[]
    grouped={64:[],256:[]}
    for g in range(8):
        n,arms=order(old,g)
        samples=load(f"group-{g}.json")
        check(len(samples)==4,"four arms")
        group={}
        for i,(arm,s) in enumerate(zip(arms,samples,strict=True)):
            rec=meta["runs"][4*g+i]
            check((rec["group"],rec["batch"],rec["arm"],rec["producer"],rec["workers"])==
                  (g,n,arm,"legacy",8),"rotated trial")
            history=(REPLAY/f"observations/history-{n}.json").read_bytes()
            check(digest(history)==HISTORIES[n],"fixed history")
            inputs.append([s,rec])
            value=unpack(s,arm)
            value.update(wall=rec["wall_ns"],cpu=rec["cpu_ns"],service=value["receiver"]+value["restarts"])
            group[arm]=value
        grouped[n].append(group)
    # The original verifier runs in its own import path. It checks every process digest,
    # complete ordered history, eligible receipt count and original timing constraints.
    subprocess.run([sys.executable,"-B","-c",PRIOR],input=old.compact(inputs),cwd=REPLAY,check=True)
    return grouped,reused


PRIOR="""
import json,sys
from verify import HERE,load,sample,verify
folder=HERE/'observations'
verify(folder)
hist={b:load(folder,f'history-{b}.json') for b in (64,256)}
for s,r in json.load(sys.stdin):
    sample(s,r,hist[r['batch']])
"""


def duration(t):
    return mid(x/1e6 for x in t)


def stage_detail(group,phase,subset):
    selected=[r[phase] for r in group["phase"][subset]]
    return {name:sum(x[name] for x in selected) for name in FIELDS}


def observed(groups,arm):
    result={}
    for i,stage in enumerate(STEPS):
        path=[stage_detail(g[arm],i,slice(None)) for g in groups]
        check(len(path)==4,"four process traces")
        counts=[k for k in FIELDS if not k.endswith("_wall_ns")]
        varying=[k for k in counts if len({p[k] for p in path})>1]
        out={"varying_counts":varying,"totals_over_four":{k:sum(p[k] for p in path) for k in counts},
             "median_ms":{k:duration(p[k+"_wall_ns"] for p in path) for k in STAGES+SITES}}
        out["commit_share"]=mid(p[SQL[i]+"_wall_ns"]/p[stage+"_wall_ns"] for p in path)
        out["loaded_and_tail"]={}
        for name,sl in (("loaded_after_first",slice(1,10)),("empty_tail",slice(10,16))):
            parts=[stage_detail(g[arm],i,sl) for g in groups]
            out["loaded_and_tail"][name]={k:sum(p[k] for p in parts) for k in (
                "record_computations","packet_computations","delta_leaf_computations","complete_computations",
                "actual_changed_keys","decode_original_decodes","execution_parent_checked_apply")}
        result[stage]=out
    return result


def compare(groups,a,b):
    result={}
    for k in ("receiver","service","online","wall","cpu"):
        factors=[g[a][k]/g[b][k] for g in groups]
        result[k]=dict(median=mid(factors),ratios=[round(x,5) for x in factors],
                       denominator_faster=sum(x>1 for x in factors))
    return result


def summarize(folder):
    data,reused=checked_rows(folder)
    out={}
    for n,groups in data.items():
        arms={}
        for i,name in enumerate(LABELS):
            stats={k:duration(g[i][k] for g in groups)
                   for k in ("receiver","service","restarts","observation","online","wall","cpu")}
            arms[name]=dict(median_ms=stats,bindings=[g[i]["bindings"] for g in groups])
            if i%2:
                arms[name]["details"]=observed(groups,i)
        ratios={LABELS[a]+"_over_"+LABELS[b]:compare(groups,a,b) for a,b in ((2,0),(3,1),(1,0),(3,2))}
        out[str(n)]=dict(arms=arms,paired=ratios)
    return dict(identical_build_inputs=reused,workloads=out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,nargs="?",default=HERE/"observations")
    print(json.dumps(summarize(parser.parse_args().folder),indent=1,sort_keys=True))
