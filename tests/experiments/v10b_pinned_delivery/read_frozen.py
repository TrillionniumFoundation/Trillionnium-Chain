"""Match each served payload with the exact native reply at the selected point."""
import argparse
import json
from pathlib import Path
import frozen as v
from frozen import check,digest,HERE
import collect_overlap as old
from collect_overlap import r,read,live,H,compact,comparison,verify_original

PLAN=[["inline",1000],["worker",1000],["worker",1150],["inline",1150],["inline",1150],["worker",1150],["worker",1000],["inline",1000]]
JOBS=[("pilot"+str(i),9,0,"smoke",name)for i,name in enumerate(("inline","worker"))]
JOBS+=[("turn-"+str(i),120,ms,"paced",mode)for i,(mode,ms) in enumerate(PLAN)]
ID="93f335267b382dc512b817cf35301db8be8087941e5f9b723bf01f7817c622fc"
S=10**9


def turns(x,n,last,genesis,mode):
    tail=x["tail"]
    check(tail["mode"]==mode and mode in ("inline","worker"),"mode")
    old.turns(dict(x,tail=dict(tail,mode="copy")),n,last,genesis,"copy")
    trace=tail["trace"]
    pending={(r[0]-6,d):r for r in trace for d in (6,8)if r[0]-6>n and (r[0]-7)%16<10}
    check(len(pending)==(last-n)*20//16==len(tail["requests"]),"complete service plan")
    previous=0
    issued={}
    for due,period,sent,tip,start,end,reply in tail["requests"]:
        origin,h=reply[:2]
        r=pending.pop((origin,period))
        check(h==r[0]==origin+6 and tip==r[1] and due==r[8]+period*S,"version, tip and due")
        check(previous<start<end and start>=max(sent,due)and r[13]<=sent<=r[14],"service clock")
        check(issued.setdefault(origin,sent)==sent,"single ownership transfer")
        live.details(reply,origin,h,genesis)
        check(reply[3] is True and [z for z in r[16]if z[0]==origin]==[reply],"exact response")
        previous=end
    check(not pending and max(previous,trace[-1][14])<tail["served"]<tail["closed"],"actual end")


def compare_runs(rows):
    old.compare_runs(rows)
    common={}
    for _,_,_,_,x,_ in rows:
        for record in x["tail"]["requests"]:
            answer=record[-1]
            k=tuple(answer[:2])
            check(common.setdefault(k,answer)==answer,"same bytes at identical point")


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
                check(len(sealed)<180000 and H.decode(sealed)==blob,"record")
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
