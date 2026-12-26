"""Audit independent height coverage, exact packet bytes and the restored receiver."""
import argparse
import base64
import copy
import json
import os
from pathlib import Path
import zlib

from sample import (HERE, CLOSE, PRE, V, PAUSES, RECOVER, WAVES, ARMS, ASK, PLAN, REQUEST,
                    catalog, artifacts, hashes, sha, inputs, previous, short, require, original)
import desktop
from check_catalog import Plan, cases
from build import encode
from disk import PIN

REPLICA = Path(os.environ.get("CELL_REPLICA",HERE.parent/"cell_v10b_passive_replica"))
WRITER = desktop.WRITER


def provenance(a,meta,record):
    require(sha((CLOSE/"close.py").read_bytes())==
            "3ff9360fc04a0fe42aa1a77bcb68169e3f90a22b03018b54495a847adabc10e6" and
            sha((PRE/"verify.py").read_bytes())==
            "4e7eb79575d88fb0c4ddc2cd182ce5ff63e08ba3edc044f6c5373507bc664e95" and
            sha((WRITER/"disk.py").read_bytes())==
            "e6ad1eb06219e5df6d503109e0dac3af9afe684efa1e4dc2886819cb29a357cf" and
            sha((WRITER/"build.py").read_bytes())==
            "fd9f681f1f465fc129156ee7d2bd1eb6923d80d5a4cdca8268d2097ec1376c37","public helpers")
    reference = json.loads((PRE/"records/metadata.json").read_bytes())
    p = meta["prefix"]
    for name in ("candidate","drivers","sources","build_inputs"):
        require(p[name]==reference[name],"pinned prefix source "+name)
    require(set(meta["runs"])==set(ARMS) and
            meta["drivers"]=={k:sha((HERE/k).read_bytes()) for k in ("sample.rs","sample.py")}
            and record["script"]==sha((HERE/"desktop.py").read_bytes())
            and record["adapter"]==sha(desktop.source()),"observers")
    build = record["build"]
    require(build["source"]==V and build["count"]==382 and build["projection"]==desktop.BUNDLE
            and build["compiler"]==p["sources"]["rustc"] and build["driver"]==desktop.BASE and
            build["lock"]==p["sources"]["lock"] and
            set(build["libs"])=={"trnm_data_availability","serde_json","hex"},"same M09 projection")
    if a.records.resolve()==(HERE/"records").resolve():
        saved = (WRITER/"records/desktop.txt").read_bytes()
        require(sha(saved)==json.loads((WRITER/"records/meta.json").read_bytes())["desktop.txt"]
                and build==json.loads(zlib.decompress(base64.b64decode(saved)))["build"],
                "original desktop library identities")
    if a.candidate:
        require(catalog.provenance(a.candidate)==p["candidate"] and hashes(inputs(a.candidate))==meta["inputs"],
                "source and generated inputs")
    if a.work:
        require(sha((a.work/"sample").read_bytes())==meta["binary"] and
                all(Path(k).name==k and sha((a.work/k).read_bytes())==v for k,v in meta["inputs"].items()),
                "native sample driver")
    for k,row in p["builds"].items():
        if a.common:
            require(sha((a.common/k).read_bytes())==row["binary"],"actual prefix executable")
        if (k=="ordinary" and a.deps) or (k=="stop" and a.cut):
            dep,log = ((a.deps.resolve(),a.cargo) if k=="ordinary" else
                       ((a.cut/"target/debug/deps").resolve(),a.cut/"artifacts.jsonl"))
            require(row["rlibs"]=={n:sha(f.read_bytes()) for n,f in artifacts(dep,log).items()},
                    "actual source library set")
    if a.receiver:
        require(sha((a.receiver/"reader").read_bytes())==record["binary"] and
                (a.receiver/"reader.rs").read_bytes()==desktop.source(),"receiver executable")
    if a.release:
        require(desktop.libraries(a.release)[2]==build,"receiver library set")


def decode(a,meta,arm,ref):
    rec = meta["runs"][arm]
    body = (a.records/(arm+".txt")).read_bytes()
    require(sha(body)==rec["packed"],"receipt set "+arm)
    raw = zlib.decompress(base64.b64decode(body.strip(),validate=True))
    d = json.loads(raw)
    steps = (("direct",) if arm=="direct" else RECOVER+("slot",))+WAVES
    require(set(d)==set(steps) and raw==short(d).encode(),"complete fresh run")
    for name,phase in zip(steps,rec["phases"],strict=True):
        role = "sample"
        if name in RECOVER:
            role = "stop" if name in PAUSES else "ordinary"
            require(all(k in ref[name] and v!=ref[name][k] for k,v in d[name].items()),"changed fields")
            d[name] = {**ref[name],**d[name]}
        require(phase[2]>0 and phase==[name,role,phase[2],0,sha(short(d[name]).encode())],
                "complete process "+name)
    return d


def heights(arm,d,plan,old,repair):
    first = 20 if arm=="direct" else 22
    if arm=="direct":
        initial = d["direct"]
        f = old["fund"]
        require(initial["original"]==old["store"]["original"] and initial["start"]==repair["prepare"]["start"]
                and initial["tasks"]==f["tasks"] and initial["blocks"]==f["blocks"]
                and not initial["micros"] and not initial["reads"],"uninterrupted plan")
        state = initial["end"]
        require(state==dict(claims=87,sources=87,sequence=348,journal=state["journal"],
                            rows=[previous.budget(0,f["tasks"][0],615,[4096,327680,0,0])],
                            chain=[[f["tasks"][0],20,f["end"][1],615]],balances=f["end"][2]),
                "funded 87-claim plan")
    else:
        previous.branch("repair",{k:d[k] for k in RECOVER},old,plan)
        state = d["reopen"]["end"]
        require(d["slot"]["start"]==d["slot"]["end"]==state and not any(
                d["slot"][k] for k in ("reads","micros","blocks")),"read-only response process")
        for k,h in (("empty",20),("after-wait",21)):
            require(d[k]["end"]["chain"][0][1]==h and d[k]["target"][2][0]=="unavailable",
                    "no complete 78-slot observation")
    target = repair["reopen"]["target"]
    tips = {first:state["chain"][0][2]}
    durations = {}
    lineage = cases()["packed"]["proof"]["commitment"]
    for wave in WAVES:
        x = d[wave]
        require(x["start"]==state and x["first_slot"]==x["last_slot"]==target,"reopened owner")
        hmax = int(wave)
        for h,b in zip(range(max(tips)+1,hmax+1),x["blocks"],strict=True):
            require(b[:3]==[h,0,state["balances"]] and b[3] not in tips.values()
                    and len(bytes.fromhex(b[3]))==32,"consecutive active block")
            tips[h] = b[3]
        for h,r,us in zip(range(first+len(durations),hmax+1),x["reads"],x["micros"],strict=True):
            require(us>0 and r==[7,h,tips[h],78,131278,13,203244,334522,262556,8,7,84661,
                                 [4,h,plan.retained.hex(),lineage,2,14,131312]],
                    "complete fresh receiver at "+str(h))
            durations[h] = us
        state = copy.deepcopy(state)
        for entry in state["chain"]:
            entry[1:3] = [hmax,tips[hmax]]
        require(state==x["end"],"unchanged journal, funding and balances")
    require(list(durations)==list(tips)==list(range(first,100)),"one sample per covered height")
    values = sorted(durations.values())
    print(arm,len(values),"/ 80 scheduled heights, mean us",round(sum(values)/len(values),2),
          "p95",values[(len(values)*95+99)//100-1],"max",values[-1])
    return tips


def packets(a,meta,record,d):
    owner = (REPLICA/"owner.json").read_bytes()
    info = json.loads(owner)
    require(sha(owner)==PIN and info["plan"]==PLAN,"trusted development roster")
    for name in ("parent","packed","plan-7.crp1","s0","s1","s4","s5"):
        obj = (REPLICA/"objects"/(name+".txt")).read_bytes()
        packed = base64.b64decode(obj,validate=True)
        value = zlib.decompress(packed)
        require(info["inventory"][name]==[len(value),sha(value),len(packed),sha(packed),len(obj),sha(obj)],
                "public object "+name)
        if name=="s0":
            item = value[:96]
    query = (a.records/"request.json").read_bytes()
    answer = (a.records/"answer.json").read_bytes()
    selected = [7,22,PLAN,0,0,d["reopen"]["target"],item.hex()]
    require(d["slot"]["requested"]==selected and query==REQUEST==encode(desktop.KEY)+b"\n"
            and sha(query)==meta["request"] and answer==encode(selected)+b"\n","same requested slot")
    require(record["request"]==[121,sha(query)] and record["answer"]==[492,sha(answer)]
            and len(query)+len(answer)==613 and record["metadata"]==len(owner)+148795+6284==158074,
            "request and response byte accounting")
    return info


def receive(doc,expected,info):
    order = [s*13+j for s in (0,1,4,5) for j in range(13)]
    short_cache,full_cache = [152689,51,51],[153124,52,52]
    first = dict(before=[0,0,0],after=short_cache,incoming=[[0,33778],[1,33874],[4,33874],[5,33874]])
    last = dict(before=short_cache,after=full_cache,incoming=[[0,96]])
    before = dict(verified=order[1:],partial=[],usage=short_cache)
    after = dict(verified=order,partial=[],usage=full_cache)
    hold = dict(available=[12,13,0,0,13,13],held=short_cache,chosen=[1,4,5],lineage=None)
    require(expected[2:4]==[info["retained"],info["lineage"]],"same owner and two-version lineage")
    done = dict(available=[13,13,0,0,13,13],held=full_cache,chosen=[0,1,4,5],
                lineage=expected,receiver=[84661,8,7])
    cold = dict(**done,codec=[131278,26,13,135496,334522,262556])
    rebuild = [["receiver",0]]+[["metadata",i] for i in range(7)]
    rebuild += [["rebuild",i] for i in range(13)]+[["lineage",0]]
    checks = [
        ("partial","0145",first,[["cache",0]]+[["copy",i] for i in order[1:]]),
        ("inspect","",before,[]),("restore","145",hold,[]),("inspect","",before,[]),
        ("one","0",last,[["cache",0],["copy",0]]),("inspect","",after,[]),
        ("restore","0145",cold,rebuild),("reopen","0145",done,[["lineage",0]])]
    cost = []
    for (stage,chosen,want,events),run in zip(checks,doc["runs"],strict=True):
        _,_,us,exit_code,sync,lines = run
        require(run[:2]==[stage,chosen] and exit_code==0 and us>0 and
                lines[-1]==dict(plan=PLAN,record=want),"receiver stage "+stage+" "+chosen)
        require([e[:2] for e in lines[:-1]]==events and all(e[2]>=0 and 0<e[3]<=110000000
                and e[4]=="ok" for e in lines[:-1]),"actual bounded operations "+stage)
        if stage in ("partial","one","restore"):
            require(sync[1]>=0 and bool(sync[0])==(chosen!="145"),"post-exit synchronization")
        else:
            require(sync is None,"no writable cache stage")
        cost.append(us+(sync[1] if sync else 0))
    require(sum(n for _,n in first["incoming"])+96==135496 and full_cache[0]-short_cache[0]==435,
            "exact marginal payload and logical cache delta")
    print("desktop 51 to 52 slots, 96 B payload, 613 B application exchange, cold and reopened lineage")
    print("receiver observed process and flush us",sum(cost),"of which after request",sum(cost[3:]))


def verify(a):
    meta = json.loads((a.records/"metadata.json").read_bytes())
    record = json.loads((a.records/"desktop.json").read_bytes())
    provenance(a,meta,record)
    old,ref = previous.prior(a.candidate),original()
    print("Separate older control")
    previous.audit(old)
    print("New complete-height trials")
    plan = Plan(7,old["fund"]["chain"],cases())
    direct,repaired = [decode(a,meta,arm,ref) for arm in ARMS]
    t1 = heights("direct",direct,plan,old,repaired)
    t2 = heights("repair",repaired,plan,old,repaired)
    require(t1[21]==repaired["wait"]["end"]["chain"][0][2] and
            all(t1[h]!=t2[h] for h in t2),"separate histories from the repair-funding block")
    info = packets(a,meta,record,repaired)
    receive(record,repaired["39"]["reads"][0][-1],info)
    print("PASS 158 distinct branch-height samples, two extra prefix reads, 23 host and 8 receiver processes")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records",type=Path,default=HERE/"records")
    for k in ("candidate","common","deps","cut","work","cargo","receiver","release"):
        p.add_argument("--"+k,type=Path)
    verify(p.parse_args())
