"""Check both PGH2 paths, account conservation, source bindings and all 87 budgets."""
import argparse
import base64
import copy
import json
from pathlib import Path
import zlib

from observe import (PREP,TRIALS,HERE,PRIOR,V,inputs,prior,catalog,artifacts,sha,require,short,audit)
from check_catalog import Plan,cases,slot,due

FEE={1:100,2:180,3:100,4:120,5:120}
ACCOUNT=[1,2,4,5,6,7]


def digest(x):
    return sha(short(x).encode())


def unpack(a):
    require(sha((PRIOR/"records/metadata.json").read_bytes())==
            "face75437b3898e3ae1db9ec60335bbd73eef8dcdce51b116288585220912374","catalog control")
    print("Checking prior catalog control")
    old=prior(a.candidate)
    audit(old)
    meta=json.loads((a.records/"metadata.json").read_bytes())
    require(meta["driver"]==sha((HERE/"observe.py").read_bytes()) and meta["revision"]==V
            and meta["rustc"].startswith("rustc 1.95.0 "),"candidate and driver")
    if a.candidate:
        ledger=a.candidate/"config/pon/ledger-v1.json"
        devnet=a.candidate/"config/pon/devnet-v1.json"
        require(meta["candidate"]==catalog.provenance(a.candidate) and
                sha(ledger.read_bytes())=="6755e36aab0ab9f4743da331a8dcd3374d657ff80f027ecf28db922e6d5ea39a"
                and sha(devnet.read_bytes())=="4491b96ead11a020e8d71f27713368b65e663eef5cfc6fd0800a166b0c2a20d4",
                "candidate fee sources")
        require({r["tag"]:r["base_fee_units"] for r in json.loads(ledger.read_bytes())["commands"]
                 if r["tag"]<=5}==FEE and json.loads(devnet.read_bytes())["byte_fee_units"]==1,"fees")
    require(set(meta["rlibs"])==set(catalog.ARTIFACTS),"ordinary library set")
    if a.deps:
        require(meta["rlibs"]=={k:sha(p.read_bytes()) for k,p in artifacts(a.deps.resolve(),a.cargo).items()},
                "actual ordinary libraries")
    for role,helper in (("emit","fixture.rs"),("read","scan.rs")):
        v=meta[role]
        require(v["inputs"][helper]==sha((HERE/helper).read_bytes()),"driver "+role)
        if a.candidate:
            require(v["inputs"]=={n:sha(b) for n,b in inputs(a.candidate,role).items()},"source inputs")
        if a.work:
            require(v["binary"]==sha((a.work/role/"test").read_bytes()) and
                    all(Path(n).name==n and pin==sha((a.work/role/n).read_bytes())
                        for n,pin in v["inputs"].items()),"compiled observer")
    names=list(PREP)+[branch+"-"+s for branch,steps in TRIALS.items() for s in steps]
    trace=meta["trace"]
    require(set(trace)==set(names),"all phases")
    data={}
    for name in names:
        r=trace[name]
        require(r["step"]==name.split("-")[-1] and r["role"]==("emit" if name in PREP else "read")
                and not r["exit"] and r["wall_us"]>0 and min(r["cpu_us"])>=0 and min(r["disk"])>0,"metrics")
        if name in ("fund","store"):
            data[name]=old[name]
        else:
            blob=(a.records/(name+".txt")).read_bytes()
            data[name]=json.loads(zlib.decompress(base64.b64decode(blob)))
        require(digest(data[name])==r["receipt"],"response "+name)
    return old,trace,data


def prefix(old,trace,d,plan,table):
    serve=d["serve"]
    anchor=serve["checkpoint"]
    h20=old["store"]["end"]
    saved={}
    for name,r in ((name,trace[name]) for name in list(PREP)+sorted(set(trace)-set(PREP))):
        require(r["before"]==saved,"persistent lists "+name)
        if name=="fund":
            saved=dict(tasks=digest(old["fund"]["tasks"]),receipts=digest([]),subjects=digest([None]*174))
        if name=="store":
            saved["subjects"]=digest([plan.effects[i] for i in range(87)]+[None]*87)
        if name=="serve":
            saved["anchor"]=digest(anchor)
        require(r["after"]==saved,"no execution log supplied "+name)
    require(serve["start"]==h20 and len(serve["blocks"])==80 and len(serve["checks"])==1,"term")
    tips={20:h20[1]}
    for h,(height,n,b,tip) in enumerate(serve["blocks"],21):
        require([height,n,b]==[h,0,h20[2]],"quiet interval")
        tips[h]=tip
    plan.check(serve["checks"][0],20,tips[20],"cold")
    plan.retire(serve["retired"],False)
    for read,h in zip(serve["reads"],[20,50,99],strict=True):
        line=[4,h,plan.retained.hex(),table["packed"]["proof"]["commitment"],2,14,131312]
        require(read==[7,h,tips[h],78,131278,13,203244,334522,262556,8,7,84661,line],"M09 cold read")
    require(anchor==[100,tips[100]] and serve["end"]==d["execute"]["start"]==
            anchor+[h20[2],87,85537,522,87,[85537,0,0,0,798960,63916800,87]],"post-retirement cursor")
    return tips


def schedule():
    events=[]
    for i in range(87):
        b=(7*(i//5)+3)%17
        at=101+b+b//3
        for delta,tag in {0:[],1:[(0,4)],2:[(1,3)],3:[(0,4),(2,5)],4:[(0,4),(0,5)]}[i%5]:
            events.append((at+delta,i,tag))
    return sorted(events)


def transitions(row,tips,plan):
    fees=paid=expired=cancelled=0
    bal=row["start"][2].copy()
    ops={}
    proofs={}
    endings={}
    first={}
    for (t,i,tag),(h,z,j,s,op,n) in zip(schedule(),row["events"],strict=True):
        require((t,i,tag)==(h,j,z) and s==(ACCOUNT[slot(i)] if tag==4 else 0) and
                n==(191 if tag==3 else 223) and h<due(i) and len(bytes.fromhex(op))==32 and
                op not in ops,"ordinary transaction identity")
        ops[op]=[h,tag,i,n]
    require(len(ops)==103,"transaction total")
    states=[]
    for h,(height,count,balances,tip) in zip(range(101,133),row["blocks"],strict=True):
        tips[h]=tip
        active=0
        for op,(at,tag,i,n) in ops.items():
            if h!=at:
                continue
            active+=1
            fee=n+FEE[tag]
            bal[1+slot(i) if tag==4 else 0]-=fee
            fees+=fee
            w=plan.charge[i]
            if tag==4:
                require(i not in proofs and i not in endings,"first proof")
                proofs[i]=[h,op]
            if tag==3:
                require(i not in proofs and i not in endings,"cancel reserved only")
                bal[0]+=w
                cancelled+=w
                endings[i]=("cancelled",h,op)
            if tag==5:
                require(i in proofs and i not in endings,"unique earlier proof")
                bal[1+slot(i)]+=w
                paid+=w
                endings[i]=("settled",h,op)
                if len(first)<6:
                    first[i]=h
        held=0
        buckets=[0]*6
        for i,w in enumerate(plan.charge):
            if h==due(i) and i not in endings:
                endings[i]=("expired",h,None)
                bal[0]+=w
                expired+=w
            if h>due(i):
                buckets[5]+=1
            elif i not in endings:
                buckets[int(i in proofs)]+=1
                held+=w
            else:
                buckets[{"settled":2,"cancelled":3,"expired":4}[endings[i][0]]]+=1
        require((height,count,balances)==(h,active,bal) and held+paid+cancelled+expired==85537 and
                sum(bal)+held+fees+87*419+4*299==30_000_000,"balances, fees and principal "+str(h))
        states.append([h,buckets,held,paid,cancelled,expired,fees,bal.copy()])
    require(len(tips)==113 and len(set(tips.values()))==len(tips),"distinct block IDs")
    evidence=[[i,kind,plan.charge[i],h,op,proofs.get(i)] for i,(kind,h,op) in sorted(endings.items())]
    require(len(evidence)==87 and row["noted"]==[[i,h,endings[i][2]] for i,h in first.items()],
            "generator facts")
    require([paid,cancelled,expired,fees]==[32614,17231,35692,34445],"money summary")
    return states,evidence,first


def fee_control(states):
    source=HERE/"initial-fee.json"
    require(sha(source.read_bytes())=="b0db6c3426c7c395778312db3beb3c9166a88d60aa934c1f1a5627d986479d51",
            "first observed mismatch")
    require(sha((HERE/"initial-fee.patch").read_bytes())==
            "49c7a698d56cfb3866df7d9d27056c6ca21c82df0bdac7b97a1796e604946aec","first calculation")
    row=json.loads(source.read_bytes())
    revised=states[1][-1].copy()
    revised[0]-=row["assumed_base_fee"]-FEE[3]
    require(row["observed"]==states[1][-1] and row["expected"]==revised and row["exit_code"]==101,
            "diagnostic fee delta")


def verify_paths(d,old,tips,plan,states,evidence,first):
    ref=d["direct-finish"]
    origin=d["execute"]
    anchor=d["serve"]["checkpoint"]
    route=ref["route"]
    for h,edge in zip(range(132,100,-1),route,strict=True):
        items=[x[5] for x in origin["events"] if x[0]==h]
        require(edge==[h,tips[h],tips[h-1],edge[3],len(items),sum(items)] and edge[3]>sum(items),
                "packet and ancestry")
    def point(seen):
        gross=sum(plan.charge[i] for i in seen)
        return [132,tips[132],states[-1][-1],0,0,522+len(seen),87,
                [85537,gross,gross,0,798960,63916800,87]]
    require(origin["end"]==point(first),"six early observations")
    paid={i:op for i,kind,_,h,op,_ in evidence if kind=="settled"}
    require(len(paid)==34,"payment total")
    for branch,steps in TRIALS.items():
        seen=first.copy()
        for step in steps:
            x=d[branch+"-"+step]
            short_path=step=="short"
            expected=route[:8] if short_path else route
            require(x["checkpoint"]==anchor and x["start"]==point(seen) and x["route"]==expected and
                    x["volume"]==[len(expected),sum(row[3] for row in expected),8 if short_path else 64],
                    "native receipt "+step)
            if short_path:
                require(x["status"]=="incomplete" and x["end"]==point(seen) and
                        "observations" not in x and "ledger" not in x,"bounded abstention")
                continue
            require(x["initial"]==origin["start"][2] and x["events"]==origin["events"]
                    and x["states"]==states and x["evidence"]==evidence and x["owner_checks"]==34,
                    "complete transitions")
            recorded=[]
            n=0
            for i,op in paid.items():
                status="Done" if i in seen else "New"
                if status=="New":
                    n+=1
                    seen[i]=132
                w=plan.charge[i]
                recorded.append([i,status,op,seen[i],tips[seen[i]],w,w,522+len(seen)])
                if step=="partial" and n==9:
                    break
            require(recorded==x["observations"] and point(seen)==x["end"],"payment history "+step)
            if step=="partial":
                require(x["status"]=="interrupted" and len(seen)==15,"voluntary stop")
            else:
                require(x["status"]=="complete" and len(seen)==34 and x["ledger"]==ref["ledger"],
                        "equal journal including root")
    ledger=ref["ledger"]
    baseline=copy.deepcopy(old["final"]["ledger"])
    baseline.update(sequence=556,claim_count=87,source_count=87,journal_root=ledger["journal_root"],
                    budgets=baseline["budgets"][:87])
    for i,b in enumerate(baseline["budgets"]):
        if i not in paid:
            b.update(historically_observed_beneficiary_credit=0,historically_observed_native_gross_debit=0)
    require(ledger==baseline and len(bytes.fromhex(ledger["journal_root"]))==32,"all 87 budgets")
    print("PASS 32 PGH2 ancestors, 103 transactions, 87 indexed Tasks, 34 paid, 17 cancelled, 36 expired")
    print("PASS encoded bytes",ref["volume"][1],"envelopes",sum(r[5]for r in route),
          "fees",states[-1][6],"gross",states[-1][3],"returns",sum(states[-1][4:6]))
    print("PASS common M12 root",ledger["journal_root"],"sequence 528 -> 537 -> 556 -> 556")


def main(a):
    old,trace,d=unpack(a)
    table=cases()
    plan=Plan(7,old["fund"]["chain"],table)
    tips=prefix(old,trace,d,plan,table)
    states,evidence,first=transitions(d["execute"],tips,plan)
    fee_control(states)
    verify_paths(d,old,tips,plan,states,evidence,first)
    for k in ("direct-finish","resume-short","resume-partial","resume-finish","resume-again"):
        print(k,"wall_us",trace[k]["wall_us"],"CPU_us",sum(trace[k]["cpu_us"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","deps","work","cargo"):
        parser.add_argument("--"+name,type=Path)
    parser.add_argument("--records",type=Path,default=HERE/"records")
    main(parser.parse_args())
