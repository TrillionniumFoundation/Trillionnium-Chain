"""Verify the repeated native handovers against the original one-switch replies."""
import argparse
import json
from pathlib import Path
import switch as v
from switch import check,digest,HERE
import store_trace as t
from store_trace import r,read,live,H,compact

PLAN=[["window",1000],["full",1000],["full",250],["window",250],["window",250],["full",250],["full",1000],["window",1000]]
JOBS=[("pilot0",9,0,"smoke","full"),("pilot1",9,0,"smoke","window")]
JOBS+=[("turn-"+str(i),120,ms,"paced",mode)for i,(mode,ms) in enumerate(PLAN)]
ID="73c495e3f5b36ad470e6dd3a0008b18fb3f02089118b6872a2698a24f7435341"


def turns(x,n,last,genesis,mode):
    tail=x["tail"]
    sequence=tail["switches"]
    trace=tail["trace"]
    check(tail["mode"]==mode and tail["progress"]==sequence[0] and
          len(sequence)==(last-n)//16,"handover count")
    for j,p in enumerate(sequence):
        idx=6+16*j
        h=n+idx+1
        check(p["height"]==h and p["before"]==p["after"],"same answers across reopen")
        check(v.previous.valid(p["tag"]) and v.previous.valid(p["committed"]),"snapshot and completed set")
        times=[trace[idx][13],*p["times"][:4],p["restored"],p["times"][-1],trace[idx][14]]
        check(len(times)==8 and all(a<b for a,b in zip(times,times[1:])),"ordered owner transitions")
        omit=10*j if mode=="window" else 0
        check(p["omitted"]==omit and p["historical_bytes"]==
              (sum(row[2]for row in trace[:16*j])if omit else 0),"historical packet bytes")
        wanted=[i for i in range(n+1,h+1)if (i-1)%16<10][omit:]
        for row,height in zip(p["before"],wanted,strict=True):
            live.details(row,height,h,genesis)
        check(sum(not row[3]for row in p["before"])==6 and
              p["before"][-7:-5]==list(reversed(trace[idx][16])) and
              trace[idx][15]==256*(1+10*j),"both original depths and all queries")
        check(p["bytes"]>sum(row[5]for row in p["before"]),"persisted reply and query bytes")
    return sequence


def comparison(ref,x):
    # The new artifact also stores a completed-set digest. Compare the original
    # responses, IDs, answers and counts. Check the two new fields across runs.
    p=dict(ref["tail"]["progress"])
    for key in ("bytes","tag"):
        p[key]=x["tail"]["progress"][key]
    return dict(ref,tail=dict(ref["tail"],progress=p))


def compare_runs(rows):
    first={}
    groups={}
    for name,k,ms,res,x,delta in rows:
        mode=x["tail"]["mode"]
        for p in x["tail"]["switches"]:
            n=len(x["rows"])
            key=n,p["height"]
            stable=p["committed"],p["before"][-7:]
            check(first.setdefault(key,stable)==stable,"identical completed set and current responses")
            key2=key,mode
            snapshot=(p["tag"],p["bytes"],p["before"],p["omitted"],p["historical_bytes"])
            check(groups.setdefault(key2,snapshot)==snapshot,"same checkpoint across schedules")
    if len(rows)==len(JOBS):
        check(len(first)==6 and len(groups)==12,"two pilot and ten live checkpoint shapes")
        for key in first:
            full,window=groups[(key,"full")],groups[(key,"window")]
            if key[1]==key[0]+7:
                check(full==window,"first switch equivalent")
            else:
                check(window[1]<full[1] and window[4]>full[4]==0 and window[2]==full[2][-7:],
                      "smaller checkpoint with retained reads")

verify_original=t.verify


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
