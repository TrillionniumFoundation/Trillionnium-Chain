"""Recheck both store lifetimes and all original source and receiver observations."""
import argparse
import json
from pathlib import Path
import sys
import rolling_store as v
from rolling_store import check,digest,HERE
sys.path.insert(0,str(HERE.parent/"v10b_quota_handoff"))
import receipt as r
from receipt import read,live,H,compact

PLAN=[[115,250],[120,1500],[120,1000],[115,1000],[115,1500],[120,250],[120,250],[115,1500],[115,1000],[120,1000],[120,1500],[115,250]]
JOBS=[("pilot",9,0,"smoke")]+[("live-"+str(i),k,ms,"paced")for i,(k,ms) in enumerate(PLAN)]
ID="b8d1d27643a731c0e582cb8631492677bee19707ab621662eab984b101198826"


def verify(x,tag,ref,k,n,last,ms,obj,result):
    H.replay(obj,n,256,live.v.reference(256))
    prior=x["prior"]
    cut,old_open,old_closed,answered,new_open=prior
    check(0<old_open<x["rows"][0][2] and x["rows"][k-1][-1]<old_closed and
          0<new_open<x["opened"]<=x["rows"][k][2],"separate observer clocks")
    check(cut==k and x["previous_bindings"]==[k,0,k,0,0] and x["bindings"]==[n-k,0,n-k,0,0],
          "independent counters")
    check(answered==sum(row[1]<=k for row in ref["responses"]),"prefix responses")
    check(len(x["probes"])==len(x["rows"])==n,"all archived heights")
    check(result["batch"]==256 and result["n"]==n and result["exit"]==result["stderr_bytes"]==0 and
          result["wall_ns"]>=obj["sample"]["checked"]+old_closed+x["tail"]["checked"],"owner clock envelope")
    check(digest(compact(obj))==result["stdout"],"process bytes")
    check(x["cadence"]==ms*10**6,"launch interval")
    r.same(x,ref)
    live.live(x["tail"],n,last,x["cadence"],obj["history"]["timestamp"],x["rows"][-1][-1])
    genesis=obj["history"]["timestamp"]
    prev=None
    differences={}
    for h,(row,p,base) in enumerate(zip(x["rows"],x["probes"],live.v.reference(256)[:n],strict=True),1):
        if h in (1,k+1):
            prev=None
            stamp=old_open if h==1 else x["opened"]
        check(row[:2]==[h,genesis+10*n] and len(row)==9 and stamp<=row[2] and
              all(a<b for a,b in zip(row[2:],row[3:])),"archived height order")
        stamp=row[-1]
        prev=H.pool_progress(prev,p[2])
        for step,scope in enumerate(("admit","activate")):
            stats=H.counters(p[step],step,row[4+2*step]-row[3+2*step])
            for key in H.COUNT_FIELDS:
                delta=stats[key]-base[scope][key]
                if delta:
                    check(h>k,"same counts before closing store")
                    rec=differences.setdefault(scope+"."+key,[0,0])
                    rec[0]+=1
                    rec[1]+=delta
    return differences


def collect(folder,raw=None,total=len(JOBS)):
    if raw:
        folder.mkdir()
        doc=dict(header=read(raw/"receipt.json"),plan=read(raw/"schedule.json"),jobs=[])
    else:
        doc=read(folder/"receipt.json")
    header=doc["header"]
    base=read(live.HERE/"observations/steady.json")["build"]
    check(doc["plan"]==PLAN and header["test"]==v.PIN==digest(v.generate()) and
          header["flags"]==v.previous.CALLER.FLAGS and header["build"]["binary"]==ID and
          all(base[q]==header["build"][q]for q in ("cargo_json","linked","rustc","profiles","revision")),
          "same library build")
    references={tag:live.recover(live.HERE/"observations",tag)[1]for tag in ("smoke","paced")}
    rows=[]
    for i,(name,k,ms,tag) in enumerate(JOBS[:total]):
        pieces=("producer","prefix","probes","tail")
        if raw:
            doc["jobs"].append(read(raw/name/"checked.json"))
            obj=read(raw/name/"native.json")
            x=obj["joining"]
            check(x.pop("responses")==references[tag]["responses"],"source replies")
            for part,data in zip(pieces,(obj["sample"],x,x.pop("probes"),x.pop("tail")),strict=True):
                blob=compact(data)
                sealed=H.encode(blob)
                check(len(sealed)<120000 and H.decode(sealed)==blob,"record")
                (folder/f"{name}-{part}.z64").write_bytes(sealed)
        meta=doc["jobs"][i]
        totals=r.control.resource(meta,25)
        n,last,_=live.a.STAGES[tag]
        sample,x,p,t=[json.loads(H.decode((folder/f"{name}-{q}.z64").read_bytes())) for q in pieces]
        x.update(probes=p,tail=t,responses=references[tag]["responses"])
        obj=dict(history=H.history(n,256),joining=dict(sorted(x.items())),sample=sample)
        diff=verify(x,tag,references[tag],k,n,last,ms,obj,meta["run"])
        rows.append((name,k,ms,totals,x,diff))
    check(len(rows)==len(doc["jobs"])==total,"all runs")
    if raw:
        (folder/"receipt.json").write_bytes(compact(doc))
    return rows


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path)
    p.add_argument("folder",type=Path)
    a=p.parse_args()
    if a.archive:
        collect(a.folder,a.archive)
    print("verified",len(collect(a.folder)),"streams")
