"""Verify the rolling authenticated copies and all prior receiver facts."""
import argparse
import json
from pathlib import Path
import rollover as v
from rollover import check,digest,HERE
import store_trace as t
from store_trace import r,read,live,H,compact

import observe as prior

PLAN=[[name,1000] for name in ("serial","copy","copy","serial","copy","serial","serial","copy")]
JOBS=[("pilot0",9,0,"smoke","serial"),("pilot1",9,0,"smoke","copy")]
JOBS+=[("turn-"+str(i),120,ms,"paced",mode)for i,(mode,ms) in enumerate(PLAN)]
ID="fae19c917ae118f1393858698d73bdb9811c370b7d94bf98c54c9bf9bd992716"


def turns(x,n,last,genesis,mode):
    tail=x["tail"]
    check(tail["mode"]==mode and mode in ("serial","copy"),"mode")
    # Only the checkpoint shape is shared with the historical window run.
    seq=prior.turns(dict(x,tail=dict(tail,mode="reuse")),n,last,genesis,"reuse")
    for j,p in enumerate(seq):
        limit=16*j+7
        r=tail["trace"][limit-1]
        cut=p["times"]
        check(cut[4]<p["retired"]<p["released"]<r[14],"quiescent handoff")
        if mode=="copy":
            check(p["copy_bytes"]>0 and p["copy_bytes"]%512==0 and
                  len(p["sqlite"].split("."))==3 and
                  p["old_probe"]==p["after"][:1] and p["old_probe"][0][3],"predecessor still served")
        else:
            check((p["copy_bytes"],p["sqlite"],p["old_probe"])==(0,"",[]),"serial control")
        check(p["walked"]==limit and p["read_total"]==sum(z[2]for z in tail["trace"][:limit])
              and p["read_total"]>p["historical_bytes"],"native parent walk")
    return seq


def compare_runs(rows):
    older=prior.collect(prior.HERE/"observations")
    def facts(x):
        return [{a:b for a,b in q.items()if a not in ("times","restored","retired","released","copy_bytes","sqlite","old_probe")}
                for q in x["tail"]["switches"]]
    for name,k,ms,res,x,delta in rows:
        expected=older[1 if name.startswith("pilot")else 2][4]
        check(facts(x)==facts(expected),"same persisted bytes and all pre/post switch responses")


verify_original=t.verify
comparison=prior.comparison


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
    for i,(name,k,ms,tag,mode) in enumerate(JOBS[:total]):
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
        check(meta["volume"]=="tmpfs" and meta["mode"]==mode,"recorded storage")
        totals=r.control.resource(meta,25)
        n,last,_=live.a.STAGES[tag]
        sample,x,p,t=[json.loads(H.decode((folder/f"{name}-{q}.z64").read_bytes())) for q in pieces]
        x.update(probes=p,tail=t,responses=references[tag]["responses"])
        obj=dict(history=H.history(n,256),joining=dict(sorted(x.items())),sample=sample)
        turns(x,n,last,obj["history"]["timestamp"],mode)
        diff=verify_original(x,tag,comparison(references[tag],x),k,n,last,ms,obj,meta["run"])
        rows.append((name,k,ms,totals,x,diff))
    check(len(rows)==len(doc["jobs"])==total,"all runs")
    if raw:
        (folder/"receipt.json").write_bytes(compact(doc))
    compare_runs(rows)
    return rows


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path)
    p.add_argument("folder",type=Path)
    a=p.parse_args()
    if a.archive:
        collect(a.folder,a.archive)
    print("verified",len(collect(a.folder)),"streams")
