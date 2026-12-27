"""Independent boundary reconstruction and session-cost accounting for the public sample."""
import argparse
import base64
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import zlib

import session
from session import (PREV,HERE,CONTROL,sha,short,require,inputs,V,serial,check_serial,ROSTERS)


def inputs_and_rows(a):
    manifest=(HERE/"public_inputs.json").read_bytes()
    require(sha(manifest)=="d44e5d7fa686f31f4dd789dc7cceb6deb184db82d1c49db024d2c4869cd65bae","public inventory")
    earlier=argparse.Namespace(records=PREV/"records",candidate=a.candidate,deps=None,work=None,cargo=None)
    previous,rows=check_serial.receipts(earlier)
    active=argparse.Namespace(records=serial.pin.ACTIVE/"records",candidate=a.candidate,deps=None,work=None,cargo=None)
    with redirect_stdout(io.StringIO()):
        producer,_,origin=serial.pin.history.unpack(active)
    m=json.loads((a.records/"metadata.json").read_bytes())
    spec=session.protocol()
    require(spec["candidate"]==V==m["revision"] and CONTROL==m["protocol"] and
            m["prior"]==sha((earlier.records/"metadata.json").read_bytes()) and
            m["script"]==sha((HERE/"session.py").read_bytes()) and
            m["probe"]["inputs"]["session.rs"]==sha((HERE/"session.rs").read_bytes()) and
            m["candidate"]==previous["candidate"] and m["rustc"].startswith("rustc 1.95.0 ")
            and set(m["rlibs"])==set(previous["rlibs"]),"source and declared conditions")
    if a.candidate:
        require(m["probe"]["inputs"]=={n:sha(b) for n,b in inputs(a.candidate).items()},"reassembled observer")
    if a.deps:
        require(m["rlibs"]=={k:sha(p.read_bytes()) for k,p in
                serial.pin.history.prev.artifacts(a.deps.resolve(),a.cargo).items()},"ordinary candidate libraries")
    if a.work:
        work=a.work/"probe"
        require(sha((work/"test").read_bytes())==m["probe"]["binary"] and
                all(Path(k).name==k and sha((work/k).read_bytes())==v
                    for k,v in m["probe"]["inputs"].items()),"actual binary and sources")
    files=m["origin"][1]
    known=producer["copy"][1]
    require("events.sqlite" in files and
            all(files[k]==v for k,v in known.items() if not k.startswith("events.sqlite")),
            "identical public application and native metadata after fresh generation")
    approved=rows["batch"]
    require(len(approved)==9 and len(m["copies"])==4 and
            len({short(r) for r in m["copies"].values()})==1,
            "same stopped height-110 state for each schedule")
    require(all(r[0]==m["preview"][2] for r in m["copies"].values()),"same preview source size")
    body=(a.records/"boundaries.txt").read_bytes()
    require([len(body),sha(body)]==m["markers"],"boundary packet")
    cuts=json.loads(zlib.decompress(base64.b64decode(body)))
    return m,rows,origin,cuts


def expected_marks(items):
    result=[]
    allocated=0
    for i,p in enumerate(items):
        size=len(short(p).encode())
        before=p["before"][0]
        after=p["after"][0]
        ledger=p["scope"][4:6]
        require(ledger[0]==837 and p["index"]==i,"stable M12 context and operation")
        result.extend([[i,1,before,allocated+size,*ledger],
                       [i,1,before,allocated+size,*ledger],
                       [i,2,after,allocated+2*size,*ledger],
                       [i+1,0,after,allocated+3*size,*ledger]])
        allocated+=3*size
    return result


def check(a):
    spec=session.protocol()
    m,rows,origin,cuts=inputs_and_rows(a)
    plan=rows["batch"]
    encoded=short(plan).encode()
    require(cuts==expected_marks(plan),"every exact boundary, durable prefix, pin and journal head")
    phases=("await","apply","match","confirm")
    stream=[[rows[f"{i}.{stage}"],cuts[4*i+k]] for i in range(9) for k,stage in enumerate(phases)]
    cases={"cold":[1]*36,"single":[36],"offset":[1]+[5]*7,"item":[4]*9}
    require(cases==spec["schedules"] and list(cases)==spec["schedule_order"] and list(phases)==spec["order"],
            "frozen experiments")
    responses={k:[origin[k]] for k in session.PRODUCE}
    responses.update({k:[rows[k]] for k in ("recover","advance-closed","batch")})
    interrupted={}
    for name,schedule in cases.items():
        responses[name+".approve"]=[rows["approve"]]
        pos=0
        interrupted[name]=[]
        for j,n in enumerate(schedule):
            responses[name+"."+str(j)]=sum(stream[pos:pos+n],[])
            pos+=n
            if pos<36:
                interrupted[name].append(pos)
        require(pos==36,"all authorized stages")
        responses[name+".repeat"]=[rows["repeat"],cuts[-1]]
        responses[name+".verify"]=[rows["verify"]]
        if a.work:
            root=a.work/name
            require((root/"approved.json").read_bytes()==encoded and
                    (root/"catalog-8.pin").read_bytes().hex()==cuts[-1][2] and
                    not any((root/f).exists() for f in ROSTERS),"terminal owner pin and plan")
            for i,p in enumerate(plan):
                for role in ("intent","matched","done"):
                    require((root/f"{role}-{i}.json").read_bytes()==short(p).encode(),"durable per-item receipt")
    require(set(responses)==set(m["trace"]),"complete process coverage")
    for k,data in responses.items():
        wall,cpu,status,digest,io_counts,pipes,size=m["trace"][k]
        raw=b"".join((short(x)+"\n").encode() for x in data)
        require(wall>0 and len(cpu)==2 and min(cpu)>=0 and status==0 and min(size)>0
                and sha(raw)==digest,"complete process response "+k)
        require((k=="gap" and io_counts is None) or (len(io_counts)==4 and min(io_counts)>0),
                "Linux child counters")
        require(pipes==[len(encoded) if k.endswith(".approve") else 0,len(raw),
                        0 if io_counts is None else len(short(io_counts).encode())+1],"recorded response sizes")
        if a.work:
            require((a.work/(k+".out")).read_bytes()==raw,"raw output "+k)
    require(interrupted["cold"]==list(range(1,36)) and len(set(interrupted["item"]+interrupted["offset"]))==14,
            "reopened phase coverage")
    print("verified nonterminal process cuts",interrupted)
    print("PASS public producer, identical 36 native transitions in each schedule and four complete terminal checks")
    print("verified responses",len(responses),"stage bodies",36*4,"durable markers per schedule",cuts[-1][3])
    profiles={}
    for name,schedule in cases.items():
        inside=[name+"."+str(j) for j in range(len(schedule))]
        total=inside+[name+".approve",name+".repeat",name+".verify"]
        profiles[name]=totals(m,inside)
        print(name,short({"stages":profiles[name],"with_checks":totals(m,total)}))
    for metric in ("wall_us","cpu_us"):
        per_open=(profiles["cold"][metric]-profiles["single"][metric])/35
        fixed=profiles["single"][metric]-per_open
        print("descriptive fit",metric,"fixed",round(fixed),"per session",round(per_open))
        for mode in ("item","offset"):
            prediction=fixed+profiles[mode]["processes"]*per_open
            print(mode,"estimated",round(prediction),"observed",profiles[mode][metric],
                  "residual %",round(100*(profiles[mode][metric]/prediction-1),3))
    print("producer",short(totals(m,session.PRODUCE)))
    print("common",short(totals(m,["recover","advance-closed","batch"])))


def totals(m,names):
    data=[m["trace"][k] for k in names]
    return dict(processes=len(data),wall_us=sum(v[0] for v in data),
                cpu_us=sum(sum(v[1]) for v in data),
                io=[sum(v[4][i] for v in data) for i in range(4)] if all(v[4] for v in data) else None,
                pipes=[sum(v[5][i] for v in data) for i in range(3)])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("candidate","deps","work","cargo"):
        p.add_argument("--"+k,type=Path)
    p.add_argument("--records",type=Path,default=HERE/"records")
    check(p.parse_args())
