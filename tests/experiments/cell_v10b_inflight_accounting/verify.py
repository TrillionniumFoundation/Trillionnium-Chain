"""Verify public source provenance, all receipts, retained targets and payment boundaries."""
import argparse
import base64
import copy
import json
from pathlib import Path
import zlib

from base import HERE, V, PINS, require, sha
from run import PRIOR, STAGES, PATCHED, CODE, prior, short, files, artifacts, catalog
from check_catalog import audit, ident, Plan, cases, h, coded, label, little, num

HISTORY = "face75437b3898e3ae1db9ec60335bbd73eef8dcdce51b116288585220912374"
OBSERVER = "664dd94f9a01d0daed8616c49d925d32d72c83a92da5b4763a40407325bb23e3"


def unpack(a):
    root = a.records
    meta = json.loads((root/"metadata.json").read_bytes())
    require(sha((PRIOR/"records/metadata.json").read_bytes())==HISTORY,"control receipt set")
    require(sha((PRIOR/"check_catalog.py").read_bytes())==
            "fa576d90604bfc66a5f045b12d56b623082cd314886dbf668bf32fe9ac4a4b6e","control checker")
    control = prior(a.candidate)
    audit(control)
    spec = meta["sources"]
    require(spec["revision"]==V and spec["count"]==1733 and spec["source"]==PINS
            and spec["rustc"].startswith("rustc 1.95.0 ") and
            spec["lock"]=="b07f0cb957b5a3264755ced33783bb615d0ec8f5db4f7680c33cd2ddecfd52dc"
            and spec["patch"]==sha((HERE/"pause.patch").read_bytes())==OBSERVER
            and spec["changed"]=={
                "shard.rs":"608ded772dd9c1208cc53b8cc8c0f16698e123e78056a7243d9bb31923299aa6",
                "version.rs":"387ce704f6abdf13b410dba7673d70b1537a42f49b2b4f8676d13ccd3bc2a901"
            },"two stop points only")
    require(meta["drivers"]=={n:sha((HERE/n).read_bytes()) for n in CODE},"drivers")
    if a.candidate:
        require(meta["helpers"]=={k:sha(v) for k,v in files(a.candidate).items()}
                and meta["ordinary"]==catalog.provenance(a.candidate),"ordinary source closure")
    if a.cut:
        from base import BASE
        require(spec==json.loads((a.cut/"source.json").read_bytes()) and
                all(sha((a.cut/"tree"/BASE/n).read_bytes())==v for n,v in spec["changed"].items()),
                "isolated stop source")
    builds = meta["builds"]
    require(set(builds)=={"ordinary","early_return"} and
            builds["ordinary"]["binary"]!=builds["early_return"]["binary"],"separate binaries")
    for role,details in builds.items():
        require(set(details["rlibs"])==set(catalog.ARTIFACTS) and
                all(len(bytes.fromhex(x))==32 for x in [details["binary"],*details["rlibs"].values()]),
                "dependency identities")
        if a.work:
            require(sha((a.work/role).read_bytes())==details["binary"],"binary")
            for name,pin in meta["helpers"].items():
                require(Path(name).name==name and sha((a.work/name).read_bytes())==pin,"compiled driver")
        if (role=="ordinary" and a.deps) or (role=="early_return" and a.cut):
            dep,log = ((a.deps.resolve(),a.cargo) if role=="ordinary" else
                       ((a.cut/"target/debug/deps").resolve(),a.cut/"artifacts.jsonl"))
            require(details["rlibs"]=={k:sha(v.read_bytes()) for k,v in artifacts(dep,log).items()},
                    "actual library set")
    require(not meta["smoke"] and set(meta["trials"])==set(STAGES),"full sequence only")
    observed = {}
    for step in STAGES:
        entry = meta["trials"][step]
        body = (root/(step+".txt")).read_bytes()
        require(entry["role"]==("early_return" if step in PATCHED else "ordinary") and
                entry["exit"]==0 and entry["elapsed_us"]>0 and sha(body)==entry["packed"],
                "successful process and archive "+step)
        diff = json.loads(zlib.decompress(base64.b64decode(body.strip(),validate=True)))
        fields = entry["same_fields"]
        require(fields==sorted(set(fields)) and not set(fields).intersection(diff),
                "disjoint receipt fields")
        complete = {k:control[step][k] for k in fields}
        complete.update(diff)
        require(sha(short(complete).encode())==entry["receipt"],"new full process receipt "+step)
        observed[step] = complete
    return control,observed


def envelope(tag,subject):
    blob = bytes.fromhex(subject)
    return h(b"TRNM-PON1\0"+little(len(tag),2)+tag+little(len(blob),4)+blob).hex()


def early(d,old,plan,chain):
    end = old["fund"]["end"]
    members = list(range(78,87))
    for action,has_slot,pending in [("pause-root",False,1),("resume-root",False,0),
                                     ("pause-slot",True,1),("resume-slot",True,0)]:
        x = d[action]
        ids = members+([0] if has_slot else [])
        charge = sum(plan.charge[k] for k in ids)
        size = sum(plan.sizes[k] for k in ids)
        usage = [charge,0,0,pending,size,80*size,0]
        require(x["end"]==end[:5]+[4*len(ids)-pending,len(ids),usage],"intact chain and M12 "+action)
    root,rr = d["pause-root"],d["resume-root"]
    require(root["pause"]=="OBSERVER_PAUSE_TCA3_ACK" and
            root["observed"]==rr["previous"]==rr["observed"]==plan.inv(0),"physical roots")
    require(rr["empty"]==[0,0,0] and rr["plan"]==[plan.plan,plan.plan_bytes],"source-free TCA3 completion")
    receipt = envelope(b"trnm.native-cell-version-initial-readback.v3\0",plan.effects[86])
    identities = [[ident(k,1).hex(),plan.effects[k],"Done",plan.payloads[k],0] for k in plan.groups[1]]
    require(rr["status"]==[[kind,plan.effects[86],receipt,plan.anchors[3].hex(),identities]
                           for kind in ("Pending","Done")],"second version operation and exact receipt")
    slot,sr = d["pause-slot"],d["resume-slot"]
    jobs = sorted(set(j for v in cases().values() for j in v["jobs"]))
    shard = coded(jobs[0])[1][0]
    party = bytes.fromhex(chain["parties"][0])
    owner = h(b"trnm.cell-rs46-provider-store.v1\0"+num(7,8)+label(10)+party+label(30)+
              label(40)+label(50)+party).hex()
    require(slot["pause"]=="OBSERVER_PAUSE_CSP1_ACK" and sr["empty"]==[0,0,0] and
            slot["physical"]==sr["previous"]==sr["physical"]==[plan.slots[0][1],shard,96,owner],
            "charged target survived")
    receipt = envelope(b"trnm.native-cell-shard-initial-readback.v1\0",plan.effects[0])
    require(sr["status"]==[[kind,plan.effects[0],receipt,96,0,shard] for kind in ("Pending","Done")],
            "target completion with zero repairs")
    final = d["complete"]
    require(final["stage"]==rr["stage"]==slot["stage"]==[314347,86,85],"distinct staging charges")
    expected = copy.deepcopy(old["store"]["original"]["ack"])
    expected["rows"][0][3] = "Done"
    require(final["ack"]==expected and final["end"]==old["store"]["end"],"one Done, 77 New")
    for step in ("pause-root","resume-root","pause-slot","resume-slot","complete"):
        require(all(not d[step][k] for k in ("blocks","checks","reads")),"no extra chain effects")

def samples(d,plans,roster):
    prior_end = [0,0,0,[]]
    prior_point = None
    for step in STAGES:
        x = d[step]
        require(prior_end==x["start_sample"] and (prior_point is None or prior_point==x["start"]),
                "persisted restart "+step)
        prior_end = x["end_sample"]
        prior_point = x["end"]
        seq,count = prior_point[5:7]
        paid = {"resume-first":30,"active":60,"pause-last":85,"resume-last":87,
                "pay":174,"final":174,"reopen":174}.get(step,0)
        pending = {"pause-root":86,"pause-slot":0}.get(step)
        ids = [0,1,2,3,4,5,84,85,86]
        if count==0:
            ids=[]
        elif count==9:
            ids=ids[6:]
        elif count==10:
            ids=[0]+ids[6:]
        rows=[]
        for i in ids:
            p = plans[7]
            size, amount = p.sizes[i],p.charge[i]
            charge = [size,80*size,0,0]
            credit = amount if i<paid else 0
            rows.append(dict(budget=ident(i,3).hex(),source="task:"+roster[i],cap=amount,lane="Storage",
                             committed_units=amount,resource_cap=charge,resource_charge=charge,
                             closed=step in ("final","reopen"),unallocated_units=0,pending_effects=int(i==pending),
                             historically_observed_beneficiary_credit=credit,
                             historically_observed_native_gross_debit=credit))
        require(prior_end==[seq,count,count,rows],"observed budget rows "+step)


def money(d,control,plans):
    txs = d["pay"]["transactions"]
    amounts = plans[7].charge+plans[8].charge
    capacity = sum(sum(p.sizes.values()) for p in plans.values())
    blocks = sum(sum(p.sizes.values())*(p.hi-p.lo) for p in plans.values())
    for suffix,stage,hgt,retired,start,seen,paid in [
            ("first","switch",101,87,0,0,6),("last","retire",115,174,84,85,87)]:
        pause = d["pause-"+suffix]
        resume = d["resume-"+suffix]
        previous = control[stage]
        require(pause["start"]==previous["start"] and resume["end"]==previous["end"],
                "split boundaries "+stage)
        for name in ("blocks","checks","reads"):
            require(pause[name]+resume[name]==previous[name],"full chronological "+name)
        key = "original_retired" if suffix=="first" else "replacement_retired"
        require(pause[key]==previous[key],"physical retirement "+stage)
        require(pause["accepted"]==txs[start:paid],"same authorized transactions")
        height,_,balances,tip = pause["blocks"][-1]
        require(height==hgt,"paid height")
        def receipt(i,kind):
            return [i,kind,txs[i][3],plans[7].effects[i],hgt,tip,amounts[i],amounts[i]]
        def point(n):
            earned = sum(amounts[:n])
            used = [sum(amounts),earned,earned,0,capacity,blocks,0]
            return [hgt,tip,balances,174,sum(amounts[paid:]),696+retired+n,174,used]
        require(pause["end"]==resume["start"]==point(seen),"chain ahead of journal "+suffix)
        if seen>start:
            require(pause["prefix"]==receipt(start,"New"),"partial M12 payment")
        rows = [receipt(i,"Done" if i<seen else "New") for i in range(start,paid)]
        require(resume["applied"]==rows and resume["again"]==receipt(paid-1 if seen else start,"Done"),
                "same receipts with no second charge "+suffix)
        require(resume["after"]==resume["repeated"]==point(paid),"no extra monetary movement")
        print("payment height",hgt,"accepted",paid,"journal before",seen,
              "unobserved units",sum(amounts[seen:paid]),"new records",paid-seen)


def verify(a):
    control,d=unpack(a)
    for stage in ("fund","old","handoff","resume","both","active","pay","final","reopen"):
        compared = {k:v for k,v in d[stage].items() if k not in ("start_sample","end_sample")}
        require(compared==control[stage],"unchanged full statements "+stage)
    chain=d["fund"]["chain"]
    plans={g:Plan(g,chain,cases()) for g in (7,8)}
    early(d,control,plans[7],chain)
    samples(d,plans,d["old"]["tasks"])
    money(d,control,plans)
    all_rows = [row for step in STAGES for row in d[step]["blocks"]]
    require(len(all_rows)==150 and sum(row[1] for row in all_rows)==526,"whole chain")
    require(len([x for step in STAGES for x in d[step]["reads"]])==92,"complete consumers")
    require(d["final"]["end"]==d["reopen"]["end"] and d["reopen"]["end"][5:7]==[1218,174],
            "same terminal journal")
    print("PASS 18 processes, 2 pending physical ACKs completed, 2 monetary gaps closed")
    print("PASS 150 blocks, 526 transaction entries, 92 complete reads, 174 settled Tasks, sequence 1218")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records",type=Path,default=HERE/"records")
    for name in ("candidate","deps","cargo","cut","work"):
        p.add_argument("--"+name,type=Path)
    verify(p.parse_args())
