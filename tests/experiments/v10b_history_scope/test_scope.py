"""Reproduce the two scopes, three original walks and balanced extraction experiment."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

import analyze_walks as z
import finite
import held_out
import setup_scope
from analyze_walks import check,v,a

PLAN="10db2b8cc9079eebd7b3b104399d01058e50617e9f93f9c2beb061dd683a606e"


def source(root):
    check(v.digest((v.HERE/"PLAN.md").read_bytes())==PLAN,"original plan")
    check(a.digest(a.generate())==a.PIN,"same original observer")
    if not root:
        return
    old,new=setup_scope.audit(root.resolve(),False)
    check({n:v.digest(raw) for n,raw in new.items()}==a.PATCHED,"only pinned additions")
    reader=new[setup_scope.PATH].decode().split("\n// Test-only observer.",1)[0]
    drop=("experiment_event(","experiment_open(","experiment_close(")
    restore="".join(line for line in reader.splitlines(keepends=True) if not line.strip().startswith(drop))
    check(restore.encode()==old[setup_scope.PATH],"no original reader statements changed")
    scope=new[setup_scope.SCOPE].decode()
    helper=(v.HERE/"stamp.rs.in").read_text()
    scope=scope.replace("\n"+helper,"")
    restore="".join(r for r in scope.splitlines(keepends=True) if not r.strip().startswith(
        ("experiment_serial:","super::experiment_gate(")))
    check(restore.encode()==old[setup_scope.SCOPE],"unchanged prior owner predicates")
    for term in ("point(kind)","wanted.pos","ORDER BY wanted.pos","tx.commit()"):
        check(term in new[setup_scope.PATH].decode(),"separate extraction")


def tables(folder):
    out=z.reports(folder)
    out["held_out"]=held_out.report(folder)
    return out


def series():
    folder=a.HERE/"observations"
    raw=tables(folder)
    for k,value in raw.items():
        check((a.HERE/(k+".json")).read_bytes()==value,"reconstruct "+k)
    report={k:json.loads(w) for k,w in raw.items()}
    for stage,(x,m) in v.read(folder).items():
        r=report["summary"][stage]
        n=r["rows"]
        observed=r["scope"]
        h=r["last"]
        hashes=report["extraction"][stage]["summed"]
        check(hashes["1"]["queries"]==5*h+3,"point SQL positions")
        check(all(q["typed_rows"]==hashes["1"]["typed_rows"] for q in hashes.values()),
              "all positions preserved")
        check(r["native"]["admit"]["admission_persistence_calls"]==n and
              r["native"]["activate"]["atomic_calls"]==n,"original two commits")
        check(r["recovered"]==h//16*2560 and r["positive"]==n//16*2560,"same confirmations")
        check(hashes["1"]["typed_rows"]==report["held_out"][stage]["selected"]["returned"],
              "all extracted rows retained")
        if stage=="control":
            check(observed is None,"untraced control")
            continue
        check(observed["same_admission_scope"]==observed["bracketed_and_eligible"]==
              observed["distinct_activation_scope"]==n,"original owner and gates")
        roles=observed["role"]
        for label,flag in [("publication",[1,1,0,0]),("old_active",[1,1,1,2]),("new_active",[1,1,0,1])]:
            check(roles[label]["flags"]==[[*flag,n]] and roles[label]["maximum_ineligible"]==0,
                  "actual eligibility and active role")
        seen=set()
        for meter in x["tail"]["meters"]:
            u,w=meter[0]
            y=meter[1][0]
            check(u[0]==w[0] and u[0] not in seen and y[0] not in seen and u[0]!=y[0],"distinct scopes")
            seen.update((u[0],y[0]))
            check(u[4]<w[4]<w[17] and y[4]<y[17] and w[19]>0,"original gate activity")
        check(observed["combined"]["iterations"]==sum(3*r[0]+2 for r in x["tail"]["trace"]),"walk sizes")
    print("verified",len(report["summary"]),"processes and",len(raw),"tables")


def altered():
    raw,_,meta=v.recover(a.HERE/"observations","smoke")
    for i in range(10):
        payload=json.loads(raw)
        t=payload["joining"]["tail"]
        if i==0:
            t["meters"][0][0][1][5]+=1
        if i==1:
            t["meters"][1][0][0][13]+=1
        if i==2:
            t["meters"][2][0][1][16]+=1
        if i==3:
            t["meters"][3][1][0][6]=0
        if i==4:
            t["extracts"][0][5]-=1
        if i==5:
            t["extracts"][1][3]=1
        if i==6:
            t["extracts"][-1][6]-=1
        if i==7:
            t["peak"]=2*1024*1024
        if i==8:
            t["progress"][1]["before"][1][3]=True
        if i==9:
            t["extract_ns"]=0
        data=v.compact(payload)
        m=deepcopy(meta)
        m["runs"][0]["stdout"]=v.digest(data)
        try:
            v.case("smoke",data,m)
        except ValueError:
            continue
        raise ValueError("inconsistent observation accepted")
    print("rejected ten inconsistent observations")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    args=parser.parse_args()
    source(args.source)
    print("walks",finite.suffix(),"ordinal comparisons",finite.ordinals())
    series()
    altered()
