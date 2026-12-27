"""Cross-check repeated queries against their inclusion, due time and actual reader."""
import argparse
import json
from pathlib import Path
import change_demand as v
from change_demand import check,digest,HERE
import collect_overlap as old
from collect_overlap import r,read,live,H,compact,comparison,verify_original

PLAN=[["copy",1150],["serve",1150],["serve",1300],["copy",1300],["copy",1300],["serve",1300],["serve",1150],["copy",1150]]
JOBS=[("pilot"+str(i),9,0,"smoke",name)for i,name in enumerate(("copy","serve"))]
JOBS+=[("turn-"+str(i),120,ms,"paced",mode)for i,(mode,ms) in enumerate(PLAN)]
ID="19f364d7bbaf5b5183abfa6c45bd71d705b34473fc464aa15d3b0f437355d7c2"
S=10**9


def turns(x,n,last,genesis,mode):
    tail=x["tail"]
    check(tail["mode"]==mode and mode in ("serial","copy","serve"),"mode")
    arm="serial"if mode=="serial"else"copy"
    old.turns(dict(x,tail=dict(tail,mode=arm)),n,last,genesis,arm)
    trace=tail["trace"]
    changes=tail["switches"]
    pending=sorted((r[8]+d*S,d,r[0]-6)for r in trace for d in (6,8)
                   if r[0]-6>n and (r[0]-7)%16<10)
    pending.extend((r[13],0,r[0]-6)for r in trace if(r[0]-n)%16==7)
    pending.sort()
    check(len(pending)==(last-n)*21//16==len(tail["requests"]),"complete service plan")
    previous=0
    # The repeat read becomes known at confirmation of its sixth successor.
    # Preserve the global demand schedule and check the earliest released
    # tuple, even if a globally earlier due request is still unknown.
    for observed in tail["requests"]:
        due,period,epoch,retiring,start,end,reply=observed
        origin,h=reply[:2]
        known=[x for x in pending if x[2]+6<=h]
        check(known and known[0]==(due,period,origin)and h<=last,"earliest known schedule index")
        pending.remove(known[0])
        check(type(retiring)is bool and previous<start<end and start>=due,"serial service")
        live.details(reply,origin,h,genesis)
        check(reply[3] is True,"positive read")
        if retiring:
            c=changes[epoch-1]
            check(mode=="serve" and c["height"]==h and c["times"][1]<=start<end<=c["retired"],
                  "retiring reader")
        else:
            check(epoch==1+sum(c["height"]<=h for c in changes),"current reader ID")
            check(trace[h-n-1][14]<=start and (h==last or end<=trace[h-n][9]),"stable active view")
        previous=end
    check(not pending,"every original planned read exactly once")
    check(max(previous,trace[-1][14])<tail["served"]<tail["closed"],"actual end")


def compare_runs(rows):
    # Timed reads can have different current heights. Their complete answers
    # must agree whenever both the inclusion and observed heights agree.
    old.compare_runs(rows)
    common={}
    for _,_,_,_,x,_ in rows:
        t=x["tail"]
        def add(a):
            k=(a[0],a[1])
            check(common.setdefault(k,a)==a,"identical response at a common view")
        for r in t["trace"]:
            for a in r[16]:
                add(a)
        for row in t["requests"]:
            add(row[-1])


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
