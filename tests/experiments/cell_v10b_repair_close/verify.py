"""Read-only independent accounting for the two post-repair synthetic histories."""
import argparse
import base64
import copy
import json
from pathlib import Path
import zlib

from close import (HERE, PRE, V, BRANCHES, CONTINUE, RECOVER, original, previous, codes,
                   hashes, inputs, sources, key, steps, sha, short, require, catalog, artifacts)
from check_catalog import Plan, ident, due, slot, cases

IDS = [*range(87),200]
PROFILE = dict(active=(99,352),deadline=(100,528),
               **{"storage-block":(101,528),"storage-observe":(101,534),"storage-rest":(115,615)},
               choice=(116,615),prune=(132,615),receive=(132,615),reopen=(132,615))


def library(a,meta):
    base = meta["prefix"]
    ref = json.loads((PRE/"records/metadata.json").read_bytes())
    require(sha((PRE/"verify.py").read_bytes())==
            "4e7eb79575d88fb0c4ddc2cd182ce5ff63e08ba3edc044f6c5373507bc664e95","public prefix checker")
    require(meta["drivers"]==codes() and set(meta["runs"])==set(BRANCHES),"drivers and arms")
    for name in ("drivers","sources","candidate","build_inputs"):
        require(base[name]==ref[name],"same source "+name)
    require(set(base["builds"])=={"ordinary","stop"} and len(bytes.fromhex(meta["binary"]))==32,
            "prefix binary identities")
    for name,build in base["builds"].items():
        require(len(bytes.fromhex(build["binary"]))==32 and set(build["rlibs"])==set(catalog.ARTIFACTS),
                "prefix roles")
        if a.common:
            require(sha((a.common/name).read_bytes())==build["binary"],"local prefix executable")
        if (name=="ordinary" and a.deps) or (name=="stop" and a.cut):
            dep,log = ((a.deps.resolve(),a.cargo) if name=="ordinary" else
                       ((a.cut/"target/debug/deps").resolve(),a.cut/"artifacts.jsonl"))
            require(build["rlibs"]=={k:sha(v.read_bytes()) for k,v in artifacts(dep,log).items()},
                    "local library set")
    if a.work:
        require(sha((a.work/"close").read_bytes())==meta["binary"] and
                all(Path(k).name==k and sha((a.work/k).read_bytes())==v for k,v in meta["inputs"].items()),
                "local continuation driver")
    if a.candidate:
        require(catalog.provenance(a.candidate)==base["candidate"]
                and hashes(sources(a.candidate))==base["build_inputs"]
                and hashes(inputs(a.candidate))==meta["inputs"],"pinned build inputs")
    if a.cut:
        require(json.loads((a.cut/"source.json").read_bytes())==base["sources"],"test-only stop")


def read(a,run,arm,ref):
    parts = {}
    for group in ("first","last"):
        packed = (a.records/(arm+"-"+group+".txt")).read_bytes()
        require(sha(packed)==run["files"][group],"archive hash")
        raw = zlib.decompress(base64.b64decode(packed.strip(),validate=True))
        subset = json.loads(raw)
        require(short(subset).encode()==raw and not (set(parts)&set(subset)),"canonical archive")
        parts.update(subset)
    require(set(parts)=={name for _,_,name in steps()},"exact phase set")
    pre,d = {},{}
    for (step,role,name),entry in zip(steps(),run["phases"],strict=True):
        item = parts[name]
        if role!="close":
            require(all(k in ref[step] and ref[step][k]!=v for k,v in item.items()),"prefix differences")
            item = {**ref[step],**item}
            pre[step] = item
        else:
            d[step] = item
        require(entry[2]>0 and entry==[name,role,entry[2],0,sha(short(item).encode())],
                "fresh process receipt "+name)
    return pre,d


def blocks(arm,d,start,plan):
    paid = arm=="paid"
    base = start["balances"]
    tips = {22:start["chain"][0][2]}
    balances = {22:base}
    fees = len(IDS)*419 + 4*299
    escrow = sum(plan.charge)+400
    require(sum(base)+fees+escrow==30000000 and escrow==85937,"opening funds")
    expected = d["storage-rest"]["executed"]
    require(len(expected)==87 and d["storage-block"]["executed"]==expected[:6],"first 87 settlements")
    txs = {i:x for i,x in enumerate(expected)}
    if paid:
        txs[200] = d["choice"]["executed"]
        require(d["choice"]["nonces"]==[23,180],"repair nonces")
    else:
        require("executed" not in d["choice"] and "nonces" not in d["choice"],"unsubmitted")
    ids = [x for v in txs.values() for x in v[2:]]
    require(len(ids)==len(set(ids))==2*len(txs) and all(len(bytes.fromhex(x))==32 for x in ids),
            "distinct proof and acceptance identifiers")
    last = 22
    for name,(height,_) in PROFILE.items():
        for h,row in zip(range(last+1,height+1),d[name]["blocks"],strict=True):
            net = balances[h-1][:]
            batch = []
            if 101<=h<=115:
                i = 6*(h-101)
                batch = list(range(i,min(i+6,87)))
            elif paid and h==116:
                batch = [200]
            for i in batch:
                k = 0 if i==200 else i
                units = 400 if i==200 else plan.charge[i]
                require(txs[i][:2]==[i,h] and h<due(k),"timely native acceptance")
                net[0] -= 343
                net[1+slot(k)] += units-343
                fees += 686
                escrow -= units
            if h==125 and not paid:
                net[0] += 400
                escrow -= 400
            require(row[:3]==[h,2*len(batch),net] and sum(net)+fees+escrow==30000000,
                    "ordinary transfer and fee conservation "+str(h))
            require(len(bytes.fromhex(row[3]))==32 and row[3] not in tips.values(),"unique active tip")
            tips[h],balances[h] = row[3],net
        last = height
    require(last==132 and len(tips)==111 and escrow==0 and fees==(98436 if paid else 97750),
            "all height and money boundaries")
    for h,tick in zip(range(117,133),d["prune"]["ticks"],strict=True):
        settled = ["settled",0]
        second = settled if paid else ["reserved",400] if h<125 else ["expired",0]
        require(tick==[h,[settled,second] if h<=125 else [None,None]],"observed Task rows "+str(h))
    return tips,balances,txs,fees


def claim(i,task,units,used,closed,seen,cpu):
    spec = previous.budget(i,task,units,used,False,closed)
    spec['lane'] = 'Repair' if i==200 else 'Storage'
    if i==200 and cpu is not None:
        spec["resource_charge"] = [cpu,96,96,1]
    if seen:
        spec.update(historically_observed_native_gross_debit=units,
                    historically_observed_beneficiary_credit=units)
    return spec


def entire(ledger,plan,pre,repair_id,paid,cpu,seq):
    require(len(ledger["budgets"])==88 and ledger["claim_count"]==ledger["source_count"]==88
            and ledger["sequence"]==seq and not any(ledger[k] for k in ("authorizes_native_payment",
            "current_branch_payment_finality","physical_capacity_verified_by_this_adapter","production_activation")),
            "report limits and totals")
    expected = []
    for i in IDS:
        if i==200:
            spec = claim(i,repair_id,400,[5000000000,96,96,1],True,paid,cpu)
        else:
            size = plan.sizes[i]
            spec = claim(i,pre["prepare"]["tasks"][i],plan.charge[i],[size,80*size,0,0],True,True,None)
        expected.append(spec)
    require(expected==ledger["budgets"],"every individual M12 row")
    sums = [sum(row[k] for row in expected) for k in ("committed_units",
            "historically_observed_native_gross_debit","historically_observed_beneficiary_credit",
            "pending_effects","unallocated_units")]
    require(sums==[85937,85537+400*paid,85537+400*paid,0,0],"settlement totals")
    return sums


def classify(claimed,observed,live,confirmed,refunded):
    """Conservative offline labels. Missing source rows alone establish no outcome."""
    vector = (live or 0,confirmed-observed,observed,refunded)
    difference = claimed-sum(vector)
    require(min(*vector,difference)>=0,"exclusive categories")
    return [*vector,difference]


def trace(arm,d,pre,old,plan):
    paid = arm=="paid"
    state = pre["reopen"]["end"]
    tips,balances,txs,fees = blocks(arm,d,state,plan)
    cpu = pre["repair"]["repair"][8][1]
    original = pre["prepare"]["tasks"][0]
    repair = pre["fund-repair"]["task"][0]
    subject = pre["repair"]["repair"][1]
    retired = copy.deepcopy(old["switch"]["original_retired"])
    retired["shards"][0][-2:] = [0,96]
    require(d["deadline"]["retired"]==retired and
            d["deadline"]["resources"]==["New","Done",cpu,96,96,1],"retire and original CPU")
    require(list(PROFILE)==list(CONTINUE),"observer ordering")
    phases = {}
    for name,(height,seq) in PROFILE.items():
        row = d[name]
        require(row["start"]==state,"previous process "+name)
        received = name in ("receive","reopen")
        if paid and received:
            seq += 1
        first = 615 if height<101 else 0 if height<=125 else None
        second = 400 if height<116 or (not paid and height<125) else 0 if height<=125 else None
        observed = 400 if paid and received else 0
        # Confirmed by native payment lookup or the explicit expiry event with a 400-unit refund.
        confirmed = 400 if paid and height>=116 else 0
        refunded = 400 if not paid and height>=125 else 0
        phases[name] = classify(400,observed,second,confirmed,refunded)
        require(phases[name][-1]==0,"complete branch evidence")
        pair = [[original,height,tips[height],first],[repair,height,tips[height],second]]
        def check(current,n,closed):
            rows = [claim(0,original,615,[4096,327680,0,0],closed,n>=534,None),
                    claim(200,repair,400,[5000000000,96,96,1],closed,bool(observed),cpu if n>=440 else None)]
            digest = current["journal"]
            require(len(bytes.fromhex(digest))==32 and (n==state["sequence"])==(digest==state["journal"])
                    and current==dict(chain=pair,claims=88,sources=88,balances=balances[height],
                                      journal=digest,sequence=n,rows=rows),"journal and cash "+name)
        if name=="deadline":
            check(row["after_resources"],440,False)
            require(row["after_resources"]["journal"]!=row["end"]["journal"],"explicit budget closure")
        check(row["end"],seq,height>=100)
        state = row["end"]
        closing = "New" if name=="deadline" else "Done" if received else None
        require(row["closed"]==([[i,closing] for i in IDS] if closing else []),"close once")
        reads = [23,50,98,99] if name=="active" else [99] if name=="deadline" else []
        for h,receipt in zip(reads,row["reads"],strict=True):
            require(receipt==[7,h,tips[h],78,131278,13,203244,334522,262556,8,7,84661,
                    [4,h,plan.retained.hex(),cases()["packed"]["proof"]["commitment"],2,14,131312]],
                    "cold parent and child at "+str(h))
        selected = []
        if name=="storage-observe":
            selected = list(range(6))
        if received:
            selected = ([200] if paid else [])+(list(range(87)) if name=="receive" else [0])
        receipts = []
        for i in selected:
            status = "New" if name=="storage-observe" or (i==200 and name=="receive") else "Done"
            amount = 400 if i==200 else plan.charge[i]
            first_tip = 132 if i==200 else txs[i][1]
            effect = subject if i==200 else plan.effects[i]
            receipts.append([i,status,txs[i][3],effect,first_tip,tips[first_tip],
                             height,tips[height],amount,amount])
        require(row["payments"]==receipts,"exact observation and payment replay "+name)
        if received:
            require(row["present"]==[False]*88 and row["ledger"]["journal_root"]==state["journal"],
                    "funding rows removed but local journal retained")
            sums = entire(row["ledger"],plan,pre,repair,paid,cpu,seq)
    require(d["receive"]["ledger"]==d["reopen"]["ledger"],"stable final ledger")
    require(phases["choice"]==([0,400,0,0,0] if paid else [400,0,0,0,0])
            and phases["prune"]==([0,400,0,0,0] if paid else [0,0,0,400,0])
            and phases["reopen"]==([0,0,400,0,0] if paid else [0,0,0,400,0]),"decision states")
    print(arm,"committed",sums[0],"observed",sums[1],"fees",fees,"sequence",seq,
          "repair CPU ns",cpu,"sponsor",balances[132][0])
    print("  repair at 116 / 132 before record / final",*[phases[k] for k in ("choice","prune","reopen")])
    return tips,balances


def verify(a):
    ref = original()
    meta = json.loads((a.records/"metadata.json").read_bytes())
    library(a,meta)
    old = previous.prior(a.candidate)
    print("Separate earlier two-generation control")
    previous.audit(old)
    plan = Plan(7,old["fund"]["chain"],cases())
    require(classify(400,0,None,0,0)==[0,0,0,0,400],"no implied refund from an absent row")
    result = {}
    print("Two fresh single-generation histories")
    print("Vectors give live, paid awaiting M12, observed paid, returned, insufficient evidence")
    for arm in BRANCHES:
        pre,d = read(a,meta["runs"][arm],arm,ref)
        previous.branch("repair",pre,old,plan)
        result[arm] = trace(arm,d,pre,old,plan)
    (a1,b1),(a2,b2) = result.values()
    require(all(a1[i]==a2[i] and b1[i]==b2[i] for i in range(22,116))
            and a1[116]!=a2[116] and [y-x for x,y in zip(b1[132],b2[132],strict=True)]==
            [743,-57,0,0,0,0,0],"only the extra sponsor choice diverges")
    print("PASS 44 process starts, 14 cold lineage reads, 175 settled Tasks, one 400-unit refund")
    print("PASS zero live escrow, zero pending physical effects, two durable detailed M12 histories")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records",type=Path,default=HERE/"records")
    for k in ("candidate","common","deps","cut","work","cargo"):
        p.add_argument("--"+k,type=Path)
    verify(p.parse_args())
