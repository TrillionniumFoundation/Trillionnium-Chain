"""Check longitudinal replay outcomes, same-owner deltas, bounds and complete native stdout."""
import argparse
import json
from pathlib import Path

from archive import read
from run import (HERE, OWNER, LENGTHS, MODEL, ORDER, check, digest, generated, load, retained)

CAP=4*1024*1024
OLD,CALLER=load()
FIELDS=(OLD.HISTORY+OLD.ROOTS+["decode_"+n for n in OLD.DECODE]+
        [n+"_"+suffix for n in OLD.STAGES+OLD.SITES for suffix in ("calls","wall_ns")])
TARGET="7"+"f"*63


def packed(path):
    b=read(path)
    value=json.loads(b)
    check(len(b)<200_000 and CALLER.compact(value)==b,"compact input")
    return value


def valid(value):
    return type(value) is str and len(value)==64 and len(bytes.fromhex(value))==32


def natural(value):
    return type(value) is int and 0<=value<2**64-1


def populated(h):
    return h>0 and (h-1)%16<10


def occurrence(row,j,h,batch):
    included,depth,work,required,confirmed,count,tag=row
    check((included,depth,work,required,count)==(j,h-j,2*(h-j),12,batch)
          and confirmed is (depth>=6 and work>=required) and valid(tag),"query verdict")


def verify_history(history,n,batch):
    retained(CALLER,history)
    check(history["batch"]==batch and len(history["blocks"])==n,"complete history")
    origins=[h for h in range(1,n+1) if populated(h)]
    final=history["final"]
    check(len(final)==len(origins)==10*(n//16),"all recovered responses")
    for h,block in enumerate(history["blocks"],1):
        j,tip,target,work,total,attempts,length,proof,codec,state,receipts,keys,obs=block
        check((j,target,work,total)==(h,TARGET,2,2*h),"scheduled target and work")
        check(all(valid(s) for s in (tip,codec,state,receipts)) and natural(attempts)
              and 1<=attempts<=4096 and length==49508+201*batch*populated(h)
              and proof==49188 and keys==7+min(h,20)+int(h>20),"packet and state")
        due=[h-lag for lag in (5,6) if populated(h-lag)]
        for observed,origin in zip(obs,due,strict=True):
            occurrence(observed,origin,h,batch)
    for row,j in zip(final,origins,strict=True):
        occurrence(row,j,n,batch)
    check(history["blocks"][-1][-1][-1]==final[-1],"reopened final response")
    check(len({x[1] for x in history["blocks"]})==n,"unique packets")


def counters(raw,step,elapsed):
    check(len(raw)==len(FIELDS)==72 and all(map(natural,raw)),"valid phase counters")
    x=dict(zip(FIELDS,raw,strict=True))
    check(x["decode_calls"]==x["decode_exact_hits"]+x["decode_original_decodes"] and
          x["complete_commitment_calls"]==x["complete_hits"]+x["complete_computations"] and
          x["delta_rows_observed"]==x["delta_leaf_hits"]+x["delta_leaf_computations"],"coverage")
    check(x["execution_parent_binding_calls"]==sum(x[t] for t in OLD.HISTORY[-3:]),"binding totals")
    for k in OLD.STAGES+OLD.SITES:
        calls,ns=x[k+"_calls"],x[k+"_wall_ns"]
        check((calls>0 or ns==0) and ns<=elapsed,"nested interval "+k)
    check([x[k+"_calls"] for k in OLD.SITES]==[int(i==step) for i in range(4)],"commit sites")
    check([x[k+"_calls"] for k in ("admission","activation")]==[int(i==step) for i in range(2)],
          "one top-level measurement")
    check(x[OLD.SITES[step]+"_wall_ns"]<=x[("admission","activation")[step]+"_wall_ns"],
          "commit timing")
    return x


def pool_progress(prev,states):
    check(len(states)==3,"three pool snapshots")
    for s in states:
        check(len(s)==6 and all(map(natural,s)) and max(s[0::2])<=64 and max(s[1::2])<=CAP,
              "software charge and entry limits")
        if prev is not None:
            check(all(a<=b for a,b in zip(prev,s,strict=True)),"monotone retention")
        prev=s
    return prev


def sample(data,rec,hist,n):
    batch=rec["batch"]
    check((data["batch"],data["producer"],data["workers"],data["arm"],data["confirmed"])==
          (batch,"legacy",8,1,10*batch*(n//16)),"load")
    check(len(data["probes"])==len(data["rows"])==n,"all receiver intervals")
    raw=CALLER.compact(dict(history=hist,sample=data))
    check(digest(raw)==rec["stdout"] and rec["exit"]==rec["stderr_bytes"]==0,"exact stdout")
    rows=[]
    stamp=0
    previous=None
    for h,(r,p) in enumerate(zip(data["rows"],data["probes"],strict=True),1):
        reload_ns,probe_ns,admission,activation,pools=p
        check(reload_ns==0 and natural(probe_ns) and probe_ns>0,"steady with probes")
        check(len(r)==13 and all(map(natural,r)) and min(r[:8])>0 and
              sum(r[:-1])+probe_ns<=r[-1]-stamp,"disjoint receiver timers")
        for pos,lag in ((8,5),(10,6)):
            check(all((t>0)==populated(h-lag) for t in r[pos:pos+2]),"scheduled queries")
        stamp=r[-1]
        a,b=counters(admission,0,r[5]),counters(activation,1,r[6])
        previous=pool_progress(previous,pools)
        row={k:a[k]+b[k] for k in FIELDS}
        row.update(h=h,admit=a,activate=b,receiver_wall_ns=r[5]+r[6],pools=pools)
        rows.append(row)
    check([sum(r[k] for r in rows) for k in OLD.HISTORY[-5:]]==data["authenticated_bindings"],
          "same-owner binding counter coverage")
    phases=[data[k] for k in ("opened","online","closed","reopened","restored")]+data["requery"]
    check(len(phases)==7 and all(map(natural,phases)) and data["online"]>=stamp and min(phases)>0
          and rec["wall_ns"]>=data["checked"]>=sum(phases) and rec["cpu_ns"]>0,"life cycle timing")
    return rows


def verified(folder):
    meta=packed(folder/"receipt.json")
    n=meta["height"]
    check(n in LENGTHS and meta["model"]==MODEL and meta["script"]==CALLER.sha(HERE/"run.py")
          and meta["caller"]==digest(generated(OLD)) and meta["flags"]==CALLER.FLAGS,"pinned caller")
    build=meta["build"]
    ref=packed(OWNER/"observations/receipt.json")["build"]
    check(all(build[k]==ref[k] for k in ("revision","rustc","profiles"))
          and set(build["linked"])==set(CALLER.LIBS) and
          all(map(valid,[build["cargo_json"],build["binary"],*build["linked"].values()])),"Node profile")
    same={k:build[k]==ref[k] for k in ("linked","cargo_json")}
    histories={}
    for b in set(ORDER):
        histories[b]=packed(folder/f"history-{b}.json")
        verify_history(histories[b],n,b)
    records=[]
    for i,(r,b) in enumerate(zip(meta["runs"],ORDER,strict=True)):
        check((r["batch"],r["index"])==(b,i),"fixed order")
        s=packed(folder/f"sample-{i}.json")
        records.append((b,sample(s,r,histories[b],n)))
    return records,same


def describe(folder):
    records,same=verified(folder)
    from growth import report
    return report(records,same)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,nargs="?",default=HERE/"observations")
    print(json.dumps(describe(parser.parse_args().folder),sort_keys=True,indent=1))
