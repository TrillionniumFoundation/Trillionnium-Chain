"""Verify growth switches, native observation scope and recovered ownership."""
import argparse
import base64
import json
from pathlib import Path
import sys
import zlib
from follow import (HERE,SOURCE,V,PHASES,REUSE,COPY,ABSENT,inputs,artifacts,catalog,sha,short,require)
sys.path.insert(0,str(SOURCE))
import verify as prior
from check_catalog import Plan,cases,ident


def load(a):
    require(sha((HERE/"initial-join.patch").read_bytes())==
            "aa1cea7990091314dbf832a89d9449e24fc1ecf1cadad0dc26c3b5bcf25e22ed","initial join diagnostic")
    require(sha((SOURCE/"records/metadata.json").read_bytes())==
            "c903054b6948b7bff5f8d35667f659fecb447d8b79283a6101e65e7e33026e50","32-block control")
    before=argparse.Namespace(candidate=a.candidate,work=None,cargo=None,deps=None,records=SOURCE/"records")
    old,trace,d=prior.unpack(before)
    table=cases()
    plan=Plan(7,old["fund"]["chain"],table)
    tips=prior.prefix(old,trace,d,plan,table)
    states,evidence,first=prior.transitions(d["execute"],tips,plan)
    prior.verify_paths(d,old,tips,plan,states,evidence,first)
    m=json.loads((a.records/"metadata.json").read_bytes())
    require(m["baseline"]==V and m["rustc"].startswith("rustc 1.95.0 ") and
            m["code"]==sha((HERE/"follow.py").read_bytes()) and
            m["refs"]["branch.rs"]==sha((HERE/"branch.rs").read_bytes()) and
            set(m["rlibs"])==set(catalog.ARTIFACTS),"observer")
    if a.candidate:
        require(m["candidate"]==catalog.provenance(a.candidate) and
                m["refs"]=={n:sha(v) for n,v in inputs(a.candidate).items()},"source closure")
    if a.deps:
        require(m["rlibs"]=={n:sha(v.read_bytes()) for n,v in artifacts(a.deps.resolve(),a.cargo).items()},
                "ordinary dependency set")
    if a.work:
        require(sha((a.work/"test").read_bytes())==m["binary"] and
                all(Path(n).name==n and sha((a.work/n).read_bytes())==v for n,v in m["refs"].items()) and
                not any((a.work/"instance"/n).exists() for n in ABSENT),"actual observer and exclusions")
    require(set(m["copy"])==set(COPY) and set(COPY).isdisjoint(ABSENT)
            and all(min(q)>0 for q in m["copy"].values()) and set(m["trace"])==set(PHASES),"copy set")
    results={}
    for stage in PHASES:
        if stage in REUSE:
            row=results[REUSE[stage]]
        else:
            raw=(a.records/(stage+".txt")).read_bytes()
            row=json.loads(zlib.decompress(base64.b64decode(raw)))
        us,cpu,exit_code,digest,disk=m["trace"][stage]
        require(us>0 and min(cpu)>=0 and exit_code==0 and min(disk)>0 and
                digest==sha(short(row).encode()),"full response "+stage)
        results[stage]=row
    return m,old,d["direct-finish"],tips,plan,results

def switch(x,before,seed,after,cross,ledger):
    require(x["start"]==before and x["seed"]==seed and x["end"]==after and
            x["root"]==ledger["journal_root"] and x["sequence"]==ledger["sequence"],"switch context")
    require(after[0]==before[0]+1 and after[2]==before[2]+1,"next generation")
    previous=seed[1]
    suffix=[]
    for h,row in zip(range(seed[0]+1,after[0]+1),x["blocks"],strict=True):
        height,block,parent,size,selected,generation,counters=row
        require(h==height and parent==previous and size>0 and len(bytes.fromhex(block))==32,"extension")
        if h==after[0]:
            delta=after[0]+before[0]-2*cross
            require([selected,generation]==after[1:3] and selected==block and
                    counters==[delta,delta,2*delta+3,1],"growth activation and journal callbacks")
        else:
            require([selected,generation]==before[1:3] and counters==[0]*4,"unchanged at equal or lower work")
        previous=block
        suffix.append([h,block,parent,size,0,0])
    return suffix[::-1]


def expected(control,plan,cut,top):
    events=[r for r in control["events"] if r[0]<=cut]
    accounts=control["initial"].copy()
    receipts={}
    terminal={}
    history=[]
    paid=cancelled=expired=fees=0
    for h in range(101,top+1):
        for at,tag,i,sender,op,n in events:
            if at!=h:
                continue
            fee=prior.FEE[tag]+n
            accounts[0 if sender==0 else 1+prior.slot(i)]-=fee
            fees+=fee
            if tag==3:
                terminal[i]=("cancelled",h,op)
                cancelled+=plan.charge[i]
                accounts[0]+=plan.charge[i]
            elif tag==4:
                receipts[i]=[h,op]
            elif tag==5:
                require(i in receipts and i not in terminal,"active proof and acceptance")
                terminal[i]=("settled",h,op)
                paid+=plan.charge[i]
                accounts[1+prior.slot(i)]+=plan.charge[i]
        bins=[0]*6
        held=0
        for i,w in enumerate(plan.charge):
            if h==prior.due(i) and i not in terminal:
                accounts[0]+=w
                expired+=w
                terminal[i]=("expired",h,None)
            if h>prior.due(i):
                index=5
            elif i in terminal:
                index={"settled":2,"cancelled":3,"expired":4}[terminal[i][0]]
            else:
                index=int(i in receipts)
                held+=w
            bins[index]+=1
        require(sum(accounts)+held+fees+37649==30_000_000 and paid+cancelled+expired+held==85537,
                "active branch fees and Task principal")
        history.append([h,bins,held,paid,cancelled,expired,fees,accounts.copy()])
    completed=[[i,status,plan.charge[i],h,op,receipts.get(i)] for i,(status,h,op) in sorted(terminal.items())]
    return events,history,completed


def active(x,reference,old,plan,route,cut):
    require(x["start"]==x["end"] and x["route"]==route and x["start"][1]==route[0][1] and
            x["checkpoint"]==reference["checkpoint"] and x["initial"]==reference["initial"] and
            x["volume"]==[len(route),sum(row[3] for row in route),64],"active path")
    operations=[r[1] for r in plan.slots]+[ident(i,1).hex() for i in range(78,87)]
    require(x["sources"]==old["fund"]["tasks"] and x["operations"]==operations and
            x["effects"]==[plan.effects[i] for i in range(87)],"recovered native bindings")
    events,history,completed=expected(reference,plan,cut,x["start"][0])
    require(x["events"]==events and x["states"]==history and x["evidence"]==completed and
            x["start"][3]==history[-1][-1] and len(completed)==87,"all current Task rows and balances")
    expected_rows=[]
    current=inactive=0
    for i,_,op,h,block,amount,_,_ in reference["observations"]:
        if completed[i][1]=="settled":
            require(op==completed[i][4],"active acceptance identity")
            current+=amount
            expected_rows.append([i,amount,"confirmed",h,block,op])
        else:
            require(completed[i][1]=="expired","unconfirmed historical outcome separately expired")
            inactive+=amount
            expected_rows.append([i,amount,"NATIVE_PAYMENT_NOT_CONFIRMED"])
    require(x["payments"]==expected_rows and x["gross"]==[current,inactive] and
            current==history[-1][3] and current+inactive==32614 and
            x["owner_checks"]==sum(r[1]=="settled" for r in completed) and x["ledger"]==reference["ledger"],
            "current credit and unchanged historical accounting")
    print("PASS height",x["start"][0],"confirmed",x["owner_checks"],"gross",x["gross"],
          "returns",sum(history[-1][4:6]),"fees",history[-1][6],"packet bytes",x["volume"][1])


def main(a):
    m,old,control,tips,plan,d=load(a)
    first,side,last=[d[k] for k in ("first","side","restored")]
    require(first["start"][:3]==[132,tips[132],132],"original active head")
    ledger=control["ledger"]
    b=switch(d["extend-side"],first["end"],[105,tips[105]],side["start"],105,ledger)
    c=switch(d["extend-original"],side["end"],[132,tips[132]],last["start"],105,ledger)
    ids=[r[1] for r in b+c+control["route"]]
    require(len(ids)==len(set(ids)),"distinct admitted blocks")
    for row,route,cut in [(first,control["route"],132),
                          (side,b+control["route"][-5:],105),
                          (last,c+control["route"],132)]:
        active(row,control,old,plan,route,cut)
    later=[r for r in side["payments"] if r[2]=="confirmed" and r[3]>105]
    require(len(later)==1 and later[0][:4]==[63,1231,"confirmed",132] and
            side["evidence"][63][3]==105,"observation time differs from execution")
    require(first["payments"]==last["payments"] and first["start"][3]==last["start"][3]
            and first["gross"]==last["gross"]==[32614,0] and side["gross"]==[6769,25845],"restoration")
    print("PASS 55 and 57 native reorganization steps, twice reopened, same M12 sequence and root")
    print("Copied logical bytes",sum(row[1] for row in m["copy"].values()),
          "total subprocess wall_us",sum(row[0]for row in m["trace"].values()))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","deps","work","cargo"):
        p.add_argument("--"+name,type=Path)
    p.add_argument("--records",type=Path,default=HERE/"records")
    main(p.parse_args())
