"""Verify two complete native archives and the cross-device reader's term decisions."""
import argparse
import base64
import json
import os
from pathlib import Path
import struct
import zlib

from source import (HERE, CATALOG, V, FIRST, LAST, STAGES, catalog, reference, audit,
                    Plan, cases, short, require, sha, driver)
import client
from build import encode

REPLICA = Path(os.environ.get("CELL_REPLICA",HERE.parent/"cell_v10b_passive_replica"))
ORDER = [13*i+j for i in (0,1,4,5) for j in range(13)]
SHORT, FULL = [152689,51,51], [153124,52,52]
HIST = {"full":range(97,111),"short":(99,100,109,110)}


def digest(value):
    return sha(short(value).encode())


def provenance(a,proof,record):
    native = proof["build"]
    control = json.loads((CATALOG/"records/metadata.json").read_bytes())
    require(native["baseline"]["sha"]==V and all(native[k]==control[k] for k in
            ("baseline","files","fixture","owner_sources","rustc")),"pinned source driver")
    require(proof["source"]=={n:sha((HERE/n).read_bytes()) for n in ("source.py","observe.rs")}
            and native["helpers"]=={**control["helpers"],"catalog.rs":sha(driver())},"added exports")
    result = record["driver"]
    require(record["controller"]==sha((HERE/"client.py").read_bytes()) and
            result["source"]==sha(client.source()) and result["build"]["source"]==V and
            result["build"]["count"]==382 and result["build"]["projection"]==client.desktop.BUNDLE
            and result["build"]["compiler"]==native["rustc"] and
            result["build"]["lock"]==native["baseline"]["lock"],"receiver source and M09 projection")
    for x in [result["binary"],native["binary"],*native["deps"].values(),*result["build"]["libs"].values()]:
        require(len(bytes.fromhex(x))==32,"binary or library identity")
    if a.candidate:
        require(all(native[k]==v for k,v in catalog.provenance(a.candidate).items()),"actual source")
    if a.source:
        require(sha((a.source/"observe").read_bytes())==native["binary"] and all(
                Path(k).name==k and sha((a.source/k).read_bytes())==v for k,v in native["helpers"].items()),
                "actual source binary and inputs")
    if a.deps:
        require(all(Path(k).name==k and sha((a.deps/k).read_bytes())==v
                    for k,v in native["deps"].items()),"actual libraries")
    if a.client:
        require((a.client/"reader.rs").read_bytes()==client.source() and
                sha((a.client/"reader").read_bytes())==result["binary"],"actual client driver")
    if a.release:
        require(client.desktop.libraries(a.release)[2]==result["build"],"actual release libraries")


def slot_manifest(blob,op):
    operation = bytes.fromhex(op)
    require(blob.count(operation)==1,"unique slot operation")
    start = blob.index(operation)+32
    length = int.from_bytes(blob[start:start+4],"big")
    desc = blob[start+4:start+4+length]
    require(desc.startswith(b"CSP1") and sha(b"trnm.cell-rs46-provider-slot.v1\0"+desc)==op,
            "immutable CSP1")
    i = desc.index(b"TCM1")
    manifest = desc[i:]
    require(int.from_bytes(desc[i-4:i],"big")==len(manifest),"framed manifest")
    return sha(b"trnm.cell-manifest.v1\0"+manifest)


def carrier(a,proof,record,plans):
    blobs = {}
    for k in ("offer","request","response"):
        raw = (a.records/(k+".json")).read_bytes()
        require([len(raw),sha(raw)]==proof["answer" if k=="response" else k] and sha(raw)==record[k],
                "two-sided envelope "+k)
        blobs[k] = json.loads(raw)
        require(raw==encode(blobs[k])+b"\n","exact envelope")
    offer = blobs["offer"]
    renew = client.select(a)
    require(offer==json.loads(a.offer.read_bytes()),"same next plan")
    owner = json.loads((REPLICA/"owner.json").read_bytes())
    require(sha((REPLICA/"owner.json").read_bytes())==client.desktop.disk.PIN,"prior public owner")
    packed = (REPLICA/"objects/plan-7.crp1.txt").read_bytes()
    require(sha(packed)==owner["inventory"]["plan-7.crp1"][-1],"old plan")
    old = zlib.decompress(base64.b64decode(packed))
    for gen,raw in ((7,old),(8,renew)):
        require(len(raw)==plans[gen].plan_bytes and
                sha(b"trnm.cell-retained-shard-plan.v1\0"+raw)==plans[gen].plan,"original CRP1")
    left,right = plans.values()
    rows = []
    for n,(x,y) in enumerate(zip(left.slots,right.slots,strict=True)):
        common = slot_manifest(old,x[1])
        require(x[1]!=y[1] and common==slot_manifest(renew,y[1]) and x[4]==y[4],
                "renewal reuses the payload and changes the operation")
        rows.append([n//6,n%6,x[1],y[1],common,x[4]])
    require(len(rows)==78 and len({x[4] for x in rows})==78,"complete manifest correspondence")
    require(proof["items"]["offer"]["plans"]==
            [left.plan,right.plan,left.retained.hex(),right.retained.hex(),rows],"native plan inspection")
    require(blobs["request"]==dict(generation=8,plan=right.plan,chunk=0,slot=0,bytes=96,
                                   operation=right.slots[0][1]),"requested new-term operation")
    first = json.loads((client.PRE/"records/answer.json").read_bytes())
    wire = zlib.decompress(base64.b64decode((REPLICA/"objects/s0.txt").read_bytes()))[:96]
    require(first[6]==wire.hex() and first[5][1]==left.slots[0][1] and
            blobs["response"]==proof["items"]["one"]["one"]==[8,99,right.plan,0,0,right.slots[0][1],
                    sha(b"trnm.cell-rs46-shard.v1\0"+wire),wire.hex()],"exact returned shard")
    print("renewed metadata bytes",proof["offer"][0],"short-cache extra",proof["request"][0]+proof["answer"][0])
    return owner


def delivery(proof,old):
    require(set(proof["items"])=={"offer","one"},"two additional stages")
    for name,entry in zip(FIRST+LAST,proof["phases"],strict=True):
        if name in STAGES:
            x = old[name]
        else:
            x = proof["items"][name]
            require(x["start"]==x["end"]==old["resume"]["end"] and
                    not any(x[k] for k in ("checks","blocks","reads")),"observation only at 99")
        require(entry[1]>0 and entry==[name,entry[1],0,digest(x)],"full new process receipt "+name)
    require(old["switch"]["start"][0]==100 and old["retire"]["start"][0]==110 and
            old["final"]["end"]==old["reopen"]["end"],"native expiration and closure")
    return {(x[0],x[1]):x[-1] for stage in STAGES for x in old[stage]["reads"]}


def oracle(table):
    expected,hashes = [],[]
    require(list(table)==["parent","packed"],"ordered inputs")
    for name,data in table.items():
        pins,typed = data["pins"],data["typed"]
        expected.append([name,pins["version"],typed["typed_manifest"],typed["tensor_contract"],
                         pins["model"],34,65656,7,2,7])
        # Compute the full development output without importing the Rust reader.
        values = [i+int(name=="packed" and 100<=i<104) for i in range(15358)]
        x = struct.pack("<15358f",*values)
        y = struct.pack("<15358f",*(2*w+1 for w in values))
        require(sha(x)==typed["input_sha256"] and sha(y)==typed["output_sha256"]==
                typed["reference_sha256"],"complete synthetic oracle")
        hashes.append([sha(x),sha(y)])
    require(hashes[0]!=hashes[1] and [e[2] for e in expected]==client.TYPED,"distinct actual versions")
    return expected,hashes


def stages(mode):
    if mode=="regenerated":
        yield "full","partial",7,22
        yield "full","one",7,22
    yield "full","inspect",7,98
    yield "full","inspect",8,98
    for name in ("partial","inspect","inspect","one"):
        yield "short",name,8,99
    yield "short","inspect",7,99
    yield "short","inspect",8,99
    for label,heights in HIST.items():
        for h in heights:
            for g in (7,8):
                yield label,"load",g,h
                if (20<=h<100 if g==7 else 98<=h<110):
                    yield label,"reopen",g,h
        yield label,"inspect",8,110


def client_runs(record,plans,lineages,expected,hashes):
    mode = record["mode"]
    require(mode in ("copy","regenerated"),"known initialization")
    if mode=="copy":
        require(record["driver"]["build"]==json.loads((client.PRE/"records/desktop.json").read_bytes())["build"]
                and [e[0] for e in record["copies"]][0]=="cache.sqlite" and
                all(len(bytes.fromhex(e[2]))==32 for e in record["copies"]),"earlier local cache and release")
    active = {"full":mode=="copy","short":False}
    valid,held,again = [],[],[]
    cost = {"load":[],"reopen":[]}
    for step,run in zip(stages(mode),record["runs"],strict=True):
        label,action,g,h = step
        _,_,_,_,us,exit_code,sync,lines,output = run
        require(run[:4]==list(step) and us>0 and exit_code==0,"order and exit")
        p = plans[g]
        inside = p.lo<=h<p.hi
        doc = dict(generation=g,height=h,stage=action,plan=p.plan,retained=p.retained.hex(),
                   slot=p.slots[0][1],window=[p.lo,p.hi],
                   decision="current" if inside else "cell: retained current promise window")
        events = []
        if not inside:
            if action=="load":
                held.append((label,g,h))
        elif action=="inspect":
            ready = active[label]
            doc["inventory"] = dict(verified=ORDER if ready else ORDER[1:],partial=[],
                                    usage=FULL if ready else SHORT)
        elif action in ("one","partial"):
            single = action=="one"
            require(not active[label],"write only the omitted items")
            doc["ingest"] = dict(before=SHORT if single else [0,0,0],after=FULL if single else SHORT,
                  incoming=[[0,96]] if single else [[0,33778],[1,33874],[4,33874],[5,33874]])
            active[label] = single
            events = [["cache",0]]+[["copy",i] for i in ([0] if single else ORDER[1:])]
        else:
            require(active[label] and action in cost,"complete receiver inputs")
            obs = lineages[g,h]
            require(obs[0:3]==[4,h,p.retained.hex()] and obs[4:]==[2,14,131312],"source lineage")
            doc["consumer"] = dict(available=[13,13,0,0,13,13],chosen=[0,1,4,5],
                                   held=FULL,lineage=obs,receiver=[84661,8,7])
            if action=="load":
                valid.append((label,g,h))
                doc["consumer"]["codec"] = [131278,26,13,135496,334522,262556]
                events = [["receiver",0]]+[["metadata",i] for i in range(7)]
                events.extend([["rebuild",i] for i in range(13)])
            else:
                again.append((label,g,h))
            events.append(["lineage",0])
            doc["typed"] = expected
            cost[action].append(us+(sync[1] if sync else 0))
        require(output==(hashes if "typed" in doc else None),"every resident weight and output "+str(step))
        require(lines[-1]==doc and [x[:2] for x in lines[:-1]]==events and
                all(x[2]>=0 and 0<x[3]<=110000000 and x[4]=="ok" for x in lines[:-1]),
                "native application decision, contents and budget "+str(step))
        if inside and action in ("load","partial","one"):
            require(sync[0] and sync[1]>=0,"post-write flush")
        else:
            require(sync is None,"read-only phase")
    require(valid==again and len(valid)==19 and len(held)==17,"complete height schedule")
    for name in HIST:
        results = {h:[g for kind,g,k in valid if kind==name and k==h] for h in HIST[name]}
        print(name,results)
    for action,v in cost.items():
        print(action,"mean process and flush us",round(sum(v)/len(v),1),"max",max(v))
    print("PASS 36 load decisions, 19 complete cold and 19 reopened reads, 17 outside the selected term")
    print("PASS",len(record["runs"]),"receiver processes,",len(valid+again)*2*15358,"typed element outputs")


def verify(a):
    proof = json.loads((a.records/"metadata.json").read_bytes())
    body = (a.records/"client.txt").read_bytes()
    raw = zlib.decompress(base64.b64decode(body.strip(),validate=True))
    record = json.loads(raw)
    require(raw==encode(record),"exact canonical client statement")
    provenance(a,proof,record)
    old = reference(a.candidate)
    lineages = delivery(proof,old)
    audit(old)
    plans = {g:Plan(g,old["fund"]["chain"],cases()) for g in (7,8)}
    require(len(lineages)==90+2 and set(lineages)=={(g,h) for g,p in plans.items()
                    for h in range(p.lo,p.hi)},"complete source views")
    a.offer = a.records/"offer.json"
    carrier(a,proof,record,plans)
    client_runs(record,plans,lineages,*oracle(cases()))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records",type=Path,default=HERE/"records")
    for k in ("candidate","source","deps","client","release"):
        p.add_argument("--"+k,type=Path)
    verify(p.parse_args())
