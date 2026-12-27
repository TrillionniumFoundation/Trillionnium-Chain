"""Public fixture reconstruction and bounded stage sessions with no operator-supplied index."""
import argparse
import base64
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time
import zlib

HERE=Path(__file__).resolve().parent
PREV=Path(os.environ.get("CELL_SERIAL",HERE.parent/"cell_v10b_serial_plan"))
sys.path.insert(0,str(PREV))
import serial
import check_serial
from serial import base,sha,short,measure,require,V,catalog,copy_stopped,ROSTERS
from run_active import PRODUCE
CONTROL="8faa79bcaf77566ebcc6398f046c3d144d954c3e43a494861221c5a3a47fcd12"


def protocol():
    raw=(HERE/"protocol.json").read_bytes()
    require(sha(raw)==CONTROL,"predeclared boundaries")
    return json.loads(raw)


def inputs(v):
    files=serial.inputs(v)
    owner=files["owner.rs"].decode()
    k=owner.index("fn pin_main(")
    stream=owner[k:]
    stream=serial.pin.once(stream,'fn pin_main(stage:', 'fn pin_main(n:&mut Node,j:&Journal,stage:')
    stream=serial.pin.once(stream,'    let mut n = chain("six")?;\n    let j = open_budget(&n)?;\n','')
    stream=stream.replace("scope(&n, &j,","scope(n, j,").replace("perform(&mut n, &j,","perform(n, j,")
    files["owner.rs"]=(owner[:k]+stream).encode()
    control=files["cursor.rs"].decode()
    first=control.index('fn advance_one()')
    last=control.index("fn entry()")
    session=control[first:last].replace('fn advance_one()','fn advance_one(n:&mut Node,j:&Journal)')
    session=session.replace('pin_main("','pin_main(n,j,"')
    result=control[:first]+session+'include!("session.rs");\n'+control[control.index('fn counters()'):]
    files["cursor.rs"]=result.encode()
    files["session.rs"]=(HERE/"session.rs").read_bytes()
    return files


def execute(a):
    spec=protocol()
    a.work.mkdir(mode=0o700)
    a.out.mkdir(mode=0o700)
    v=a.candidate.resolve()
    ref=argparse.Namespace(records=PREV/"records",candidate=v,deps=None,work=None,cargo=None)
    previous,rows=check_serial.receipts(ref)
    active=serial.pin.ACTIVE
    source=json.loads((active/"records/metadata.json").read_bytes())
    m=dict(revision=V,protocol=CONTROL,candidate=catalog.provenance(v),
           script=sha(Path(__file__).read_bytes()),rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
           prior=sha((ref.records/"metadata.json").read_bytes()),trace={},copies={})
    generated=inputs(v)
    saved=base.inputs
    base.inputs=lambda root,role:generated
    try:
        base.build(a,"probe",m)
    finally:
        base.inputs=saved
    binary=(a.work/"probe/test").resolve()

    def call(name,root,cmd,body=b""):
        start_usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        start=time.monotonic_ns()
        p=subprocess.run([binary,*cmd],input=body,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=root)
        wall=(time.monotonic_ns()-start)//1000
        end_usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu=[round((getattr(end_usage,k)-getattr(start_usage,k))*1e6) for k in ("ru_utime","ru_stime")]
        if p.returncode:
            print(p.stderr.decode(),file=sys.stderr)
            p.check_returncode()
        data=[json.loads(t) for t in p.stdout.splitlines()]
        counts=None if name=="gap" else json.loads(p.stderr)
        m["trace"][name]=[wall,cpu,p.returncode,sha(p.stdout),counts,[len(body),len(p.stdout),len(p.stderr)],measure(root)]
        (a.work/(name+".out")).write_bytes(p.stdout)
        (a.work/"progress.json").write_text(short(m)+"\n")
        print(name,wall,counts[:2] if counts else "voluntary exit",flush=True)
        return data

    producer=a.work/"source"
    producer.mkdir(mode=0o700)
    catalog.fixture(producer)
    for name in PRODUCE:
        if name=="old":
            (producer/"seeds").rename(a.work/"unused-seeds")
        scratch=producer/"scratch"
        if scratch.exists():
            require(not scratch.is_symlink(),"isolated scratch")
            shutil.rmtree(scratch)
        scratch.mkdir(mode=0o700)
        (item,)=call(name,producer,[name])
        require(sha(short(item).encode())==source["trace"][name][3],"fresh public producer "+name)
    origin=a.work/"origin"
    m["origin"]=copy_stopped(producer,origin)
    (origin/"scratch").mkdir(mode=0o700)
    for step in ("recover","advance-closed"):
        require(call(step,origin,[step])==[rows[step]],"same joint snapshot")
    shadow=a.work/"shadow"
    m["preview"]=serial.copy_one(origin,shadow)
    (plan,)=call("batch",shadow,["batch"])
    require(plan==rows["batch"],"same approved operation sequence")
    plan_bytes=short(plan).encode()
    expected=[rows[f"{i}.{step}"] for i in range(9) for step in spec["order"]]
    marks=None
    for mode in spec["schedule_order"]:
        current=a.work/mode
        m["copies"][mode]=copy_stopped(origin,current)
        (current/"scratch").mkdir(mode=0o700)
        require(not any((current/f).exists() for f in ROSTERS),"no application task inputs")
        require(call(mode+".approve",current,["approve"],plan_bytes)==[rows["approve"]],"same sealed proposal")
        position=0
        observed=[]
        for i,count in enumerate(spec["schedules"][mode]):
            result=call(mode+"."+str(i),current,["session",str(count)])
            require(len(result)==count*2 and result[::2]==expected[position:position+count],
                    "same native transitions")
            position+=count
            observed.extend(result[1::2])
            require((current/"approved.json").read_bytes()==plan_bytes,"unchanged authorization")
            for mark in range(position//4):
                require((current/f"done-{mark}.json").read_bytes()==short(plan[mark]).encode(),"completed prefix")
        require(position==36,"all transitions")
        if marks is None:
            marks=observed
        require(observed==marks,"same durable marker sequence")
        require(call(mode+".repeat",current,["session","1"])==[rows["repeat"],marks[-1]],"terminal no-op")
        require(call(mode+".verify",current,["verify"])==[rows["verify"]],"complete joint read")
    packed=base64.b64encode(zlib.compress(short(marks).encode(),9))+b"\n"
    m["markers"]=[len(packed),sha(packed)]
    (a.out/"boundaries.txt").write_bytes(packed)
    (a.out/"metadata.json").write_text(short(m)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("candidate","deps","cargo","out","work"):
        p.add_argument("--"+k,type=Path,required=k!="cargo")
    execute(p.parse_args())
