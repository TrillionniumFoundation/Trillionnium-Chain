"""Independently check all nine authorized operations and their exact owner checkpoints."""
import argparse
import base64
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import zlib

import pin
from pin import (HERE,ACTIVE,V,history,sha,short,catalog,require,inputs,ROSTERS,EXTRA)
from check_catalog import Plan,cases,ident


def digest(x):
    return sha(short(x).encode())


def unpack(a):
    authority=argparse.Namespace(records=ACTIVE/"records",candidate=a.candidate,work=None,deps=None,cargo=None)
    with redirect_stdout(io.StringIO()):
        history.verify(authority)
        old,original,base=history.unpack(authority)
    m=json.loads((a.records/"metadata.json").read_bytes())
    require(m["revision"]==V and m["source"]==sha((authority.records/"metadata.json").read_bytes())
            and m["driver"]==sha((HERE/"pin.py").read_bytes()) and m["rustc"].startswith("rustc 1.95.0 ")
            and m["source_files"][1]==old["copy"][1] and m["candidate"]==old["candidate"] and
            set(m["rlibs"])==set(catalog.ARTIFACTS) and m["probe"]["inputs"]["owner.rs"]==sha((HERE/"owner.rs").read_bytes()),
            "public candidate, paired stopped source and observer pins")
    if a.candidate:
        require(m["probe"]["inputs"]=={k:sha(v) for k,v in inputs(a.candidate).items()},"observer assembly")
    if a.deps:
        require(m["rlibs"]=={k:sha(p.read_bytes()) for k,p in
                history.prev.artifacts(a.deps.resolve(),a.cargo).items()},"unmodified candidate libraries")
    if a.work:
        work=a.work/"probe"
        require(sha((work/"test").read_bytes())==m["probe"]["binary"] and
                all(Path(name).name==name and sha((work/name).read_bytes())==value
                    for name,value in m["probe"]["inputs"].items()),"native observer binary")
        require(not any((a.work/"current"/f).exists() for f in ROSTERS),"no application Task or seed files")
    blob=(a.records/"steps.txt").read_bytes()
    require(m["pack"]==[len(blob),sha(blob)],"complete response packet")
    rows=json.loads(zlib.decompress(base64.b64decode(blob)))
    for k in ("recover","advance-closed","verify"):
        rows[k]=base[k]
    keys={"recover","advance-closed","verify"}
    for i in range(9):
        keys.update(f"{i}.{x}" for x in ("preview","await","apply","match","confirm"))
        if i in (0,1,8):
            keys.add(f"{i}.again")
    require(keys==set(rows)==set(m["trace"]) and len(keys)==51 and
            len(m["intents"])==len(m["copies"])==9,"all observed boundaries")
    for k,r in rows.items():
        wall,cpu,status,h,usage=m["trace"][k]
        require(wall>0 and min(cpu)>=0 and min(usage)>0 and status==0 and h==digest(r),"response "+k)
        if a.work:
            require(json.loads((a.work/(k+".out")).read_bytes())==r,"raw response "+k)
    return m,rows,original,base


def steps(p):
    # Independent reconstruction from the public model and retention fixture.
    # The producer enumerates the ordinary owner plan. The verifier uses
    # the public preimage model to derive both root and member identities.
    for k in (85,86,78,79,80,81,82,83,84):
        root=k>=85
        index=k-85 if root else min(i for i,members in enumerate(p.groups) if k in members)
        rid,_,version=p.roots[index]
        yield k,["root" if root else "member",rid.hex(),ident(p.base+k,1).hex(),
                 ident(p.base+k,2).hex(),p.effects[k],version.hex()]


def verify(a):
    m,rows,original,base=unpack(a)
    chain=original["fund"]["chain"]
    p=Plan(8,chain,cases())
    final=base["verify"]
    point=final["end"]
    report=final["after"]
    j=report["journal_root"]
    require(report["sequence"]==837 and point[0]==110 and final["money"]==[47994,0,0,0],
            "frozen branch and native payment readback")
    scope=[chain[k] for k in ("network","parameters","genesis")]+[
        point,837,j,ident(8,5).hex(),p.plan,p.retained.hex()]
    active={0,1}
    members=set(range(78,85))
    def current():
        protected=set().union(*(set(p.groups[i]) for i in active))
        occupancy=sum(p.sizes[k] for k in members)
        inactive=sum(p.sizes[k] for k in members-protected)
        return [p.anchors[5-len(active)].hex(),2,len(active),0,len(active),len(active),
                p.metadata_bytes,7,occupancy,0,inactive,131278,0]
    require(current()==base["inventory"]["inventory"][1][1][1:],"generation 4")
    before=current()
    pins=[]
    for i,(k,job) in enumerate(steps(p)):
        tag=f"{i}."
        isroot=job[0]=="root"
        if isroot:
            active.remove(k-85)
            reply=[job[2],110,point[1],110]
        else:
            require(not active,"no outstanding root at member retirement")
            members.remove(k)
            reply=[job[2],p.sizes[k],p.payloads[k],0]
        after=current()
        old,new=before[0],after[0]
        expected={"index":i,"scope":scope,"operation":job,"before":before,"after":after,"return":reply}
        require(rows[tag+"preview"]==expected,"precommitted operation and owner result "+str(i))
        if i==0:
            require(after==base["pin-root"]["after"][1:],"first successful native retirement")
        b,h,t=m["intents"][i]
        require(t>=0 and [b,h]==[len(short(expected).encode()),digest(expected)],"exact intent")
        copied,usage,pinpair=m["copies"][str(i)]
        require(copied>0 and min(usage)>0 and pinpair==[44,sha(bytes.fromhex(old))],"stopped copy base")
        require(rows[tag+"await"]==["await-owner",old,old,before,before,False,False,j],
                "no unobserved execution or checkpoint movement")
        require(rows[tag+"apply"]==["owner-completed",old,old,before,after,True,False,j],
                "one native operation and unchanged prior application pin")
        require(rows[tag+"match"]==["matched",old,new,after,after,not isroot,isroot,j],
                "exact target recheck before promotion")
        done=["checkpointed",new,new,after,after,False,False,j]
        require(rows[tag+"confirm"]==done,"fresh exact open")
        if i in (0,1,8):
            require(rows[tag+"again"]==done,"repeated read and marker")
        if a.work:
            for name in ("intent","matched","done"):
                path=a.work/"current"/f"{name}-{i}.json"
                require(path.read_bytes()==short(expected).encode(),"durable "+name)
            shadow=a.work/f"prior-{i}"
            require((shadow/"catalog-8.pin").read_bytes()==bytes.fromhex(old),
                    "preview did not advance the application pin")
        pins.append([i,int.from_bytes(bytes.fromhex(new)[4:12],"big"),after[8],after[10]])
        before=after
    require(before==final["inventory"][1][2][1:] and before[8]==before[10]==0,"native terminal inventory")
    if a.work:
        require((a.work/"current/catalog-8.pin").read_bytes()==p.anchors[-1],"final exact anchor")
    print("PASS 9 intents, 2 exact anchor advances, 7 member readbacks, 3 confirmation repeats")
    print("index / generation / occupied / retired-only",pins)
    print("M12",j,report["sequence"],"observed native payments",final["owner_checks"])
    print("intent bytes",sum(r[0] for r in m["intents"]),"copy logical bytes",
          sum(x[1][1] for x in m["copies"].values()),"copy us",sum(x[0] for x in m["copies"].values()))
    for label,keys in [("previews",[k for k in rows if k.endswith(".preview")]),
                       ("live",[k for k in rows if "." in k and not k.endswith(".preview")]),
                       ("joint",[k for k in rows if "." not in k])]:
        print(label,len(keys),"wall us",sum(m["trace"][k][0] for k in keys),
              "CPU us",sum(sum(m["trace"][k][1]) for k in keys))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","deps","cargo","work"):
        parser.add_argument("--"+name,type=Path)
    parser.add_argument("--records",type=Path,default=HERE/"records")
    verify(parser.parse_args())
