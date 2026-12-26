"""Recover original two-owner streams in a shared transient CPU budget."""
import argparse
import json
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/x) for x in ("v10b_rolling_catchup","v10b_quota_entry")]
import verify_stream as live
import read_entry as control
from verify_stream import compact,check,digest
H=live.v.prior
PLAN=[["paced",25],["paced",100],["renew",100],["renew",25],["busy",25],["busy",100],["busy",100],["busy",25],["renew",25],["renew",100],["paced",100],["paced",25]]
JOBS=[("pilot","smoke",25)]+[("s"+str(i),stage,pct)for i,(stage,pct)in enumerate(PLAN)]
ID="2f0011753a1235bd2d491268f6d24c6fab11332b349e0360c256e8ad7b6b215a"


def read(path):
    return json.loads(path.read_bytes())


def same(x,ref):
    check(x["responses"]==ref["responses"],"prefix replies")
    a,b=x["tail"],ref["tail"]
    check(a["rechecked"]==b["rechecked"] and a["distinct"]==b["distinct"],"terminal recovery")
    check(all(a["progress"][k]==b["progress"][k]for k in ("before","after","tag","bytes")),"handover")
    for p,q in zip(a["trace"],b["trace"],strict=True):
        check(p[:6]+p[15:]==q[:6]+q[15:],"every live receipt and work count")


def archive(raw,dest):
    dest.mkdir()
    run=read(raw/"receipt.json")
    doc=dict(schedule=read(raw/"schedule.json"),header=run,rows=[])
    for label,stage,pct in JOBS:
        s=read(raw/label/"checked.json")
        control.resource(s,pct)
        doc["rows"].append(s)
        payload=(raw/label/"native.json").read_bytes()
        original=live.case(stage,payload,dict(**run,runs=[s["run"]],stage=stage))
        x=dict(original["joining"])
        del x["responses"]
        parts=(original["sample"],x,x.pop("probes"),x.pop("tail"))
        for suffix,piece in zip(("producer","prefix","probes","tail"),parts,strict=True):
            b=compact(piece)
            enc=H.encode(b)
            check(len(enc)<120000 and H.decode(enc)==b,"compressed bytes")
            (dest/f"{label}-{suffix}.z64").write_bytes(enc)
    (dest/"receipt.json").write_bytes(compact(doc))


def load(folder=D/"observations"):
    doc=read(folder/"receipt.json")
    check(doc["schedule"]==PLAN,"order")
    header=doc["header"]
    check(header["build"]["binary"]==ID and header["build"]["cargo_json"]==
          read(live.HERE/"observations/steady.json")["build"]["cargo_json"],"stream")
    controls={stage:live.recover(live.HERE/"observations",stage)[1]for _,stage,_ in JOBS}
    data=[]
    for (label,stage,pct),item in zip(JOBS,doc["rows"],strict=True):
        resources=control.resource(item,pct)
        ref=controls[stage]
        sample,x,probes,tail=[json.loads(H.decode((folder/f"{label}-{suffix}.z64").read_bytes()))
                              for suffix in ("producer","prefix","probes","tail")]
        x.update(probes=probes,tail=tail,responses=ref["responses"])
        n=live.a.STAGES[stage][0]
        payload=compact(dict(history=H.history(n,256),joining=dict(sorted(x.items())),sample=sample))
        live.case(stage,payload,dict(**header,runs=[item["run"]],stage=stage))
        same(x,ref)
        data.append((label,stage,pct,resources,x))
    return data


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path)
    p.add_argument("folder",type=Path)
    a=p.parse_args()
    if a.archive:
        archive(a.archive,a.folder)
    print("verified",len(load(a.folder)),"streams")
