"""Audit four fresh development histories at two pre-copy pause boundaries."""
import argparse
import base64
import copy
import json
from pathlib import Path
import zlib

from observe import HERE, V, EARLIER, require, sha, short, sources, artifacts, catalog, SCRIPT, PAUSES, ARMS
from prepare import BASE, PINS
from cancel import FLOW, cancel_inputs
from run import prior, PRIOR
from check_catalog import audit, ident, Plan, cases, h, coded, label, little, num, due

PATCH = "fd56b55bbc3c71e5b609f0201a1e4fa45f8a9f270e3c03c169820316de4f44cb"
CUT = "5bcdd7ac344c17f8bd7622b96a88971e42bbff9db729e5bdf44643ab05fe445d"
STEPS = {**ARMS,"cancel":FLOW}


def check_build(a,meta,extra):
    m = meta["sources"]
    require(m["revision"]==V and m["count"]==1733 and m["source"]==PINS
            and m["rustc"].startswith("rustc 1.95.0 ")
            and m["lock"]=="b07f0cb957b5a3264755ced33783bb615d0ec8f5db4f7680c33cd2ddecfd52dc"
            and m["patch"]==sha((HERE/"pause.patch").read_bytes())==PATCH
            and m["changed"]=={**PINS,"shard.rs":CUT},"isolated observer-only build")
    require(meta["drivers"]=={n:sha((HERE/n).read_bytes()) for n in SCRIPT}
            and extra["files"]=={n:sha((HERE/n).read_bytes()) for n in ("cancel.py","cancel.rs")},
            "observer provenance")
    if a.candidate:
        require(meta["candidate"]==catalog.provenance(a.candidate)
                and meta["build_inputs"]=={k:sha(v) for k,v in sources(a.candidate).items()}
                and extra["inputs"]=={k:sha(v) for k,v in cancel_inputs(a.candidate).items()},
                "actual candidate and helper sources")
    if a.cut:
        require(m==json.loads((a.cut/"source.json").read_bytes()) and
                all(sha((a.cut/"tree"/BASE/n).read_bytes())==v for n,v in m["changed"].items()),
                "actual test cuts")
    builds = meta["builds"]
    require(set(builds)=={"ordinary","stop"} and
            len({extra["binary"],*(r["binary"] for r in builds.values())})==3,"three executables")
    for role,item in builds.items():
        require(set(item["rlibs"])==set(catalog.ARTIFACTS) and
                all(len(bytes.fromhex(x))==32 for x in [item["binary"],*item["rlibs"].values()]),
                "library identities")
        if (role=="ordinary" and a.deps) or (role=="stop" and a.cut):
            dep,log = ((a.deps.resolve(),a.cargo) if role=="ordinary" else
                       ((a.cut/"target/debug/deps").resolve(),a.cut/"artifacts.jsonl"))
            require(item["rlibs"]=={k:sha(v.read_bytes()) for k,v in artifacts(dep,log).items()},
                    "linked public libraries")
    if a.work:
        for path,inputs in ((a.work,meta["build_inputs"]),(a.work/"cancel-step",extra["inputs"])):
            require(all(Path(n).name==n and sha((path/n).read_bytes())==v for n,v in inputs.items()),
                    "driver bytes")
        for name,row in [*builds.items(),("cancel-step/cancel",extra)]:
            require(sha((a.work/name).read_bytes())==row["binary"],"executable bytes")


def unpack(a):
    require(sha((PRIOR/"records/metadata.json").read_bytes())==
            "face75437b3898e3ae1db9ec60335bbd73eef8dcdce51b116288585220912374" and
            sha((PRIOR/"check_catalog.py").read_bytes())==
            "fa576d90604bfc66a5f045b12d56b623082cd314886dbf668bf32fe9ac4a4b6e" and
            sha((EARLIER/"run.py").read_bytes())==
            "c8ef20f0476a8a595cd84b62eb05fdf598b77f630fa151d9d0f96b5631b68911" and
            sha((EARLIER/"base.py").read_bytes())==
            "0b6031b0c1fa907be3d9701fad223bf2dbb62a64f4a4c92d07290f5fa2da867a",
            "known public control and helpers")
    old = prior(a.candidate)
    print('Separate historical catalog control')
    audit(old)
    print('Fresh pre-copy histories')
    meta = json.loads((a.records/"metadata.json").read_bytes())
    extra = json.loads((a.records/"cancel.json").read_bytes())
    check_build(a,meta,extra)
    require(not meta["pilot"] and set(meta["runs"])==set(ARMS),"complete public runs")
    histories = {}
    for arm,steps in STEPS.items():
        record = extra if arm=="cancel" else meta["runs"][arm]
        data = (a.records/(arm+".txt")).read_bytes()
        require(record["packed"]==sha(data),"archive "+arm)
        raw = zlib.decompress(base64.b64decode(data.strip(),validate=True))
        d = json.loads(raw)
        require(set(d)==set(steps) and short(d).encode()==raw,"exact phases "+arm)
        for step,row in zip(steps,record["phases"],strict=True):
            role = "stop" if step in PAUSES else "cancel" if step=="cancel" else "ordinary"
            require(row[2]>0 and row==[step,role,row[2],0,sha(short(d[step]).encode())],
                    "process and receipt "+arm+" "+step)
        histories[arm] = d
    for name,d in histories.items():
        require(d["prepare"]==histories["repair"]["prepare"],"same initial state")
        if name!="reserved":
            upto = {"cancel":3,"repair":6,"lapse":6}[name]
            require(all(d[k]==histories["repair"][k] for k in STEPS[name][:upto]),
                    "identical common prefix "+name)
    return old,histories


def envelope(tag,*parts):
    return h(b"TRNM-PON1\0"+little(len(tag),2)+tag+b"".join(little(len(x),4)+x for x in parts)).hex()


def budget(i,task,amount,charge,pending=False,closed=False):
    return dict(budget=ident(i,3).hex(),source="task:"+task,cap=amount,lane="Storage" if i==0 else "Repair",
                committed_units=amount,resource_cap=charge,resource_charge=charge,closed=closed,
                unallocated_units=0,pending_effects=int(pending),historically_observed_beneficiary_credit=0,
                historically_observed_native_gross_debit=0)


def check_reads(row,old,plan,height,tip,repair,reopen):
    expected = copy.deepcopy(old["store"]["original"]["ack"])
    expected.update(height=height,tip=tip)
    for i,ack in enumerate(expected["rows"]):
        if i==0 or reopen:
            ack[3] = "Done"
    if repair:
        expected["rows"][0][-2:] = [0,96]
    require(row["plan_read"]==expected,"78 checked targets and payload provenance")
    receipt = [4,height,plan.retained.hex(),cases()["packed"]["proof"]["commitment"],2,14,131312]
    require(row["consumer"]==[7,height,tip,78,131278,13,203244,334522,262556,8,7,84661,receipt],
            "full reconstruction and cold consumer")


def branch(name,d,old,plan):
    base = old["fund"]
    base_store = old["store"]["original"]
    chain = base["chain"]
    party = bytes.fromhex(chain["parties"][0])
    original = base["tasks"][0]
    task = envelope(b"task-instance-v3",*(bytes.fromhex(chain[k]) for k in ("network","parameters","sponsor")),
                    little(92),party,little(400),little(125))
    require(task not in base["tasks"],"distinct repair funding")
    effect = bytes.fromhex(plan.effects[0])
    subject = envelope(b"trnm.native-cell-shard-repair-subject.v1\0",effect,ident(200,1),ident(200,2))
    receipt = envelope(b"trnm.native-cell-shard-initial-readback.v1\0",effect)
    repair_receipt = envelope(b"trnm.native-cell-shard-repair-readback.v1\0",bytes.fromhex(subject))
    owner = h(b"trnm.cell-rs46-provider-store.v1\0"+num(7,8)+label(10)+party+label(30)+
              label(40)+label(50)+party).hex()
    jobs = sorted(set(j for v in cases().values() for j in v["jobs"]))
    shard = coded(jobs[0])[1][0]
    require(plan.charge[0]==615 and plan.sizes[0]==4096,"storage price and capacity")
    target = [owner,plan.slots[0][1],["unavailable","cell: retention unavailable"]]
    amount = [4096,327680,0,0]
    repair_cap = [5000000000,96,96,1]
    first = [314347,86,85]
    height,tip,balances = base["end"][:3]
    original_money = balances[0]
    state = dict(balances=[10000000]*3+[0]*4,chain=[],claims=0,journal="0"*64,
                 rows=[],sequence=0,sources=0)
    seq = count = 0
    pending = closed = funded = fixed = cancelled = False
    seen = {tip}
    def monetary(n):
        escrow = None if n>due(0) else 0 if n==due(0) or cancelled else 615
        refund = sum(x for i,x in enumerate(plan.charge) if due(i)<=n and (i or not cancelled))
        sponsor = original_money+refund+(615-291 if cancelled else 0)-(400+419 if funded else 0)
        return escrow,sponsor

    def check_tip(t):
        require(len(bytes.fromhex(t))==32 and t not in seen,"distinct new block")
        seen.add(t)
        return t

    for step in STEPS[name]:
        row = d[step]
        end = row["end"]
        require(row["start"]==state,"state survives restart "+step)
        if step=="prepare":
            for key in ("blocks","tasks","roots","plan","stage","inventory"):
                require(row[key]==(base if key in ("blocks","tasks") else base_store)[key],
                        "unchanged control "+key)
            count,seq = 9,36
        else:
            if step not in PAUSES:
                require(row["before"]==target,"retained state before "+step)
            if step!="cancel":
                staged = step in ("reserve","intent","initial","staged","repair","finish")
                require(row["available"]==row["cache_after"]==(first if staged else [0,0,0]),
                        "scratch CAS "+step)
        if step in PAUSES:
            pending = step=="intent"
            seq += 2+int(pending)
            count += 1
            require(row["pause"]==("PAUSE_AFTER_INTENT" if pending else "PAUSE_BEFORE_INTENT"),
                    "planned stop")
        if step in ("empty","staged","after-wait"):
            require(pending and row["storage_error"]=="NATIVE_CELL_OWNER: cell: chunk digest"
                    and "storage" not in row and state==end,"no publication on storage replay")
        if step in ("wait","fund-repair","cancel"):
            height += 1
            tip = check_tip(end["chain"][0][2])
            if step=="fund-repair":
                require(row["task"]==[task,92,party.hex(),239],"exact added Task")
                funded = True
            if step=="cancel":
                require(row["transition"]==["reserved","cancelled"] and row["cancel"][:2]==[92,191] and
                        len(bytes.fromhex(row["cancel"][2]))==32,"ordinary cancellation")
                cancelled = True
        if step in ("initial","repair"):
            target = [owner,plan.slots[0][1],["verified",shard,96]]
        if step in ("repair","repair-read"):
            new = step=="repair"
            require(pending and funded and fixed!=new,"separate repair order")
            if new:
                fixed = True
                seq += 4
                count += 1
            cpu = row["repair"][-1]
            require(0<cpu[1]<=repair_cap[0] and cpu==[new,cpu[1],repair_cap[0]],"repair timing")
            require(row["repair"]==["New" if new else "Done",subject,repair_receipt,
                                    True,False,0,96,shard,cpu],"independent repair receipt")
        if step in ("initial","resolve","again"):
            typ = {"initial":"New","resolve":"Pending","again":"Done"}[step]
            require(row["storage"]==[typ,effect.hex(),receipt,True,False,
                                     0 if fixed else 96,96 if fixed else 0,shard,None],
                    "same original receipt "+typ)
            seq += {"initial":2,"resolve":1,"again":0}[step]
            pending = False
        if step in ("finish","reopen"):
            if step=="finish":
                count += 77
                seq += 77*4
            check_reads(row,old,plan,height,tip,fixed,step=="reopen")
        if step in ("expire","post-expiry"):
            last = 100 if step=="expire" else 132
            for n,tick in zip(range(height+1,last+1),row["ticks"],strict=True):
                tip = check_tip(tick[1])
                require(tick==[n,tip,*monetary(n)],"complete expiry and refund history")
            height = last
            require(row["close"]==("Done" if closed else "New") and pending
                    and row["retirement_error"]=="NATIVE_CELL_OWNER: BUDGET_COMPLETED_EFFECT_BINDING"
                    and "retired" not in row,"historical hold and incomplete receipt")
            seq += int(not closed)
            closed = True
        if step!="prepare":
            require(row["target"]==target,"physical state after "+step)
        escrow,sponsor = monetary(height)
        chain_rows = [[original,height,tip,escrow]]+([[task,height,tip,400]] if funded else [])
        rows = [budget(0,original,615,amount,pending,closed)] if count>=10 else []
        if fixed:
            rows.append(budget(200,task,400,repair_cap))
        expected = dict(balances=[sponsor,*balances[1:]],chain=chain_rows,claims=count,
                        sources=count,sequence=seq,journal=end["journal"],rows=rows)
        require(len(bytes.fromhex(end["journal"]))==32 and
                (seq==state["sequence"])==(end["journal"]==state["journal"]) and end==expected,
                "account, budget and history "+name+" "+step)
        if step in ("expire","post-expiry"):
            require(row["before_close"]=={**state,"chain":chain_rows,"balances":expected["balances"]},
                    "M12 unchanged before explicit close")
        state = expected
    print(name,len(d),"processes, height",height,"sequence",seq,"claims",count,
          "storage pending",int(pending),"sponsor",sponsor)


def verify(a):
    old,histories = unpack(a)
    plan = Plan(7,old["fund"]["chain"],cases())
    for name,d in histories.items():
        branch(name,d,old,plan)
    require(histories["cancel"]["post-expiry"]["end"]["balances"][0]+291==
            histories["lapse"]["post-expiry"]["end"]["balances"][0],"only cancellation fee differs")
    print("PASS 33 processes, 7 unavailable rechecks, 1 separately funded repair, 4 cold reads")
    print("PASS 2 closed budgets still pending at 132, 0 original retries written after intent")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records",type=Path,default=HERE/"records")
    for name in ("candidate","deps","cargo","cut","work"):
        p.add_argument("--"+name,type=Path)
    verify(p.parse_args())
