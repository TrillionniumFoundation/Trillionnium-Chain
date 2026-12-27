"""Verify the exact public responses, physical slots, cache and original native loads."""
import argparse
import json
from itertools import combinations
from pathlib import Path
import statistics
import sys
import striped as s
from striped import BASE, HERE, sha, file_sha, require, compact
import site_files as site

sys.path.insert(0,str(BASE))
import check_replica as prior


def expected():
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as parent:
        inventory=json.loads((BASE/"owner.json").read_bytes())["inventory"]
        for i in range(3):
            names=site.items(i)
            blob={n:(BASE/"objects"/(n+".txt")).read_bytes().decode("ascii")for n in names}
            out=site.put(i,blob,inventory,parent)
            for mode in range(3):
                requested=names if mode==2 else [names[mode]]
                reply=site.read(i,out,requested,inventory)
                path=Path(parent)/f"response-{i}-{mode}.json"
                path.write_bytes(compact(reply))
        data,reports=s.gather(Path(parent),inventory)
    return reports,inventory


def storage(count):
    return [count*(33874+13*(275+64)),count*13,count*13]


def check_document(path,reverse,build,origin,reports):
    doc=json.loads(path.read_bytes())
    require(path.read_bytes()==compact(doc) and set(doc)=={"build","reverse","owner","responses","cases"},
            "canonical receipt")
    require(doc["build"]==build and doc["reverse"] is reverse and doc["responses"]==reports and
            doc["owner"]==file_sha(BASE/"owner.json"),"same input objects and executable")
    routes=["".join(row)for row in combinations("012345",4)]
    counts={2:0,3:0}
    timed=[]
    waits=0
    for goal,(chosen,steps) in zip(routes,doc["cases"],strict=True):
        require(goal==chosen,"all combinations once")
        groups=[[int(n) for n in goal if int(n)//2==site]for site in range(3)]
        groups=[row for row in groups if row]
        counts[len(groups)]+=1
        if reverse:
            groups.reverse()
        require(len(steps)==2*len(groups),"strict handoff")
        held=[]
        def action(step,name,slots,record):
            actual,digits,ns,row=step
            require(name==actual and digits=="".join(map(str,slots)) and row==record,"native receipt")
            require(type(ns) is int and ns>0,"observer clock")
        for index,group in enumerate(groups):
            before=storage(len(held))
            held=sorted(held+group)
            after=storage(len(held))
            action(steps[2*index],"ingest",group,dict(before=before,after=after,
                   incoming=[[q,33874] for q in group]))
            want=dict(available=[13*int(j in held) for j in range(6)],held=after,chosen=held,lineage=None)
            if len(held)==4:
                want.update(lineage=origin["source_load"][-1],receiver=[84661,8,7],
                            codec=[131278,26,13,135496,334522,262556])
                timed.append(steps[2*index+1][2])
            else:
                waits+=1
            action(steps[2*index+1],"restore",held,want)
    require(counts=={2:3,3:12} and waits==27 and len(timed)==15,"availability matrix")
    return [min(timed),statistics.median(timed),max(timed)]


def check(directory):
    args=argparse.Namespace(origin=BASE/"origin.json",destination=BASE/"destination.json",
                            received=BASE/"objects",observed=BASE/"observed.json",work=None,sender=None)
    prior.audit(args)
    reports,inv=expected()
    origin=json.loads(args.origin.read_bytes())
    reference=json.loads(args.destination.read_bytes())
    build=json.loads((directory/"ascending.json").read_bytes())["build"]
    require(build["receiver"]==s.V and build["compiler"].startswith("rustc 1.95.0 ") and
            build["driver"]==file_sha(BASE/"receiver.rs") and build["sources"]=={
                **reference["sources"],"version_content.rs":"34a0af3447bf09a13f61e734127c266addaf1a621993371521bc4a52c4fa04bd"},
            "V10b source identity")
    require(set(build)=={"receiver","compiler","driver","sources","binary","library","cargo"} and
            len(build["library"])==3 and all(sum(k.startswith("lib"+n+"-")for k in build["library"])==1
            for n in s.NAMES),"link set")
    require(all(len(h)==64 and bytes.fromhex(h) for h in
            [build["binary"],build["cargo"],*build["library"].values()]),"build references")
    times=[]
    for name in ("ascending","descending"):
        times.append(check_document(directory/(name+".json"),name=="descending",build,origin,reports))
    fixed=[sum(inv[k][i] for k in ("parent","packed","plan-7.crp1"))for i in [0,2,4]]
    rows=[]
    for slots in combinations(range(6),4):
        payload=[sum(inv["s"+str(k)][i]for k in slots)for i in [0,2,4]]
        envelope=sum(v[2]for v in reports if v[1]=="".join(str(k)for k in slots if k//2==v[0]))
        rows.append(["".join(map(str,slots)),len(set(k//2 for k in slots)),*payload,envelope])
    require(all(r[2]==135496 and r[-1]>r[-2]for r in rows),"payload")
    return dict(control_files=fixed,owner_bytes=(BASE/"owner.json").stat().st_size,
                restore_ns=times,choices=rows,complete=30,deferred=54,
                public_network=False,independent_custodians=False,production=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records",type=Path,default=HERE)
    a=p.parse_args()
    result=check(a.records)
    print(json.dumps(result,sort_keys=True))
