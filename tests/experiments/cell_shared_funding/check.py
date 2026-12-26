"""Reconstruct manifest sharing, funding, protection, retirement and service horizons."""
import argparse
import json
from pathlib import Path

from native import HERE, PARENT, driver, require, sha
from replay import BACKENDS
from run import provenance
from verify import NORMAL, SIZES, strict, valid_id, validate


def original(b):
    folder=PARENT/"observations"
    p=folder/f"{b}-0.jsonl"
    require(sha(p.read_bytes())==json.loads((folder/"metadata.json").read_bytes())["files"][p.name],
            "original series")
    row=json.loads(p.read_text().splitlines()[0])
    validate(row,b,0)
    return row


def changed(mask):
    return {size for i,size in enumerate([200,217,234]) if mask & (1<<i)}


def affected(mask):
    return set(SIZES) if mask & 1 else changed(mask)


def validate_shared(r,b,m):
    base=original(b)
    require(set(r)=={"backend","mask","setup","direct","update","old_expiry","objects_due",
                     "final","closed"} and strict(r["mask"],m) and r["backend"]==b,"case")
    require(strict(r["setup"],base["setup"]) and strict(r["direct"],base["direct"]),"parent")
    u,o,g,f,z=[r[k] for k in ("update","old_expiry","objects_due","final","closed")]
    require(strict(u["before"],dict(r["direct"]["after"],objects=3,versions=1,expired=0,
                                    retired_bytes=0,service=True)),"entry")
    d=u["details"]
    require(d["read"]==1302 and o["read"]==1953 and g["read"]==651,"complete read totals")
    require(d["old_receipt"]==base["offline"]["outcome"]["receipt"] and
            valid_id(d["new_receipt"]) and d["old_receipt"]!=d["new_receipt"] and
            valid_id(d["root"]) and r["setup"]["commitment"]!=d["root"],"binding")
    sizes=affected(m)
    n=len(sizes)
    rows=d["members"]
    require(sorted(row[0] for row in rows)==sorted(SIZES) and
            [row[1] for row in rows]==sorted(set(row[1] for row in rows)),"canonical order")
    for size,manifest,payload,shared in rows:
        index=(size-200)//17
        byte=17+index+40*((m>>index)&1)
        require(valid_id(manifest) and payload==sha(bytes([byte])*size) and
                shared is (size not in sizes),"payload and context")
    require(d["status"]==["New" if x[0] in sizes else "Done" for x in rows],"reused effects")
    require(g["retired"]==[s for s in SIZES if s in sizes] and
            g["protected"]==[s for s in SIZES if s not in sizes],"references")
    extra=[x[0] for x in rows if x[0] in sizes]
    total=3+n
    events=NORMAL+"01"*(1+n)+"3"*(1+n)+"4"*(1+n)
    start=d["after"]
    ledger=start["journal"]
    require(valid_id(ledger),"ledger")
    require(strict(start,o["before"]) and strict(o["after"],g["before"]) and
            strict(g["after"],f["before"]) and strict(f["after"],z["before"]) and
            strict(z["before"],z["after"]),"process continuity")

    def state(v,height,generation,expired,retired,used,service):
        expect=dict(active=6-generation,budgets=5+n,byte_blocks=26691+15*sum(sizes),
                    catalog=generation,claims=5+n,copied=651+sum(sizes),expired=expired,height=height,
                    incomplete=0,journal=ledger,money=1400+200*n,objects=total,pending=0,
                    repair_limit=0,repaired=0,retired_bytes=4096*retired,sequence=len(events),
                    service=service,slots=4096*used,storage=1953+sum(sizes),tip=v["tip"],versions=2)
        require(valid_id(v["tip"]) and strict(v,expect),("budget and occupancy",height,generation))

    state(start,5+n,4,0,0,total,True)
    state(o["due"],12,4,1,0,total,False)
    state(o["after"],12,5,0,n,total,True)
    state(g["due"],16,5,1,n,total,False)
    state(g["after"],16,5,1,0,3,False)
    state(f["unlinked"],16,6,0,3,3,False)
    state(f["after"],16,6,0,0,0,False)
    require(o["due"]["tip"]==o["after"]["tip"] and
            g["due"]["tip"]==g["after"]["tip"]==f["unlinked"]["tip"]==f["after"]["tip"],
            "stable tip within phases")

    for j,part in enumerate([u,o,g,f,z]):
        physical=[]
        for i,size in enumerate(SIZES+extra):
            retired=j>=3 or (j==2 and i<3 and size in sizes)
            physical.append([2 if retired else 1,size,0,4096])
        roots=0 if j==0 else 1 if j<3 else 2
        snapshot=dict(events=events,journal=ledger,catalog=[0,1,0,1]+[2]*roots,
                      duties=[1]*(2-roots)+[2]*roots,physical=physical)
        require(strict(part["snapshot"],snapshot),("independent counter",j))
    return d


def check(folder):
    meta=json.loads((folder/"metadata.json").read_bytes())
    baseline=json.loads((PARENT/"observations/metadata.json").read_bytes())
    require(meta["parent"]==baseline["provenance"]==provenance() and
            meta["driver"]==sha(driver()) and meta["production"] is False and meta["schema"]==1,
            "source identities")
    require(meta["scripts"]=={n:sha((HERE/n).read_bytes()) for n in ["native.py","renew.rs","replay.py"]},
            "scripts")
    require(set(meta["binaries"])=={"control","renew"} and len(set(meta["binaries"].values()))==2 and
            all(map(valid_id,meta["binaries"].values())),"programs")
    prior=baseline["metadata"]["control"]
    require(set(meta["libraries"])==set(prior),"library names")
    for k,v in meta["libraries"].items():
        require(all(v[x]==prior[k][x] for x in ("features","profile")) and valid_id(v["sha256"]),k)
    paths={f"{b}-{i}.jsonl" for b in BACKENDS for i in range(3)}
    require(paths==set(meta["files"])=={f.name for f in folder.glob("*.jsonl")},"files")
    records={}
    for b in BACKENDS:
        for i in range(3):
            p=folder/f"{b}-{i}.jsonl"
            require(sha(p.read_bytes())==meta["files"][p.name],p.name)
            lines=p.read_text().splitlines()
            require(len(lines)==min(3,8-3*i),"records")
            for j,line in enumerate(lines):
                m=3*i+j
                records[b,m]=validate_shared(json.loads(line),b,m)
    for b in BACKENDS:
        for k in ["root","new_receipt"]:
            require(len({records[b,m][k] for m in range(8)})==8,k)
        old={s:identity for s,identity,_,_ in records[b,0]["members"]}
        for m in range(8):
            for s,identity,_,shared in records[b,m]["members"]:
                require(shared==(old[s]==identity),"manifest sharing")
    for m in range(8):
        require(all(records[BACKENDS[0],m][k]==records[BACKENDS[1],m][k]
                    for k in ["root","members","status","new_receipt"]),"backend equivalence")
    stats=[d["after"] for d in records.values()]
    return dict(cases=len(stats),member_reuse=sum(6-x["objects"] for x in stats),
                new_members=sum(x["objects"]-3 for x in stats),
                changed_file_bytes=2*sum(sum(changed(m)) for m in range(8)),
                second_version_copies=sum(x["copied"]-651 for x in stats),
                second_version_tasks=sum(x["claims"]-4 for x in stats),
                second_version_holds=sum(x["money"]-1000 for x in stats),
                protected_after_expiry=sum(6-x["objects"] for x in stats),final_occupied=0,
                versions_read=7*len(stats),payments=0,production=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path,nargs="?",default=HERE/"observations")
    print(json.dumps(check(p.parse_args().folder),indent=2))
