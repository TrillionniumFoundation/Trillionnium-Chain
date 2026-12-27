"""Reconstruct each authorized transition and account for the two preview strategies."""
import argparse
import base64
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import zlib

from serial import HERE,PRIOR,V,prior,sha,short,require,inputs


def digest(value):
    return sha(short(value).encode())


def receipts(a):
    control=argparse.Namespace(records=PRIOR/"records",candidate=a.candidate,deps=None,cargo=None,work=None)
    with redirect_stdout(io.StringIO()):
        prior.verify(control)
        previous,known,_,_=prior.unpack(control)
    m=json.loads((a.records/"metadata.json").read_bytes())
    require(m["revision"]==V and m["source"]==sha((control.records/"metadata.json").read_bytes())
            and m["rustc"].startswith("rustc 1.95.0 ") and m["candidate"]==previous["candidate"]
            and m["driver"]==sha((HERE/"serial.py").read_bytes()) and
            m["read"]["inputs"]["cursor.rs"]==sha((HERE/"cursor.rs").read_bytes())
            and m["origin"][1]==previous["source_files"][1] and set(m["rlibs"])==set(previous["rlibs"]),
            "paired origin and code")
    if a.candidate:
        require(m["read"]["inputs"]=={k:sha(v) for k,v in inputs(a.candidate).items()},
                "candidate and probe")
    if a.deps:
        require(m["rlibs"]=={k:sha(p.read_bytes()) for k,p in
                prior.history.prev.artifacts(a.deps.resolve(),a.cargo).items()},"normal native libraries")
    raw=(a.records/"approval.txt").read_bytes()
    require([len(raw),sha(raw)]==m["packet"],"sealed proposal")
    plan,seal=json.loads(zlib.decompress(base64.b64decode(raw)))
    require(plan==[known[f"{i}.preview"] for i in range(9)],"every predicted next state and native return")
    body=short(plan).encode()
    require(seal==[9,len(body),plan[0]["before"],plan[8]["after"],plan[0]["scope"]],
            "checked plan size, scope and terminal projection")
    require(m["markers"]==[[len(short(v).encode()),digest(v)] for v in plan],"per-operation intent files")
    rows={k:known[k] for k in ("recover","advance-closed","verify")}
    rows.update(batch=plan,approve=seal,repeat=known["8.again"])
    for i,item in enumerate(plan):
        rows[f"{i}.single"]=item
        if i:
            require(plan[i-1]["after"]==item["before"],"unbroken authorization sequence")
        for phase in ("await","apply","match","confirm"):
            k=f"{i}.{phase}"
            rows[k]=known[k]
        require(rows[f"{i}.await"][0]=="await-owner" and
                rows[f"{i}.apply"][3:5]==[item["before"],item["after"]]
                and rows[f"{i}.match"][0]=="matched" and
                rows[f"{i}.confirm"][0]=="checkpointed","separate process stages")
    require(set(m["trace"])==set(rows) and len(rows)==51,"complete raw trace")
    for k,r in rows.items():
        wall,cpu,status,h,counts,wire,size=m["trace"][k]
        require(wall>0 and min(cpu)>=0 and len(cpu)==2 and min(size)>0 and status==0 and digest(r)==h,
                "native response "+k)
        require(len(counts)==4 and min(counts)>0 and wire[0]==(len(body) if k=="approve" else 0)
                and wire[1]==len(short(r).encode())+1 and wire[2]==len(short(counts).encode())+1,
                "process byte counts "+k)
    require(set(m["copies"])=={"batch"}|{str(i) for i in range(9)},"one copy and nine paired controls")
    for key,(wall,cpu,size,counts,pin) in m["copies"].items():
        i=0 if key=="batch" else int(key)
        require(wall>0 and cpu>=0 and min(size)>0 and len(counts)==4 and min(counts)>0 and
                pin==[44,sha(bytes.fromhex(plan[i]["before"][0]))],"closed copy and old pinned state")
    require(m["copies"]["batch"][2]==m["copies"]["0"][2],"same starting physical size")
    if a.work:
        exe=a.work/"read"
        require(sha((exe/"test").read_bytes())==m["read"]["binary"] and all(
                Path(k).name==k and sha((exe/k).read_bytes())==p for k,p in m["read"]["inputs"].items()),
                "binary and assembled source")
        for k,r in rows.items():
            b=(a.work/(k+".out")).read_bytes()
            require(json.loads(b)==r and len(b)==m["trace"][k][5][1],"recorded wire "+k)
        live=a.work/"live"
        require((live/"approved.json").read_bytes()==body and
                (live/"catalog-8.pin").read_bytes()==bytes.fromhex(plan[-1]["after"][0]),"terminal exact pin")
        for i,item in enumerate(plan):
            for role in ("intent","matched","done"):
                require((live/f"{role}-{i}.json").read_bytes()==short(item).encode(),"exact live marker")
        for k in m["copies"]:
            d=a.work/("batch" if k=="batch" else "control-"+k)
            require(not (d/"approved.json").exists() and (d/"isolated-preview").is_file() and
                    sha((d/"catalog-8.pin").read_bytes())==m["copies"][k][4][1],"isolated preview")
    return m,rows


def totals(m,names,copies=()):
    runs=[m["trace"][k] for k in names]
    prep=[m["copies"][k] for k in copies]
    process=[sum(x[4][i] for x in runs) for i in range(4)]
    controller=[sum(x[3][i] for x in prep) for i in range(4)]
    return dict(children=len(runs),wall_us=sum(r[0] for r in runs)+sum(x[0] for x in prep),
                cpu_us=sum(sum(r[1]) for r in runs)+sum(x[1] for x in prep),
                copies=len(prep),logical_copy_bytes=sum(x[2][1] for x in prep),
                allocated_copy_bytes=sum(x[2][2] for x in prep),
                copy_us=sum(x[0] for x in prep),copy_cpu_us=sum(x[1] for x in prep),
                process_io=process,controller_copy_io=controller,
                combined_io=[x+y for x,y in zip(process,controller)],
                pipes=[sum(x[5][i] for x in runs) for i in range(3)])


def verify(a):
    m,r=receipts(a)
    old=[f"{i}.single" for i in range(9)]
    old_copies=list(map(str,range(9)))
    new=["batch","approve"]
    operations=[f"{i}.{phase}" for i in range(9) for phase in ("await","apply","match","confirm")]
    common=["recover","advance-closed"]+operations+["repeat","verify"]
    print("PASS full nine-step plan, nine independent controls, 36 serialized steps, one terminal replay")
    print("headers and proposal",m["trace"]["approve"][5][0],"marker bytes",3*sum(x[0] for x in m["markers"]))
    for label,phase,clones in (("nine separate",old,old_copies),("one preflight",["batch"],["batch"]),
                               ("plan approval",["approve"],[]),("combined",new,["batch"]),
                               ("same live steps",operations,[]),("matched subtotal, separate",common+old,old_copies),
                               ("matched subtotal, combined",common+new,["batch"])):
        print(label,short(totals(m,phase,clones)))
    print("PASS terminal payments, generation and inventory reproduced from prior verified native readback")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","deps","cargo","work"):
        p.add_argument("--"+name,type=Path)
    p.add_argument("--records",type=Path,default=HERE/"records")
    verify(p.parse_args())
