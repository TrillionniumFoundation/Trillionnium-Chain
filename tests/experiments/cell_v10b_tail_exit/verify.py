"""Verify public source provenance, all receipts, retained targets and payment boundaries."""
import argparse
import base64
import copy
import json
from pathlib import Path
import zlib

from drive import HERE, V, PRIOR, STEPS, SCRIPT, FILES, prior, short, sources, artifacts, catalog, require, sha
from base import PINS, BASE
from check_catalog import audit, Plan, cases, h, coded, label, due, num

HISTORY = "face75437b3898e3ae1db9ec60335bbd73eef8dcdce51b116288585220912374"
OBSERVER = "c6d778db43ec7a9cb5ac29ddc8d44ec0d89d2d0d732e5be7bdc344dcac95610f"


def unpack(a):
    root = a.records
    meta = json.loads((root/"metadata.json").read_bytes())
    require(sha((PRIOR/"records/metadata.json").read_bytes())==meta["reference"]==HISTORY,"control receipt set")
    require(sha((PRIOR/"check_catalog.py").read_bytes())==
            "fa576d90604bfc66a5f045b12d56b623082cd314886dbf668bf32fe9ac4a4b6e","control checker")
    control = prior(a.candidate)
    print('Checking the earlier uninterrupted control first')
    audit(control)
    spec = meta["sources"]
    require(spec["revision"]==V and spec["count"]==1733 and spec["source"]==PINS
            and spec["rustc"].startswith("rustc 1.95.0 ") and
            spec["lock"]=="b07f0cb957b5a3264755ced33783bb615d0ec8f5db4f7680c33cd2ddecfd52dc"
            and spec["patch"]==sha((HERE/"pause.patch").read_bytes())==OBSERVER
            and spec["changed"]=={
                "shard.rs":"0379092a4c72f9ee8497ad660c1d610f83de13c4c9bcd464ad71cc1563989a6f",
                "version.rs":PINS["version.rs"]
            },"single stop in disposable build")
    require(meta["drivers"]=={n:sha((HERE/n).read_bytes()) for n in SCRIPT},"drivers")
    if a.candidate:
        require(meta["build_inputs"]=={k:sha(v) for k,v in sources(a.candidate).items()}
                and meta["candidate"]==catalog.provenance(a.candidate),"ordinary source closure")
    if a.cut:
        require(spec==json.loads((a.cut/"source.json").read_bytes()) and
                all(sha((a.cut/"tree"/BASE/n).read_bytes())==v for n,v in spec["changed"].items()),
                "isolated stop source")
    builds = meta["builds"]
    require(set(builds)=={"ordinary","stop"} and
            builds["ordinary"]["binary"]!=builds["stop"]["binary"],"separate binaries")
    for role,details in builds.items():
        require(set(details["rlibs"])==set(catalog.ARTIFACTS) and
                all(len(bytes.fromhex(x))==32 for x in [details["binary"],*details["rlibs"].values()]),
                "dependency identities")
        if a.work:
            require(sha((a.work/role).read_bytes())==details["binary"],"binary")
            for name,pin in meta["build_inputs"].items():
                require(Path(name).name==name and sha((a.work/name).read_bytes())==pin,"compiled driver")
        if (role=="ordinary" and a.deps) or (role=="stop" and a.cut):
            dep,log = ((a.deps.resolve(),a.cargo) if role=="ordinary" else
                       ((a.cut/"target/debug/deps").resolve(),a.cut/"artifacts.jsonl"))
            require(details["rlibs"]=={k:sha(v.read_bytes()) for k,v in artifacts(dep,log).items()},
                    "actual library set")
    body=(root/"extra.txt").read_bytes()
    require(sha(body)==meta["packed"],"packed receipts")
    extra=json.loads(zlib.decompress(base64.b64decode(body)))
    require(set(extra)==set(STEPS)-set(control),"new receipts")
    common={"start","end","blocks","checks","reads"}
    require(set(extra["resume-ack"])==common|{"ledger","budget_start","budget_end","target_start",
            "target_end","applied","repeated"} and set(extra["before-tail"])==common and
            set(extra["depart-paid"])=={"start","block","point","budget"} and
            set(extra["resume-paid"])==common|{"lookup","budget_start","budget_end","observed","transactions"},
            "public receipt fields")
    require([t[0] for t in meta["trace"]]==list(STEPS),"chronology")
    for step,role,elapsed,code,pin,_,_ in meta["trace"]:
        obj=extra[step] if step in extra else control[step]
        require(role==("stop" if step=="depart-ack" else "ordinary") and
                elapsed>0 and code==0 and pin==sha(short(obj).encode()),"full receipt "+step)
    return meta,control,extra


def initial_trial(meta,extra,local):
    pin=sha((HERE/"first.json").read_bytes())
    require(pin=="d7cb9cd2791a2b6a72f2d45c58cac80fb3348650729e2c61657c929662ff0483" and
            sha((HERE/"first-code.patch").read_bytes())==
            "83faf625cdd67c7697ca0d31fce7f2e0a9dce3d606464ff5ec888afc1a603843","first attempt")
    prior=json.loads((HERE/"first.json").read_bytes())
    require((prior["selection"],prior["exit_stage"],prior["error"],prior["exit_code"])==
            ("Node::history","resume-paid","HEADER_CODEC",1),"first trial stopped")
    require(len(prior["trace"])==12,"first prefix")
    for left,right in zip(prior["trace"],meta["trace"][:12],strict=True):
        require(left[:2]==right[:2] and left[3:]==right[3:] and left[2]>0,"same first 12 outcomes")
    clone=json.loads((HERE/"first-retry.json").read_bytes())
    require(clone["elapsed_us"]>0 and clone["exit_code"]==0 and clone["checkpoint"]==pin and
            clone["adapter"]==sha((HERE/"retry.py").read_bytes()) and
            clone["before"]==prior["trace"][-1][-1] and clone["after"]==meta["trace"][12][-1] and
            clone["response"]==sha(short(extra["resume-paid"]).encode()),"copied checkpoint reopens equally")
    if local:
        require(clone["observer"]==meta["builds"]["ordinary"]["binary"] and
                all(meta["builds"][r]["rlibs"]==prior["builds"][r]["rlibs"] for r in ("ordinary","stop")),
                "recorded ordinary build and same first library set")
    print("PASS same 12-phase prefix, generic history stopped, copied checkpoint matches growth recovery")


def application_files(meta,control,plans):
    subjects=[p.effects[i] for p in plans for i in range(87)]
    txs=control["pay"]["transactions"]
    tasks=control["old"]["tasks"]
    previous=[]
    for step,_,_,_,_,pre,post in meta["trace"]:
        count={"fund":0,"store":87,"old":87}.get(step,174)
        p={"switch":30,"active":60,"retire":87,"before-tail":171,"depart-paid":171,
           "resume-paid":174,"final":174,"reopen":174}.get(step,0)
        body=[tasks[:87 if step in ("fund","store") else 174],subjects[:count]+[None]*(174-count),txs[:p]]
        expected=[[f,len(x),sha(short(x).encode())] for f,x in zip(FILES,body,strict=True)]
        require(pre==previous and post==expected,"saved task, subject and receipt lists "+step)
        previous=post


def last_target(d,old,p,chain,table):
    fresh=d["resume-ack"]
    complete=old["resume"]
    h98=complete["start"]
    target=complete["end"]
    done=h98[:5]+target[5:]
    pending=copy.deepcopy(done)
    pending[5]-=1
    pending[7][3]=1
    require(fresh["start"]==pending and fresh["applied"]==fresh["repeated"]==done,"single completion")
    row=complete["ledger"]["budgets"][164]
    require(fresh["budget_start"]==dict(row,pending_effects=1) and fresh["budget_end"]==row,"same charge")
    jobs=sorted(set(j for x in table.values() for j in x["jobs"]))
    shard=coded(jobs[12])[1][5]
    party=bytes.fromhex(chain["parties"][5])
    store=h(b"trnm.cell-rs46-provider-store.v1\0"+num(8,8)+label(15)+party+label(35)+
            label(45)+label(55)+party).hex()
    operation=p.slots[77][1]
    require(d["depart-ack"]==["FINAL_ACK",operation,p.effects[77],shard],"last acknowledged slot")
    require(fresh["target_start"]==fresh["target_end"]==[operation,store,shard,p.payloads[77]],
            "target identity and length")
    first,second=fresh["checks"]
    p.check(second,98,h98[1],"cold")
    expected=copy.deepcopy(second)
    expected["ack"]["rows"][77][3]="Pending"
    require(first==expected,"77 Done plus terminal Pending, then 78 Done")
    for key in ("reads","blocks","end","ledger"):
        require(fresh[key]==complete[key],"same aggregate "+key)
    print("PASS cold ACK at height 98, 77 Done plus 1 Pending, then 78 Done",
          "| seq",pending[5],done[5],"| slot bytes",p.payloads[77])


def last_payment(d,old,plans,chain):
    before,cut,later=[d[k] for k in ("before-tail","depart-paid","resume-paid")]
    base=old["pay"]
    require(before["start"]==base["start"] and before["blocks"]+[cut["block"]]==base["blocks"],
            "same 15 payment blocks")
    require(not any([before["checks"],before["reads"],later["checks"],later["blocks"],later["reads"]]),
            "no extra blocks or reads")
    amounts=plans[0].charge+plans[1].charge
    h,_,balances,tip=base["blocks"][-2]
    commit=sum(amounts)
    paid=sum(amounts[:171])
    resources=base["end"][7][4:]
    at129=[h,tip,balances,sum(due(i)>=h for i in range(174)),commit-paid,6*174-3,174,
           [commit,paid,paid,0,*resources]]
    require(h==129 and before["end"]==cut["start"]==at129,"171 payments observed and saved")
    prior_escrow=at129[4]
    tip_state=base["end"]
    deltas=[a-b for a,b in zip(tip_state[2],balances,strict=True)]
    require(prior_escrow==3*1231 and tip_state[4]==0 and deltas==[-3*343,3*(1231-343),0,0,0,0,0]
            and prior_escrow-sum(deltas)==6*343,"last block fees and provider net credit")
    expected=copy.deepcopy(tip_state)
    expected[5]-=1
    for k in (1,2):
        expected[7][k]-=amounts[-1]
    require(cut["point"]==later["start"]==expected and later["end"]==base["end"],
            "130 all paid, 173 observed, one journal append")
    previous=old["resume"]["ledger"]["budgets"][173]
    finished=dict(old["final"]["ledger"]["budgets"][173],closed=False)
    require(cut["budget"]==later["budget_start"]==previous and later["budget_end"]==finished,
            "last task historical amount and retained charge")
    require(later["lookup"]==[129,tip,expected[1],51357,[223]*6],"one PGH2 packet, six envelopes")
    require(later["transactions"]==base["transactions"],"all proof and accept identities")
    rows=[[i,plans[1].effects[i-87],chain["parties"][0],amounts[i],amounts[i],
           "New" if i==173 else "Done","Done",1044 if i==173 else 1043] for i in range(171,174)]
    require(later["observed"]==rows,"two recorded, one missing, three Done on replay")
    print("PASS paid at 130 | saved 171 | observed 173 -> 174 | gross",
          expected[7][2],"->",commit,"| escrow",expected[4],"| seq",expected[5],base["end"][5])
    print("PASS cold close at 150 | seq",old["reopen"]["end"][5],
          "| historical commitments",commit,"| open budgets 0")


def main(a):
    meta,old,d=unpack(a)
    table=cases()
    chain=old["fund"]["chain"]
    plans=[Plan(n,chain,table) for n in (7,8)]
    initial_trial(meta,d,a.records.resolve()==(HERE/'records').resolve())
    application_files(meta,old,plans)
    last_target(d,old,plans[1],chain,table)
    last_payment(d,old,plans,chain)
    require(1+sum(len(x["checks"]) for step in STEPS
                  for x in [d.get(step,old.get(step))] if isinstance(x,dict) and "checks" in x)==8,
            "complete aggregate passes including original store")
    print("PASS 15 cold phases, 8 completed aggregate passes and one interrupted tail ACK")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","deps","cargo","work","cut"):
        parser.add_argument("--"+name,type=Path)
    parser.add_argument("--records",type=Path,default=HERE/"records")
    main(parser.parse_args())
