"""Independent verification of both histories, open obligations and role discovery."""
import argparse
import base64
import copy
import json
from pathlib import Path
import sys
import zlib

from trial_open import HERE
from trial_open import (follow,base,REF,STEPS,V,require,sha,short,catalog,artifacts,
                        emission,reading)
sys.path.insert(0,str(follow.SOURCE))
import verify as prior
from verify_branch import expected as branch_states
from check_catalog import h,little,Plan,cases,ident,slot,due


def digest(x):
    return sha(short(x).encode())


def merge(parent,patch):
    if not patch:
        return parent
    kind,delta=patch
    if kind=="v":
        return delta
    require((kind=="d" and type(parent)==dict) or (kind=="l" and type(parent)==list),"reference")
    result=parent.copy()
    for k,item in delta.items():
        index=int(k) if kind=="l" else k
        result[index]=merge(parent[index],item)
    return result


def unpack(a):
    baseline=argparse.Namespace(records=follow.SOURCE/"records",candidate=a.candidate,deps=None,work=None,cargo=None)
    old,trace,history=prior.unpack(baseline)
    table=cases()
    p=Plan(7,old["fund"]["chain"],table)
    tips=prior.prefix(old,trace,history,p,table)
    states,terminal,earlier=prior.transitions(history["execute"],tips,p)
    prior.verify_paths(history,old,tips,p,states,terminal,earlier)
    m=json.loads((a.records/"metadata.json").read_bytes())
    require(m["revision"]==V and m["driver"]==sha((HERE/"trial_open.py").read_bytes())
            and m["emitter"]==sha((HERE/"generate.rs").read_bytes()) and
            m["read"]["inputs"]["reconcile.rs"]==sha((HERE/"reconcile.rs").read_bytes()) and
            m["fixture_inputs"]==m["emit"]["inputs"] and m["rustc"].startswith("rustc 1.95.0 "),
            "code and candidate")
    if a.candidate:
        require(m["candidate"]==catalog.provenance(a.candidate),"candidate")
        for role,fn in [("emit",emission),("read",reading)]:
            require(m[role]["inputs"]=={n:sha(b) for n,b in fn(a.candidate).items()},"observer assembly")
    require(set(m["rlibs"])==set(catalog.ARTIFACTS),"library set")
    if a.deps:
        require(m["rlibs"]=={n:sha(p.read_bytes()) for n,p in artifacts(a.deps.resolve(),a.cargo).items()},
                "ordinary libraries")
    if a.work:
        for role in ("emit","read"):
            require(sha((a.work/role/"test").read_bytes())==m[role]["binary"] and
                    all(Path(n).name==n and sha((a.work/role/n).read_bytes())==v
                        for n,v in m[role]["inputs"].items()),"observer executable")
        for arm in STEPS:
            require(not any((a.work/arm/n).exists() for n in follow.ABSENT),"empty application lists")
            require(sha((a.work/arm/"ack.bin").read_bytes())==m["ack"][1],"native archive")
    def read(name):
        return json.loads(zlib.decompress(base64.b64decode((a.records/(name+".txt")).read_bytes())))
    d={}
    for step in base.PREP:
        d[step]=old[step] if step in ("fund","store") else read(step)
        t=m["trace"][step]
        require(digest(d[step])==t["receipt"] and t["role"]=="emit" and t["step"]==step
                and t["wall_us"]>0 and t["exit"]==0,"generation receipt")
    for arm,steps in STEPS.items():
        for step in steps:
            key=arm+"-"+step
            d[key]=merge(d.get(REF.get(key)),read(key))
            wall,cpu,code,pin,size=m["trace"][key]
            require(wall>0 and min(cpu)>=0 and code==0 and pin==digest(d[key]) and min(size)>0,
                    "full observer response "+key)
    require(set(d)==set(m["trace"]) and m["copies"]["straight"]==m["copies"]["fork"],"both clones")
    return m,d,old,p,tips,history,states


def label_hash(tag,value):
    body=bytes.fromhex(value)
    return h(b"TRNM-PON1\0"+little(len(tag),2)+tag+little(len(body),4)+body).hex()


def material(plan,tasks):
    operations=[r[1] for r in plan.slots]+[ident(i,1).hex() for i in range(78,87)]
    ordered=[]
    for r in range(2):
        ordered.append(85+r)
        ordered.extend(i for i in plan.groups[r] if i not in ordered)
    ordered.extend(range(78))
    require(len(set(ordered))==len(ordered)==87,"distinct native ACKs")
    archive=bytearray()
    for i in ordered:
        tag=(b"trnm.native-cell-shard-initial-readback.v1\0" if i<78 else
             b"trnm.native-cell-initial-readback.v1\0" if i<85 else
             b"trnm.native-cell-version-initial-readback.v3\0")
        archive.extend(bytes.fromhex(operations[i]+label_hash(tag,plan.effects[i])))
    budgets=[label_hash(b"open-development-budget",t) for t in tasks]
    require(len(set(budgets))==87 and all(budgets[i]!=ident(i,3).hex() for i in range(87)),"opaque IDs")
    return budgets,operations,[len(archive),sha(archive)]


def setup(m,d,old,p,tips,history,states):
    service=copy.deepcopy(history["serve"])
    service["end"][5]-=87
    service["end"][-1][-1]=0
    require(d["serve"]==service,"same physical handoff with delayed closure")
    x=d["execute"]
    expected=history["execute"]
    require(x["start"]==service["end"] and x["blocks"]==expected["blocks"][:10]
            and x["events"]==[r for r in expected["events"] if r[0]<=110],"same first ten blocks")
    recorded=expected["noted"]+[[i,n,op] for n,t,i,_,op,_ in x["events"] if n==107 and t==5 and i==3]
    require(x["noted"]==recorded,"partial observations")
    initial={i:[n,tips[n]] for i,n,_ in recorded}
    require(x["end"]==[110,tips[110],states[9][-1],87,65846,442,87,
                       [85537,6153,6153,0,798960,63916800,0]],"unclosed h110")
    require(d["straight-inspect"]==d["fork-inspect"] and
            d["straight-inspect"]["ledger"]["journal_root"]==x["journal_root"],"same restart")
    return initial


def first_copy(m,d):
    bad=HERE/"first-copy.json"
    require(sha(bad.read_bytes())=="36b25914aef04ca44ea097c36b81eb8c6e1e93e2aca2dd957f8ba37db85404db",
            "first diagnostic")
    a=json.loads(bad.read_bytes())
    b=json.loads((HERE/"first-complete.json").read_bytes())
    x=d["straight-inspect"]
    require(a["execute"]==d["execute"]["end"] and a["cold"]==x["start"] and
            a["sequence"]==435 and a["root"]!=x["ledger"]["journal_root"],"incomplete earlier copy")
    require(b["script"]==sha((HERE/"confirm_copy.py").read_bytes()) and b["status"]==0
            and b["copy"][1]==a["companions"] and b["sequence"]==442 and
            b["ledger"]==x["ledger"]["journal_root"] and b["readback"]==digest(x),
            "complete file group read from first stopped source")
    earlier={k:v for k,v in d["execute"].items() if k!="journal_root"}
    require(digest(earlier)==b["source"] and b["elapsed_us"]>0,"original funding and execution")
    # Recompute the complete recorded discrepancy from the retained snapshot.
    stale=copy.deepcopy(x)
    for field in ("ledger","after"):
        stale[field].update(sequence=a["sequence"],journal_root=a["root"])
        for row in stale[field]["budgets"]:
            row.update(historically_observed_native_gross_debit=0,historically_observed_beneficiary_credit=0)
    stale["money"]=[x["money"][0],0,x["money"][0],0]
    for action in stale["decisions"]:
        if action[2]=="confirmed":
            action[2:]=["unrecorded",None]
    require(digest(stale)==a["observed"],"earlier incomplete copy full observation")
    extras=[v for k,v in a["companions"].items() if k!="events.sqlite"]
    require(b["copy"][0][1]-a["copied"][1]==sum(extras) and
            "events.sqlite" in m["copies"]["fork"][1],"file companions")


def grow(x,route,cursor,goal,moving):
    old=x["start"]
    base=cursor[0]
    new=[row for row in route if row[0]<=base]
    require(x["seed"]==cursor and (not new or new[0][1]==cursor[1]),"common ancestor")
    before=cursor[1]
    generation=old[2]
    for height,row in zip(range(base+1,goal+1),x["blocks"],strict=True):
        hgt,block,parent,size,active,gen,counts=row
        require(hgt==height and parent==before and size>0,"empty packet chain")
        if height<=old[0]:
            require(active==old[1] and counts==[0]*4,"lower and equal work")
        else:
            steps=2*(old[0]-moving)+1 if height==old[0]+1 else 1
            generation+=1
            require(active==block and counts==[steps,steps,2*steps+3,1],"native activation")
        require(gen==generation,"generation")
        before=block
        new=[[height,block,parent,size,0,0]]+new
    require(x["end"][:3]==[goal,before,generation],"final activation")
    return new


def journal(value,old,budgets,noted,closed):
    baseline=copy.deepcopy(old["final"]["ledger"])
    rows=baseline["budgets"][:87]
    for i,row in enumerate(rows):
        debit=row["cap"] if i in noted else 0
        row.update(budget=budgets[i],closed=closed,historically_observed_native_gross_debit=debit,
                   historically_observed_beneficiary_credit=debit)
    baseline.update(sequence=435+len(noted)+87*closed,source_count=87,claim_count=87,
                    journal_root=value["journal_root"],budgets=sorted(rows,key=lambda r:r["budget"]))
    require(baseline==value and len(bytes.fromhex(value["journal_root"]))==32,"per-source budget history")


def scan(row,old,control,p,material,route,noted,mode,cut):
    budgets,operations,archive=material
    tasks=old["fund"]["tasks"]
    order=sorted(range(87),key=lambda i:tasks[i])
    require(row["sources"]==sorted(tasks) and row["effects"]==[p.effects[i] for i in order] and
            row["operations"]==[operations[i] for i in order] and
            row["bindings"]==[[ident(i,2).hex(),budgets[i],slot(i)] for i in order],
            "independent native ID join")
    journal(row["ledger"],old,budgets,noted,mode=="check")
    head=row["start"]
    require(head==row["end"] and head[:2]==route[0][:2] and
            row["checkpoint"]==control["checkpoint"] and row["initial"]==control["initial"] and
            row["route"]==route and row["volume"]==[len(route),sum(q[3] for q in route),64],
            "active anchor and bounded walk")
    events,history,terminal=branch_states(control,p,cut,head[0])
    local=[[hgt,tag,order.index(i),who,op,n] for hgt,tag,i,who,op,n in events]
    require(row["events"]==local and row["states"]==history and head[3]==history[-1][-1],"balances")
    observed={i:[hgt,op] for hgt,tag,i,_,op,_ in events if tag==4}
    facts={r[0]:r[1:] for r in terminal}
    evidence=[]
    decisions=[]
    amounts=[0]*4
    checked=0
    for z,i in enumerate(order):
        w=p.charge[i]
        fallback=["receipt" if i in observed else "reserved",w,0,None,observed.get(i)]
        actual=facts.get(i,fallback)
        evidence.append([z]+actual)
        status=actual[0]
        action="none"
        anchor=None
        if status=="settled":
            checked+=1
            amounts[0]+=w
            if i in noted:
                action="confirmed"
            elif mode in ("recover","settle"):
                action="record"
                noted[i]=head[:2]
                amounts[1]+=w
            else:
                action="unrecorded"
                amounts[2]+=w
            anchor=noted.get(i)
        elif i in noted:
            action="historical-only"
            amounts[3]+=w
        decisions.append([z,status,action,anchor])
    require(row["evidence"]==evidence and row["decisions"]==decisions and row["money"]==amounts
            and row["owner_checks"]==checked and row["waiting"]==87-len(terminal)
            and row["closures"]==(87 if mode=="settle" else 0),"current eligibility and readback")
    journal(row["after"],old,budgets,noted,mode in ("settle","check"))
    if row["after"]["sequence"]==row["ledger"]["sequence"]:
        require(row["ledger"]==row["after"],"read-only journal")
    print(mode,head[0],"waiting",row["waiting"],"active/new/unrecorded/history-only",amounts,
          "sequence",row["after"]["sequence"])


def main(a):
    m,d,old,p,tips,data,states=unpack(a)
    initial=setup(m,d,old,p,tips,data,states)
    first_copy(m,d)
    identity=material(p,old["fund"]["tasks"])
    require(identity[2]==m["ack"],"captured original target acknowledgements")
    control=data["direct-finish"]
    prefix=[q for q in control["route"] if q[0]<=110]
    results={}
    for arm,steps in STEPS.items():
        path=prefix
        noted=initial.copy()
        cut=110
        ledger=d["straight-inspect"]["ledger"]
        point=d["straight-inspect"]["start"]
        for mode in steps:
            row=d[arm+"-"+mode]
            require(row["start"]==point,"same chain head across processes")
            if mode in ("advance","fork","return"):
                require(row["root"]==ledger["journal_root"] and row["sequence"]==ledger["sequence"],
                        "ordinary branch change did not write M12")
                if mode=="fork":
                    path=grow(row,path,[105,tips[105]],111,105)
                    cut=105
                elif mode=="return":
                    path=grow(row,prefix,[110,tips[110]],133,105)
                    cut=110
                else:
                    path=grow(row,path,point[:2],133 if arm=="straight" else 132,point[0])
            else:
                require(row["ledger"]==ledger,"same M12 journal across processes")
                scan(row,old,control,p,identity,path,noted,mode,cut)
                ledger=row["after"]
            point=row["end"]
        results[arm]=(ledger,noted)
    left,one=results["straight"]
    right,two=results["fork"]
    require(d["straight-check"]["end"]==d["fork-check"]["end"] and
            d["straight-check"]["route"]==d["fork-check"]["route"] and
            left["journal_root"]!=right["journal_root"] and
            dict(left,journal_root=right["journal_root"])==right and left["sequence"]==536,
            "same active branch and budget rows, distinct histories")
    require(set(one)==set(two) and len(one)==14 and [k for k in one if one[k]!=two[k]]==[63]
            and (one[63][0],two[63][0])==(133,111),"unique differing observation anchor")
    print("PASS exact pre-exit checkpoint 442, 87 bindings and common final history of active blocks")
    print("PASS terminal budgets equal, historical roots distinct, 14 payment IDs and 87 closures")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("candidate","work","deps","cargo"):
        p.add_argument("--"+key,type=Path)
    p.add_argument("--records",type=Path,default=HERE/"records")
    main(p.parse_args())
