"""Verify term, policy and payload consumption as separate observations."""
import argparse
import base64
import json
import os
from pathlib import Path
import struct
import zlib

from policy import (HERE, TERM, CALLS, EVENTS, DEPS, source, release, require, sha, encode, client)
from source import cases, reference, Plan, V

REPLICA = Path(os.environ.get("CELL_REPLICA",HERE.parent/"cell_v10b_passive_replica"))


def provenance(a,d,owner,table):
    prior = json.loads(zlib.decompress(base64.b64decode((TERM/"records/client.txt").read_bytes())))
    recorded = d["entry"]
    require(recorded["program"]==sha(source()) and d["controller"]==sha((HERE/"policy.py").read_bytes()),
            "source generation and controller")
    require(recorded["base"]["source"]==V and recorded["base"]["projection"]==client.desktop.BUNDLE and
            set(recorded["libraries"])==DEPS and all(recorded["libraries"][k]==v
                for k,v in recorded["base"]["libs"].items()),"ordinary M09 release inputs")
    if a.report.resolve()==(HERE/"report.txt").resolve():
        require(recorded["base"]==prior["driver"]["build"],"same desktop release libraries")
    if a.base:
        deps,libs,meta = release(a.base)
        require(meta==recorded["base"] and {k:sha(v.read_bytes()) for k,v in libs.items()}==
                recorded["libraries"],"all actual linked libraries")
    if a.work:
        require((a.work/"program.rs").read_bytes()==source() and
                sha((a.work/"program").read_bytes())==recorded["binary"],"actual observer")
    files = d["files"]
    require(set(files)-{"cache.sqlite-wal","receiver.sqlite-wal"}==
            {"parent","packed","plan-7.crp1","plan-8.crp1","owner7.json","owner8.json",
             "cache.sqlite","receiver.sqlite"},"only public inputs")
    require(files["plan-7.crp1"]==owner["inventory"]["plan-7.crp1"][:2] and
            files["plan-8.crp1"]==[148795,sha(client.select(argparse.Namespace(offer=TERM/"records/offer.json")))],
            "exact plans")
    for name in ("parent","packed"):
        v = table[name]["tcv2"]
        require(files[name]==[len(v),sha(v)],"complete version identity")
    for g in (7,8):
        view = {**owner,"typed":client.TYPED}
        if g==8:
            view.update(plan=client.PLAN,retained=client.RETAINED)
        b = encode(view)
        require(files[f"owner{g}.json"]==[len(b),sha(b)],"fixture owner pins")
    if a.cache:
        for name,identity in files.items():
            folder = a.cache/"copies-8-99" if name.startswith("receiver.") else a.cache
            data = (folder/name).read_bytes()
            require(identity==[len(data),sha(data)],"quiescent input file "+name)
    row = next(r for r in prior["runs"] if r[:4]==["short","reopen",8,99])
    return row[7][-1]["typed"],row[8]


def oracle(table):
    expected,outputs = [],[]
    for name,x in table.items():
        p,t = x["pins"],x["typed"]
        values = [i+int(name=="packed" and 100<=i<104) for i in range(15358)]
        raw = struct.pack("<15358f",*values)
        out = struct.pack("<15358f",*(2*z+1 for z in values))
        require(sha(raw)==t["input_sha256"] and sha(out)==t["output_sha256"],"full public vector")
        expected.append([name,p["version"],t["typed_manifest"],t["tensor_contract"],p["model"],34,65656,7,2,7])
        outputs.append([sha(raw),sha(out)])
    return expected,outputs


def verify(a):
    data = zlib.decompress(base64.b64decode(a.report.read_bytes().strip(),validate=True))
    d = json.loads(data)
    require(encode(d)==data and len(d["rounds"])==2,"two complete rounds")
    owner = json.loads((REPLICA/"owner.json").read_bytes())
    require(sha((REPLICA/"owner.json").read_bytes())==client.desktop.disk.PIN,"trusted public roster")
    table = cases()
    chain = reference()["fund"]["chain"]
    plans = {g:Plan(g,chain,table) for g in (7,8)}
    typed,hashes = oracle(table)
    require((typed,hashes)==provenance(a,d,owner,table),"same fully loaded outputs as prior two-machine read")
    items = [dict(name=member,sequence=n,issued_at=lo,expires_at=hi,withdrawn=w,bytes=3573,
                  tcv2=owner["parent" if member=="a" else "child"]["tcv2"])
             for member,n,lo,hi,w in EVENTS]
    events = {x["sequence"]:x for x in items}
    counts = dict(granted=0,term=0,early=0,expired=0,withdrawn=0)
    costs = {k:[] for k in counts}
    for run in d["rounds"]:
        require(run[0][0]==["issue"] and run[0][1]>0 and
                run[0][2:]==[0,[dict(issued=items,roster_bytes=2047)],[]],"transient issuer statement sizes")
        previous = (0,0,0)
        for (g,h,t,seq),result in zip(CALLS,run[1:],strict=True):
            command,us,code,lines,output = result
            require(command==["read",g,h,t,seq] and us>0 and code==0,"ordered child exit")
            require(all(before<=after for before,after in zip(previous,(h,t,seq))),"monotone fixture views")
            previous = h,t,seq
            p = plans[g]
            state = dict(generation=g,height=h,plan=p.plan,now=t,sequence=seq,term="current",
                         cache=[84661,8,7],cpv4=[0,0,0],scanned=[])
            current = events[seq]
            if not p.lo<=h<p.hi:
                key = "term"
                state["term"] = "cell: retained current promise window"
            elif t<current["issued_at"] or t>=current["expires_at"]:
                key = "early" if t<current["issued_at"] else "expired"
                state["reason"] = "PQ content lifetime"
            elif current["withdrawn"]:
                key = "withdrawn"
                state["reason"] = "PQ content withdrawn"
            else:
                key = "granted"
                require(91<=t<115 and seq in (2,3),"both content statements current")
                lineage = [4,h,p.retained.hex(),owner["lineage"],2,14,131312]
                both = dict(available=[13,13,0,0,13,13],chosen=[0,1,4,5],held=[153124,52,52],
                            lineage=lineage,receiver=[84661,8,7])
                state.update(cpv4=[2,14,131312],scanned=["child","parent"],lineage=both,typed=typed)
            counts[key] += 1
            costs[key].append(us)
            require(lines[-1]==state,"exact decision, usage and lineage "+str(command))
            if key=="granted":
                require(len(lines)==2 and lines[0][:2]==["lineage",0] and lines[0][-1]=="ok"
                        and output==hashes,"typed parent and child outputs")
            else:
                require(len(lines)==1 and not output,"no lineage or typed consumer for held calls")
    require(counts==dict(granted=14,term=4,early=4,expired=2,withdrawn=4),"exact control counts")
    print("PASS 2 fresh local issuers, 28 fresh checked reads",counts)
    print("PASS",counts["granted"]*2*15358,"typed scalar outputs with live policy and exact window")
    print("mean process us",{k:round(sum(v)/len(v),1) for k,v in costs.items()})


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path,default=HERE/"report.txt")
    for name in ("base","work","cache"):
        p.add_argument("--"+name,type=Path)
    verify(p.parse_args())
