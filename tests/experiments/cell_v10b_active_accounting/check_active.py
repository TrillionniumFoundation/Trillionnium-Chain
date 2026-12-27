"""Independent active-window checks across cold recovery, reconciliation and retirement."""
import argparse
import base64
import copy
import re
import io
from contextlib import redirect_stdout
import finish_active as finish
import json
from pathlib import Path
import zlib

from run_active import (HERE,OP,PRE,OBS,PRODUCE,NAMES,ROSTERS,prev,base,catalog,require,sha,
                        short,V,inputs,merge)
import check_open as single
import check_catalog as original
from check_catalog import Plan,cases,slot,ident


def digest(value):
    return sha(short(value).encode())


def unpack(a):
    other=base.prior(a.candidate)
    with redirect_stdout(io.StringIO()):
        original.audit(other)
    m=json.loads((a.records/"metadata.json").read_bytes())
    require(m["script"]==sha((HERE/"run_active.py").read_bytes()) and m["revision"]==V and
            m["test"]["inputs"]["active.rs"]==sha((HERE/"active.rs").read_bytes()) and
            set(m["rlibs"])==set(catalog.ARTIFACTS) and m["rustc"].startswith("rustc 1.95.0 "),
            "development build")
    require(m["finish"]==sha((HERE/"finish_active.py").read_bytes())
            and m["ordering"]["exit"]==1 and finish.REASON in m["ordering"]["stderr"],
            "native ordering diagnostic")
    if a.candidate:
        require(m["checkpoint"]["inputs"]=={k:sha(v) for k,v in finish.split_inputs(a.candidate).items()},"split observer")
        require(m["ordered"]["inputs"]=={k:sha(v) for k,v in finish.inputs(a.candidate).items()},"ordered observer")
        require(m["candidate"]==catalog.provenance(a.candidate)
                and m["test"]["inputs"]=={k:sha(v) for k,v in inputs(a.candidate).items()},"assembly")
    if a.deps:
        require(m["rlibs"]=={k:sha(v.read_bytes()) for k,v in prev.artifacts(a.deps.resolve(),a.cargo).items()},
                "ordinary candidate dependencies")
    if a.work:
        ordered=a.work/"ordered"
        require(sha((ordered/"test").read_bytes())==m["ordered"]["binary"] and
                all(Path(n).name==n and sha((ordered/n).read_bytes())==v
                    for n,v in m["ordered"]["inputs"].items()),"ordered binary")
        chk=a.work/"checkpoint"
        require(sha((chk/"test").read_bytes())==m["checkpoint"]["binary"] and
                all(Path(n).name==n and sha((chk/n).read_bytes())==v
                    for n,v in m["checkpoint"]["inputs"].items()),"checkpoint binary")
        work=a.work/"test"
        require(sha((work/"test").read_bytes())==m["test"]["binary"] and
                all(Path(n).name==n and sha((work/n).read_bytes())==v for n,v in m["test"]["inputs"].items()),
                "linked executable")
        source=a.work/"history"
        require(not any((a.work/p/n).exists() for p in ("cold","direct","staged") for n in ROSTERS),"no payment, Task, subject or seed inputs")
        require({k.name:[k.stat().st_size,sha(k.read_bytes())] for k in source.iterdir()
                 if k.is_file() and (k.name in NAMES or k.name.startswith("events.sqlite"))}==m["copy"][1],
                "complete stopped file group")
        for name,v in m["copy"][1].items():
            if not name.startswith("events.sqlite"):
                require(sha((a.work/"cold"/name).read_bytes())==v[1],"immutable metadata "+name)
                if name!="catalog-8.pin":
                    require(all(sha((a.work/k/name).read_bytes())==v[1] for k in ("direct","staged")),"unchanged read context")
    patches=bytearray()
    for i,ref in enumerate(m["parts"]):
        blob=(a.records/("part%02d.txt"%i)).read_bytes()
        require([len(blob),sha(blob)]==ref,"response part")
        patches.extend(zlib.decompress(base64.b64decode(blob)))
    extras,ref=patches.decode().split("\n",1)
    table=sorted(set(re.findall(r'"([A-Za-z0-9:]{24,})"',short(other))))+json.loads(extras)
    require(len(table)==len(set(table)),"distinct string table")
    data=json.loads(re.sub(r'"@(\d+)"',lambda v:short(table[int(v[1])]),ref))
    require(set(data)==set(m["trace"])==set(PRODUCE+OBS)|set(finish.EXTRA),"complete child responses")
    rows={}
    previous=None
    for tag in PRODUCE+OBS:
        first=other[tag] if tag in PRE else previous if tag in OBS and tag!="advance-closed" else None
        row=merge(first,data[tag])
        wall,cpu,status,pin,disk=m["trace"][tag]
        require(pin==digest(row) and len(cpu)==2 and min(cpu)>=0 and wall>0 and min(disk)>0 and status==0,
                "observer "+tag)
        rows[tag]=row
        if tag in OBS and tag!="advance-closed":
            previous=row
    for k in (*finish.DUP,"pin-root"):
        r=merge(rows.get(finish.DUP.get(k)),data[k])
        wall,cpu,status,pin,size=m["trace"][k]
        require(pin==digest(r) and wall>0 and min(cpu)>=0 and min(size)>0 and status==0,
                "separate direct read "+k)
        rows[k]=r
    return m,other,rows


def identities(plans,tasks,m):
    budgets=[single.label_hash(b"open-development-budget",t) for t in tasks]
    require(len(set(budgets))==174 and all(b!=ident(i,3).hex() for i,b in enumerate(budgets)),
            "opaque budget labels")
    archive=bytearray()
    skipped=bytearray()
    operations=[]
    for plan in plans:
        b=plan.base
        ops=[q[1] for q in plan.slots]+[ident(b+k,1).hex() for k in range(78,87)]
        operations+=ops
        order=[]
        for r in (0,1):
            order.append(85+r)
            order.extend(k for k in plan.groups[r] if k not in order)
        order.extend(range(78))
        require(len(order)==len(set(order))==87,"native receipt order")
        for k in order:
            label=(b"trnm.native-cell-shard-initial-readback.v1\0" if k<78 else
                   b"trnm.native-cell-initial-readback.v1\0" if k<85 else
                   b"trnm.native-cell-version-initial-readback.v3\0")
            native=bytes.fromhex(ops[k]+single.label_hash(label,plan.effects[k]))
            archive.extend(native)
            if plan.generation==7 or k>=36:
                skipped.extend(native)
    require([len(skipped),sha(skipped)]==json.loads((HERE/"first-check.json").read_bytes())["ack"],
            "missing first 36 replacement slots in the first trial")
    files=m["copy"][1]
    require(files["ack.bin"]==[174*64,sha(archive)],"original native readbacks for 174 distinct effects")
    for p in plans:
        require(files[f"plan-{p.generation}.crp1"][0]==p.plan_bytes and
                files[f"plan-{p.generation}.pin"][1]==sha(bytes.fromhex(p.plan)),"pinned CRP1")
    return budgets,operations


def ledger(value,control,budgets,observed,tasks):
    expected=copy.deepcopy(control)
    for r in expected["budgets"]:
        i=tasks.index(r["source"].removeprefix("task:"))
        amount=r["cap"] if i<observed else 0
        r.update(budget=budgets[i],historically_observed_beneficiary_credit=amount,
                 historically_observed_native_gross_debit=amount)
    expected["budgets"].sort(key=lambda r:r["budget"])
    expected["journal_root"]=value["journal_root"]
    expected["sequence"]+=87+observed if observed else 0
    require(value==expected and len(bytes.fromhex(value["journal_root"]))==32,"complete M12 report")


def prefix(rows,old,plans,budgets):
    for tag in PRE:
        x=rows[tag]
        y=old[tag]
        require({k:v for k,v in x.items() if k!="ledger"}=={k:v for k,v in y.items() if k!="ledger"},
                "unchanged native prehistory "+tag)
        if "ledger" in y:
            ledger(x["ledger"],y["ledger"],budgets,0,old["old"]["tasks"])
    gap=rows["gap"]
    blocks=old["switch"]["blocks"]+old["active"]["blocks"][:-1]
    require(gap["start"]==old["both"]["end"] and gap["anchor"]==gap["start"][:2]
            and gap["retired"]==old["switch"]["original_retired"] and gap["blocks"]==blocks
            and gap["reads"]==old["switch"]["reads"]+old["active"]["reads"],
            "unmodified h100-h109 physical services and native payments")
    total=sum(plans[0].charge+plans[1].charge)
    first=sum(plans[0].charge[:6])
    paid=sum(plans[0].charge[:54])
    h,_,balance,head=blocks[-1]
    require(gap["end"]==[109,head,balance,174,total-paid,789,174,
                        [total,first,first,0,1597920,73504320,0]],"producer exit checkpoint")
    return blocks


def active_walk(r,stage,plans,old,gap,blocks,ids,noted):
    tasks=old["old"]["tasks"]
    order=sorted(range(174),key=tasks.__getitem__)
    budgets,ops=ids
    chain=old["fund"]["chain"]
    require(r["sources"]==sorted(tasks) and r["terms"]==[[plans[i//87].lo,plans[i//87].hi] for i in order]
            and r["effects"]==[plans[i//87].effects[i%87] for i in order]
            and r["operations"]==[ops[i] for i in order] and
            r["bindings"]==[[ident(i,2).hex(),budgets[i],slot(i%87)] for i in order],
            "native two-term owner resolution")
    require(r["checkpoint"]==gap["anchor"] and r["initial"]==gap["start"][2] and
            r["start"]==r["end"]==[blocks[-1][0],blocks[-1][3],blocks[-1][0],blocks[-1][2]],
            "current owner and active checkpoint")
    parent=r["checkpoint"][1]
    payments=old["pay"]["transactions"][:54]
    states=[]
    events=[]
    settled=0
    amounts=plans[0].charge+plans[1].charge
    balances=r["initial"][:]
    for rec,t in zip(blocks,reversed(r["route"]),strict=True):
        h,count,net,head=rec
        require(t[:3]==[h,head,parent] and t[4:]==[count,223*count] and t[3]>t[5],"native active suffix")
        parent=head
        q=settled
        for i,at,proof,accept in payments:
            if at!=h:
                continue
            z=order.index(i)
            require(i==settled and plans[i//87].hi<=at<original.due(i),"payment after service under Task deadline")
            events.extend([[h,4,z,[1,2,4,5,6,7][slot(i)],proof,223],[h,5,z,0,accept,223]])
            balances[0]-=343
            balances[1+slot(i)]+=amounts[i]-343
            settled+=1
        require(2*(settled-q)==count and balances==net,"fee and beneficiary balances")
        states.append([h,[174-settled,0,settled,0,0,0],sum(amounts[settled:]),
                       sum(amounts[:settled]),0,0,settled*686,balances[:]])
    require(r["volume"]==[len(blocks),sum(q[3] for q in r["route"]),64]
            and r["states"]==states and r["events"]==events and settled==54 and
            r["owner_checks"]==54 and r["waiting"]==120 and r["closures"]==0,
            "complete historical branch, all native identities and supply")
    evidence=[]
    decisions=[]
    money=[0,0,0,0]
    ledger(r["ledger"],old["resume"]["ledger"],budgets,len(noted),tasks)
    for z,i in enumerate(order):
        w=amounts[i]
        if i<settled:
            _,h,proof,op=payments[i]
            evidence.append([z,"settled",w,h,op,[h,proof]])
            money[0]+=w
            if i in noted:
                action="confirmed"
            elif stage=="recover":
                action="record"
                noted[i]=r["start"][:2]
                money[1]+=w
            else:
                action="unrecorded"
                money[2]+=w
            decisions.append([z,"settled",action,noted.get(i)])
        else:
            evidence.append([z,"reserved",w,0,None,None])
            decisions.append([z,"reserved","none",None])
    require(r["evidence"]==evidence and r["decisions"]==decisions and r["money"]==money,
            "exact completed, historical, newly observed, deferred and unsubmitted roles")
    ledger(r["after"],old["resume"]["ledger"],budgets,len(noted),tasks)
    require(stage=="recover" or r["ledger"]==r["after"],"no mutation outside recovery")
    h=r["start"][0]
    old_inv=old["switch"]["original_retired"]["final"]
    target=old["retire"]["replacement_retired"]
    live=old["active"]["checks"][0]["inventory"]
    start=live if h==109 else target["before" if stage=="inventory" else "final"]
    end=live if h==109 else target["final"]
    require(r["inventory"]==[[7,old_inv,old_inv,plans[0].plan],[8,start,end,plans[1].plan]],
            "expired and retired catalog inventory and original pinned plans")
    require(r["reads"]==(gap["reads"][-1:] if h==109 else []),"fresh current lineage only")
    if h==109:
        require(all(i<87 for i in noted) and sum(amounts[87:])==85537 and
                all(plans[i//87].lo<=h<plans[i//87].hi for i in range(87,174)),"active generation funded")


def first(m,rows,plans):
    failed=json.loads((HERE/"first-check.json").read_bytes())
    require(failed["stopped_before"]=="inspect" and failed["required"]==174*64 and
            failed["reason"]=="two full sets" and set(failed["trace"])==set(PRODUCE) and
            failed["script"]!=m["script"],"missing archive control")
    early=(HERE/"run_active.py").read_text()
    first_src=early[:early.index('    main=once(main,"let t = &a.native.target;"')]+early[early.index("    main=once(main,'fn main()"):]
    require(sha(first_src.encode())==failed["script"],"earlier missing-ACK recorder")
    require(failed["native"]["inputs"]["active.rs"]==m["test"]["inputs"]["active.rs"]
            and all(failed["trace"][k][3]==digest(rows[k]) for k in PRODUCE),
            "same producer observations across both trials")
    return failed


def boundary(m,rows,p,a):
    before=rows["inventory"]["inventory"][1][1]
    mark=rows["pin-root"]
    shared=set(p.groups[0])&set(p.groups[1])
    require(len(shared)==1 and sum(p.sizes[k] for k in shared)==4096,"single shared live member")
    require(m["stale"]["exit"]==101 and len(m["stale"]["pins"])==2,"earlier exact-pin diagnostic")
    for msg,side,n in zip(m["stale"]["pins"],["left","right"],[5,4],strict=True):
        require(msg==side+": CellVersionCatalogAnchorV3 { generation: "+str(n)+", commitment: "
                +str(list(p.anchors[n-1][12:]))+" }","native generation compared with exact application pin")
    after=before.copy()
    after[1]=p.anchors[4].hex()
    after[3]=after[5]=after[6]=1
    after[11]=sum(p.sizes[k] for k in set(p.groups[0])-shared)
    require(mark==dict(start=rows["inventory"]["start"],root=p.roots[0][0].hex(),
                       before=before,after=after,sequence=837,ledger=rows["check"]["after"]["journal_root"]),
            "pin and inventory immediately after the first successful root")
    require(rows["direct-recover"]==rows["recover"] and rows["direct-advance-closed"]==rows["advance-closed"],
            "same h109 reconciliation and same empty h110 packet from independent restart")
    expected=copy.deepcopy(rows["inventory"])
    expected["inventory"][1][1]=after
    require(rows["staged-inventory"]==expected and rows["staged-verify"]==rows["verify"],
            "same final native inventories, settled effects, balance walk and M12 report")
    require(m["branch"][1]["catalog-8.pin"]==[len(p.anchors[3]),sha(p.anchors[3])] and
            m["copy"][1]["catalog-8.pin"]==m["branch"][1]["catalog-8.pin"],"stopped common branch")
    latest="staged"
    if "continuation" in m:
        resume=m["continuation"]
        latest="saved"
        require(resume["script"]==sha((HERE/"continue_sample.py").read_bytes())
                and resume["boundary"]=="pin-root" and resume["missing_terminal_receipt"] is True
                and resume["source"][1]["catalog-8.pin"]==[44,sha(p.anchors[4])],
                "retained first-root prefix, explicit copy and reader")
        if a.work:
            require((a.work/"staged/catalog-8.pin").read_bytes()==p.anchors[4]
                    and not any((a.work/"saved"/n).exists() for n in ROSTERS),"stopped source unchanged")
    if a.work:
        require((a.work/"cold/catalog-8.pin").read_bytes()==p.anchors[3] and
                all((a.work/k/"catalog-8.pin").read_bytes()==p.anchors[5] for k in ("direct",latest)),
                "full transition of successfully closed owner pins")
    print("h110 catalog",before[9],after[9],rows["verify"]["inventory"][1][2][9],
          "bytes, first-retired-only",after[11])


def verify(a):
    m,old,rows=unpack(a)
    table=cases()
    plans=[Plan(g,old["fund"]["chain"],table) for g in (7,8)]
    tasks=old["old"]["tasks"]
    ids=identities(plans,tasks,m)
    blocks=prefix(rows,old,plans,ids[0])
    start=rows["gap"]["end"]
    point=[109,start[1],109,start[2]]
    head=rows["gap"]["journal_root"]
    notes={i:[101,blocks[0][3]] for i in range(6)}
    for stage in OBS:
        row=rows[stage]
        require(row["start"]==point,"same native owner across exits")
        if stage=="advance-closed":
            block=row["block"]
            require(block[:3]==[110,0,point[3]] and row["end"]==[110,block[-1],110,point[3]] and
                    row["sequence"]==837 and row["journal_root"]==head and
                    block[-1]!=old["active"]["blocks"][-1][-1],"no new payment in first closed block")
            blocks.append(block)
        else:
            require(row["ledger"]["journal_root"]==head,"same local ledger across exits")
            active_walk(row,stage,plans,old,rows["gap"],blocks,ids,notes)
            head=row["after"]["journal_root"]
        point=row["end"]
    failed=first(m,rows,plans)
    boundary(m,rows,plans[1],a)
    require(len(notes)==54 and rows["inspect"]["money"]==[47994,0,44304,0] and
            rows["recover"]["money"]==[47994,44304,0,0] and rows["verify"]["money"]==[47994,0,0,0],
            "reconciliation amounts")
    print("PASS two pinned CRP1 plans, 174 archived ACKs, all balances and 108 confirmed transactions")
    print("h109 observation counts 6 to 54, M12 sequence 789 to 837, gross 47994, no new transfers")
    print("h109 three cold reads plus independent recovery, 87 live duties, h110 both retired and no new read")
    print("journal",rows["gap"]["journal_root"],head)
    for label,series in (("producer",PRODUCE),("initial",OBS[:-2]),("direct",finish.EXTRA[:4]),("staged",finish.EXTRA[4:])):
        print(label,len(series),"wall us",sum(m["trace"][t][0] for t in series),
              "CPU us",sum(sum(m["trace"][t][1]) for t in series))
    print("initial stop before recovery",failed["ack"][0],"of",failed["required"],"bytes")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","deps","work","cargo"):
        parser.add_argument("--"+name,type=Path)
    parser.add_argument("--records",type=Path,default=HERE/"records")
    verify(parser.parse_args())
