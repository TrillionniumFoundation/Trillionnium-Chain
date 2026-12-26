"""Verify every funding observation, repair, version receipt and remaining service interval."""
import argparse
import json
from pathlib import Path

from programs import BASE, HERE, ROOT, driver, require, sha, window
from experiment import BACKENDS, MARKS, POLICIES, provenance
from verify import SIZES, compare_copy, compare_native, counts, prefix, status, strict, valid_id, validate


def reference(b,c):
    folder=BASE/"observations"
    f=folder/f"{b}-{c//5}.jsonl"
    require(sha(f.read_bytes())==json.loads((folder/"metadata.json").read_bytes())["files"][f.name],
            "pinned interruption")
    row=json.loads(f.read_text().splitlines()[c%5])
    validate(row,b,c)
    return row


def case_id(row):
    return tuple(row[k] for k in ["backend","cut","width","start","policy"])


def design():
    for b in BACKENDS:
        for c,n in [(14,3),(16,2),(18,1)]:
            for q in range(1,n+1):
                for start in [4,5]:
                    for policy in POLICIES:
                        yield b,c,q,start,policy


def verify_case(row):
    b,c,q,h,policy=case_id(row)
    require(case_id(row) in set(design()),"case")
    r=reference(b,c)
    require(strict(row["initial"],r["persisted"]) and strict(row["setup"],r["setup"]) and
            row["marker"]==f"observed {c} {MARKS[c-1]}","original contract and exit")
    local=row["local"]
    launch=local["initial"]
    prior=counts(c)
    prior.update(height=h)
    compare_native(launch,prior,r["setup"]["tip"] if h==4 else None)
    require(launch["journal"]==row["initial"]["journal"],"opening journal")
    copied,completed,_=status(c)
    sizes=SIZES[copied:]
    n=len(sizes)
    included=[h+1+i//q for i in range(n)]
    last=max(included)
    final_h=last+6
    require(final_h<16,"constant pre-retarget window")
    tx=local["transactions"]
    require(len(tx)==n and all(len(x)==3 and all(map(valid_id,x)) for x in tx),"task identifiers")
    for k in [0,1]:
        require(len(set(x[k] for x in tx))==n,"distinct tasks and transactions")
    require(all((x[2]==y[2])==(included[i]==included[j])
                for i,x in enumerate(tx) for j,y in enumerate(tx)),"batch identity")
    observed=local["observations"]
    require(len(observed)==7 and len(set(v["tip"] for v in observed))==7 and
            observed[0]["tip"]==tx[-1][2],"tip sequence")
    for index,v in enumerate(observed):
        t=last+index
        items=[[b0,t-b0,2*(t-b0),12,t-b0>=6] for b0 in included]
        require(valid_id(v["tip"]) and strict(v,dict(height=t,clock=1+10*t,tip=v["tip"],
                items=items,ancestry=t,bodies=len(set(included)))),"depth, credit or body count")
    decision=last if policy=="current" else final_h
    ok=decision<=11
    actions=sizes if ok else []
    require(local["dispatch_height"]==decision and local["repair"]==actions and
            local["refusal"]==(None if ok else "NATIVE_CELL_OWNER: BUDGET_NATIVE_EFFECT_WINDOW"),
            "dispatch policy or deadline")
    after=local["dispatch"]["ledger"]
    expected=counts(25,n) if ok else counts(c)
    expected.update(height=decision)
    compare_native(after,expected,observed[decision-last]["tip"])
    if ok:
        events=prefix(c)+"0134"*n+"4"*(4-completed)
        objects=[[1,s if i<copied else 0,s if i>=copied else 0,4096] for i,s in enumerate(SIZES)]
        compare_copy(row["final"],after,events,objects,sizes)
    else:
        require(strict(row["initial"],row["final"]) and after["journal"]==launch["journal"],
                "late request mutated custody or ledger")

    def result(step):
        if ok:
            return dict(read=651,replay=step,receipt=r["offline"]["outcome"]["receipt"])
        return dict(read=0,error="NATIVE_CELL_OWNER: cell: chunk digest")
    require(strict(local["dispatch"],dict(result=result("Pending"),service=ok,ledger=after)),
            "initial outcome")
    offline=dict(after,height=final_h,tip=observed[-1]["tip"])
    require(strict(row["again"],dict(observation=observed[-1],read=dict(result=result("Done"),
            ledger=offline,service=ok and final_h<12))),"currentness after restart")
    return ok


def check(folder):
    m=json.loads((folder/"metadata.json").read_bytes())
    parent=json.loads((BASE/"observations/metadata.json").read_bytes())
    config=(ROOT/"config/pon/devnet-v1.json").read_bytes()
    dev=json.loads(config)
    require(m["development"]==sha(config) and dev["not_mainnet"] and
            dev["initial_target_hex"]=="7"+"f"*63 and dev["retarget_interval"]==16 and
            dev["confirmation_depth"]==dev["confirmation_work_multiplier"]==6,
            "development profile")
    require(m["schema"]==1 and m["production"] is False and m["parent"]==parent["provenance"]==provenance()
            and m["schedule"]==sha(window()) and m["driver"]==sha(driver()),"pinned programs")
    require(m["scripts"]=={n:sha((HERE/n).read_bytes()) for n in ("programs.py","experiment.py","confirmation.rs")},
            "sources")
    require(set(m["binaries"])=={"control","instrumented","confirmation"} and
            all(map(valid_id,m["binaries"].values())) and len(set(m["binaries"].values()))==3,"binaries")
    libs=m["libraries"]
    require(set(libs)=={"control","instrumented"},"library pair")
    for group,v in libs.items():
        prior=parent["metadata"][group]
        require(set(prior)==set(v),"dependencies")
        for k in prior:
            require(all(v[k][x]==prior[k][x] for x in ("profile","features")) and valid_id(v[k]["sha256"]),k)
            require((libs["control"][k]!=libs["instrumented"][k])==(k=="trnm_pon_node"),"observer scope")
    files={f"{b}-{i}.jsonl" for b in BACKENDS for i in range(6)}
    require(files==set(m["files"])=={f.name for f in folder.glob("*.jsonl")},"case files")
    seen={}
    for f in sorted(files):
        p=folder/f
        require(sha(p.read_bytes())==m["files"][f],f)
        rows=p.read_text().splitlines()
        require(len(rows)==4,"case count")
        for line in rows:
            r=json.loads(line)
            key=case_id(r)
            require(key not in seen and f.startswith(key[0]+"-"),"duplicate or backend")
            verify_case(r)
            seen[key]=r
    require(set(seen)==set(design()),"design")
    for (b,c,q,h,mode),r in seen.items():
        if mode=="confirmed":
            before=seen[b,c,q,h,"current"]
            require(all(strict(before["local"][k],r["local"][k])
                        for k in ["initial","transactions","observations"]),"mismatched ledger histories")
            require(before["again"]["read"]["service"]==r["again"]["read"]["service"],
                    "service at full confirmation")
    out={}
    for mode in POLICIES:
        group=[r for r in seen.values() if r["policy"]==mode]
        local=[r["local"] for r in group]
        batches=[x for r in group for x in r["local"]["observations"]+[r["again"]["observation"]]]
        out[mode]=dict(cases=len(group),tasks=sum(len(r["transactions"]) for r in local),
                       confirmation_batches=len(batches),observed_transactions=sum(len(v["items"]) for v in batches),
                       ancestry_steps=sum(v["ancestry"] for v in batches),body_checks=sum(v["bodies"] for v in batches),
                       completed=sum(r["dispatch"]["service"] for r in local),
                       repair_bytes=sum(sum(r["repair"]) for r in local),
                       late=sum(r["refusal"] is not None for r in local),
                       read_after_confirmation=sum(r["again"]["read"]["result"]["read"]>0 for r in group),
                       service_after_confirmation=sum(r["again"]["read"]["service"] for r in group))
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path,nargs="?",default=HERE/"observations")
    print(json.dumps(check(p.parse_args().folder),indent=2))
