"""Compare one consecutive preview with nine control copies on the same stopped live states."""
import argparse
import base64
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import zlib

HERE=Path(__file__).resolve().parent
PRIOR=Path(os.environ.get("CELL_PIN",HERE.parent/"cell_v10b_intent_pin"))
sys.path.insert(0,str(PRIOR))
import pin
import check_pin as prior
from pin import (base,sha,short,measure,require,copy_stopped,ROSTERS,V,catalog)

def inputs(v):
    files=pin.inputs(v)
    owner=files["owner.rs"].decode()
    require(owner.count("fn main()")==1,"previous observer")
    files["owner.rs"]=(owner[:owner.index("fn main()")]+'include!("cursor.rs");\n').encode()
    files["cursor.rs"]=(HERE/"cursor.rs").read_bytes()
    return files


def own_io():
    d=dict(line.split(": ") for line in Path("/proc/self/io").read_text().splitlines())
    return [int(d[k]) for k in ("rchar","wchar","syscr","syscw")]


def copy_one(source,dest):
    io=own_io()
    cpu=time.process_time_ns()
    stamp=time.monotonic_ns()
    totals,files=copy_stopped(source,dest)
    wall=(time.monotonic_ns()-stamp)//1000
    cpu=(time.process_time_ns()-cpu)//1000
    delta=[b-a for a,b in zip(io,own_io())]
    (dest/"isolated-preview").write_bytes(b"")
    return [wall,cpu,totals,delta,files["catalog-8.pin"]]


def run(a):
    a.work.mkdir(mode=0o700)
    a.out.mkdir(mode=0o700)
    v=a.candidate.resolve()
    reference=argparse.Namespace(records=PRIOR/"records",candidate=v,work=None,cargo=None,deps=None)
    data,expected,_,_=prior.unpack(reference)
    proof=dict(driver=sha(Path(__file__).read_bytes()),revision=V,source=sha((reference.records/"metadata.json").read_bytes()),
        candidate=catalog.provenance(v),rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
        trace={},copies={})
    generated=inputs(v)
    initial=base.inputs
    base.inputs=lambda v,role:generated
    try:
        base.build(a,"read",proof)
    finally:
        base.inputs=initial
    current=a.work/"live"
    proof["origin"]=copy_stopped(a.source,current)
    require(proof["origin"][1]==data["source_files"][1],"paired producer checkpoint")
    (current/"scratch").mkdir(mode=0o700)
    binary=(a.work/"read/test").resolve()
    observed={}
    def child(key,root,cmd,body=b""):
        require(not any((root/name).exists() for name in ROSTERS),"no application Task identifiers")
        before=resource.getrusage(resource.RUSAGE_CHILDREN)
        start=time.monotonic_ns()
        p=subprocess.run([binary,*cmd],input=body,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=root)
        wall=(time.monotonic_ns()-start)//1000
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        if p.returncode:
            print(p.stderr.decode(),file=sys.stderr)
            p.check_returncode()
        cpu=[round((getattr(after,k)-getattr(before,k))*1e6) for k in ("ru_utime","ru_stime")]
        row=json.loads(p.stdout)
        counts=json.loads(p.stderr)
        proof["trace"][key]=[wall,cpu,p.returncode,sha(short(row).encode()),counts,
                             [len(body),len(p.stdout),len(p.stderr)],measure(root)]
        observed[key]=row
        (a.work/(key+".out")).write_bytes(p.stdout)
        (a.work/"progress.json").write_text(short(proof)+"\n")
        print(key,wall,counts[:2],flush=True)
        return row

    for stage in ("recover","advance-closed"):
        require(child(stage,current,[stage])==expected[stage],"same development origin")
    batch=a.work/"batch"
    proof["copies"]["batch"]=copy_one(current,batch)
    operations=child("batch",batch,["batch"])
    require(len(operations)==9,"complete plan")
    plan_bytes=short(operations).encode()
    seal=child("approve",current,["approve"],plan_bytes)
    require((current/"approved.json").read_bytes()==plan_bytes,"exact local plan")
    proofs=[]
    for i in range(9):
        prefix=f"{i}."
        fixture=a.work/("control-"+str(i))
        proof["copies"][str(i)]=copy_one(current,fixture)
        control=child(prefix+"single",fixture,["one",str(i)])
        require(control==operations[i]==expected[prefix+"preview"],"paired one-step owner response")
        for step in ("await","apply","match","confirm"):
            result=child(prefix+step,current,["step"])
            require(result==expected[prefix+step],"exact live operation "+prefix+step)
            require((current/"approved.json").read_bytes()==plan_bytes,"approval stable")
        for role in ("intent","matched","done"):
            require((current/f"{role}-{i}.json").read_bytes()==short(control).encode(),"individual marker")
        proofs.append([len(short(control).encode()),sha(short(control).encode())])
    require(child("repeat",current,["step"])==expected["8.again"],"terminal read only")
    require(child("verify",current,["verify"])==expected["verify"],"terminal joint readback")
    proof["markers"]=proofs
    # All other observed responses already have canonical public equivalents.
    block=base64.b64encode(zlib.compress(short([operations,seal]).encode(),9))+b"\n"
    proof["packet"]=[len(block),sha(block)]
    (a.out/"approval.txt").write_bytes(block)
    (a.out/"metadata.json").write_text(short(proof)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("candidate","deps","source","work","out","cargo"):
        p.add_argument("--"+n,type=Path,required=n!="cargo")
    run(p.parse_args())
