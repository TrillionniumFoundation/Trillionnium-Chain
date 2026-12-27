"""Check both horizon lengths against earlier native 80 and 160 block controls."""
import argparse
import json
from pathlib import Path
import sys
import horizon as v
from horizon import HERE,check,digest
import read_frozen as prior
from read_frozen import turns,r,live,H,verify_original,comparison,read,compact
sys.path.insert(0,str(HERE.parent/"v10b_reserved_service"))
import verify_reserved as long_run

PLAN=[[208,1150],[288,1150],[288,1300],[288,1450],[288,1450],[288,1300],[288,1150],[208,1150]]
JOBS=[("turn-"+str(i),120,ms,last,"worker")for i,(last,ms)in enumerate(PLAN)]
ID="1463cd4281aa9a38c22854649184dcf0f1b87494241189ca21d0a066a48c3b96"


def compare_runs(rows):
    previous=prior.old.prior.collect(prior.old.prior.HERE/"observations")[2][4]
    def facts(x):
        return [{a:b for a,b in q.items()if a not in
                 ("times","restored","retired","released","copy_bytes","sqlite","old_probe")}
                 for q in x["tail"]["switches"]]
    known=facts(previous)
    answers={}
    lengths={}
    for name,k,ms,t,x,d in rows:
        fs=facts(x)
        check(fs[:5]==known and lengths.setdefault(len(fs),fs)==fs,"stable checkpoints by horizon")
        for a in x["tail"]["requests"]:
            key=tuple(a[-1][:2])
            check(answers.setdefault(key,a[-1])==a[-1],"same receipt")
    check(set(lengths)<=set([5,10]),"handoffs")


def criteria():
    ordinary=live.recover(live.HERE/"observations","paced")[1]
    extended=long_run.recover(long_run.HERE/"observations","clear")[1]
    tail=extended["tail"]
    check(ordinary["responses"]==extended["responses"] and
          all(z[:6]+z[15:]==y[:6]+y[15:]for z,y in zip(
              ordinary["tail"]["trace"],tail["trace"][:80],strict=True)),"pinned prefix")
    return {208:ordinary,288:dict(extended,tail=dict(tail,progress=tail["progress"][0]))}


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
    references=criteria()
    rows=[]
    for i,(name,k,ms,tag,mode) in enumerate(JOBS[:total]):
        pieces=("producer","prefix","probes","tail","early","late","replies","terminal")
        if raw:
            doc["jobs"].append(read(raw/name/"checked.json"))
            obj=read(raw/name/"native.json")
            x=obj["joining"]
            check(x.pop("responses")==references[tag]["responses"],"source replies")
            t=x.pop("tail")
            stream=t.pop("trace")
            final=t.pop("rechecked")
            replies=t.pop("requests")
            packed=(obj["sample"],x,x.pop("probes"),t,stream[:80],stream[80:],replies,final)
            for part,data in zip(pieces,packed,strict=True):
                blob=compact(data)
                sealed=H.encode(blob)
                check(len(sealed)<180000 and H.decode(sealed)==blob,"record")
                (folder/f"{name}-{part}.z64").write_bytes(sealed)
        meta=doc["jobs"][i]
        check(meta["volume"]=="tmpfs" and meta["mode"]==mode,"recorded storage")
        totals=r.control.resource(meta,25)
        n,last=128,tag
        sample,x,p,t,early,late,replies,final=[json.loads(H.decode((folder/f"{name}-{q}.z64").read_bytes())) for q in pieces]
        t.update(trace=early+late,requests=replies,rechecked=final)
        t=dict(sorted(t.items()))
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
