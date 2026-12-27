"""Reproduce a bounded offline, parent-first Cell delivery on original V10b."""
import argparse
import base64
from hashlib import sha256
from itertools import permutations,combinations
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import tempfile
import time
import zlib

HERE=Path(__file__).resolve().parent
SRC=HERE.parent/"cell_v10b_passive_replica"
REV="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
LIBS={"trnm_data_availability":"e7dc58a320cdda6d","serde_json":"710556fa38a6f71c","hex":"2fc7d26d85c71ab4"}
PINS="4f16bc3f30dc244baa3dd1bd1ec9e58de63e50c1b0fa7eed07d60cc0c6d697ed"
FILES=("plan-7.crp1","parent","packed")
def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def sha(data):
    return sha256(data).hexdigest()

def zipout(obj):
    raw=json.dumps(obj,separators=(",",":"),sort_keys=True).encode()
    return base64.b64encode(zlib.compress(raw,9))+b"\n"

def prelude():
    code=(SRC/"receiver.rs").read_text()
    require(sha(code.encode())=="44043ef2c17ca46fe19356e7070d9fd675ab8fc6e661767eaee494dc198fa53f","receiver")
    def cut(a,b):
        i=code.index(a)
        return code[i:code.index(b,i)]
    head=cut("use serde_json","fn ingest(")
    contexts=cut("    let mut versions =","    let path =")
    lineage=cut("    let views = order.map","    report[\"lineage\"]")
    return (head+"""
fn complete(owner:&Value,plan:&CellRetainedShardPlanV1,dl:Instant)->R<Value>{
    let dst=CellStoreV1::open_read_only(Path::new("model.sqlite"))?;
"""+contexts+lineage+"""
    Ok(json!([usage(&dst)?,verified.epoch(),verified.current_height(),
        hex::encode(verified.retained_commitment()),hex::encode(verified.content().commitment()),
        u.attempted_scans,u.reserved_chunks,u.reserved_payload_bytes]))
}
""").encode()

def sources():
    return {"prelude.rs":prelude(),"warm.rs":(HERE/"warm.rs").read_bytes()}

def build(a):
    root=a.candidate.resolve()
    def command(*cmd):
        return subprocess.check_output(cmd,cwd=root,env=dict(os.environ,GIT_NO_LAZY_FETCH="1"))
    command("bash","scripts/project-preflight.sh","--audit")
    require(command("git","rev-parse","HEAD").decode().strip()==REV and
            not command("git","status","--porcelain"),"clean candidate")
    compiler=command("rustc","--version").decode().strip()
    require(compiler.startswith("rustc 1.95.0 "),"compiler")
    base="trillionnium/crates/trnm-data-availability/src/cell/"
    tracked={}
    for piece in ("erasure.rs","erasure/provider.rs","erasure/custody.rs","erasure/retained_plan.rs",
                  "erasure/retained_plan/file.rs","version_content.rs","version_content_closure_v3.rs","store.rs"):
        b=(root/base/piece).read_bytes()
        require(b==command("git","show","HEAD:"+base+piece),"tracked source")
        tracked[piece]=sha(b)
    deps=a.deps.resolve()
    libs={n:deps/f"lib{n}-{k}.rlib" for n,k in LIBS.items()}
    if a.cargo:
        libs={}
        for line in a.cargo.read_text().splitlines():
            r=json.loads(line)
            if r["reason"]!="compiler-artifact" or r["target"]["name"] not in LIBS:
                continue
            for f in map(Path,r["filenames"]):
                if f.suffix==".rlib" and f.parent.resolve()==deps:
                    require(libs.setdefault(r["target"]["name"],f)==f,"single artifact")
        require(set(libs)==set(LIBS),"three libraries")
    work=a.work.resolve()
    work.mkdir(mode=0o700)
    files=sources()
    for name,data in files.items():
        (work/name).write_bytes(data)
    cmd=["rustc","--edition=2021","-Copt-level=1","-Ccodegen-units=1","-Cstrip=debuginfo",
         "-Coverflow-checks=yes","-L",f"dependency={deps}","warm.rs","-o","observer"]
    for name,f in sorted(libs.items()):
        cmd+=["--extern",f"{name}={f}"]
    subprocess.run(cmd,cwd=work,check=True)
    info=dict(revision=REV,rust=compiler,tracked=tracked,libs={k:[f.name,sha(f.read_bytes())] for k,f in libs.items()},
              drivers={n:sha(data) for n,data in files.items()},binary=sha((work/"observer").read_bytes()))
    (work/"build.json").write_text(json.dumps(info,sort_keys=True)+"\n")
def fixtures():
    raw=(SRC/"owner.json").read_bytes()
    require(sha(raw)==PINS,"fixed development owner")
    roster=json.loads(raw)
    files={"owner.json":raw}
    index={}
    for name,entry in roster["inventory"].items():
        text=(SRC/"objects"/(name+".txt")).read_bytes()
        packed=base64.b64decode(text,validate=True)
        wire=zlib.decompress(packed)
        require([len(wire),sha(wire),len(packed),sha(packed),len(text),sha(text)]==entry,"immutable public file")
        if name in FILES:
            files[name]=wire
            continue
        s=int(name[1:])
        offset=0
        for j in range(13):
            prefix=wire[offset:offset+81]
            require(prefix[:4]==b"CRS1" and prefix[76]==s,"slot directory")
            n=81+int.from_bytes(prefix[77:81],"big")
            index[j,s]=(offset,n)
            offset+=n
        require(offset==len(wire),"full extent")
    return roster,files,index

def run(a):
    b=a.work.resolve()
    exe=b/"observer"
    info=json.loads((b/"build.json").read_bytes())
    require(info["binary"]==sha(exe.read_bytes()) and info["drivers"]=={n:sha(d) for n,d in sources().items()},
            "same executable")
    roster,files,index=fixtures()
    plan=bytes.fromhex(roster["plan"])
    seed=[1,3,4,5,6,7,8]
    changed=[j for j in range(13) if j not in seed]
    fixed=(0,2,4,5)
    rows={}
    bodies=[]
    orderbook={}
    def call(root,record,action,payload=b""):
        start=resource.getrusage(resource.RUSAGE_CHILDREN)
        t=time.monotonic_ns()
        p=subprocess.run([exe,action],cwd=root,input=payload,capture_output=True,timeout=125)
        wall=(time.monotonic_ns()-t)//1000
        end=resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu=round((end.ru_utime-start.ru_utime+end.ru_stime-start.ru_stime)*1e6)
        if p.returncode:
            raise RuntimeError(action,p.returncode,p.stderr.decode())
        require(not p.stderr and p.stdout.endswith(b"\n"),"ordinary response")
        fp=sha(p.stdout)
        if fp not in orderbook:
            orderbook[fp]=len(bodies)
            bodies.append([fp,p.stdout.decode()])
        record.append([orderbook[fp],wall,cpu,len(payload),sha(payload) if payload else None])
        token,method,receipt=json.loads(p.stdout)
        require(token==roster["plan"] and method==action,"pinned response")
        return receipt
    with tempfile.TemporaryDirectory(dir=a.temp,prefix="warm-") as stage:
        stage=Path(stage)
        source=stage/"provider"
        source.mkdir()
        for s in range(6):
            packed=base64.b64decode((SRC/"objects"/f"s{s}.txt").read_bytes(),validate=True)
            raw=zlib.decompress(packed)
            require(sha(raw)==roster["inventory"][f"s{s}"][1],"physical source file")
            (source/f"s{s}").write_bytes(raw)
        def packet(j,s):
            at,n=index[j,s]
            with (source/f"s{s}").open("rb",buffering=0) as f:
                f.seek(at)
                data=f.read(n)
            require(len(data)==n,"exact extent")
            return plan+j.to_bytes(2,"big")+bytes([s])+data
        def group(jobs,digits):
            return b"".join(packet(j,s) for j in jobs for s in digits)
        def controls(d):
            for name,data in files.items():
                (d/name).write_bytes(data)
        origin=stage/"seed"
        origin.mkdir()
        controls(origin)
        initial=rows["seed"]=[]
        call(origin,initial,"put",group(seed,fixed))
        call(origin,initial,"seed")
        fallback=call(origin,initial,"read")
        models={x.name:x.read_bytes() for x in origin.glob("model.sqlite*")}
        require("model.sqlite" in models,"parent copy")
        def supply(d):
            controls(d)
            for name,data in models.items():
                (d/name).write_bytes(data)
            require(not (d/"slot.sqlite").exists(),"no inherited physical shard cache")
        for trial_id,digits in enumerate(combinations(range(6),4)):
            methods=(("bindings",changed),("group",[]))
            if trial_id%2:
                methods=methods[::-1]
            for mode,jobs in (("full",list(range(13))),*methods):
                with tempfile.TemporaryDirectory(dir=stage) as trial:
                    d=Path(trial)
                    controls(d) if mode=="full" else supply(d)
                    record=rows[mode+"".join(map(str,digits))]=[]
                    if mode=="bindings":
                        require(call(d,record,"read")==fallback,"unchanged parent")
                    if mode=="group":
                        probe=call(d,record,"select")
                        require(not probe[-1] and probe[:2]==fallback,"same baseline")
                        jobs=[probe[3]]
                    payload=group(jobs,digits)
                    require(len(payload)==dict(full=137316,bindings=68408,group=16848)[mode],"exact group")
                    call(d,record,"put",payload)
                    call(d,record,"one" if mode=="group" else mode)
                    joint=call(d,record,"both")
                    require(joint[-3:]==[2,14,131312],"joint read baseline")
                    require(call(d,record,"read")[1]==fallback[1],"individual rollback")
            if a.pilot:
                break
        print("controls passed",len(rows),flush=True)
        for counter,digits in enumerate(permutations(range(6),4),1):
            with tempfile.TemporaryDirectory(dir=stage) as trial:
                d=Path(trial)
                supply(d)
                record=rows["one"+"".join(map(str,digits))]=[]
                candidate=call(d,record,"select")
                j=candidate[3]
                require(not candidate[-1] and candidate[:2]==fallback,"initial demand")
                used=0
                for i,s in enumerate(digits):
                    cost=35+index[j,s][1]
                    if used+cost>16847:
                        require(i==3 and used+cost==16848,"predeclared stop")
                        pending=call(d,record,"check")
                        require(pending[-3]==sorted(digits[:3]) and not pending[-1],"pending on reopen")
                        record.append(["scheduled-credit",16847,used,cost,16848])
                    require(used+cost<=16848,"fixed cumulative cap")
                    incoming=packet(j,s)
                    require(len(incoming)==cost,"exact item")
                    step=call(d,record,"step",incoming)
                    used+=cost
                    require(step[:4]==candidate[:4] and step[-3]==sorted(digits[:i+1])
                            and step[-1]==(i==3),"same current view and admitted prefix")
                require(used==16848,"four completed extents")
                call(d,record,"one")
                both=call(d,record,"both")
                require(both==joint,"identical lineage across controls")
                require(call(d,record,"read")[1]==fallback[1],"original parent still readable")
            if counter%30==0:
                print("orders",counter,flush=True)
            if a.pilot:
                break
    report=dict(build=info,script=sha((HERE/"warm.py").read_bytes()),pilot=a.pilot,
                control={k:[len(v),sha(v)] for k,v in files.items()},
                copy={k:[len(v),sha(v)] for k,v in models.items()},rows=rows,stdout=bodies)
    raw=zipout(report)
    a.output.mkdir(mode=0o700)
    for i in range(0,len(raw),48000):
        (a.output/f"part-{i//48000:02d}.txt").write_bytes(raw[i:i+48000])
    print("record",len(raw),sha(raw),len(rows),len(bodies))

if __name__=="__main__":
    cmd=argparse.ArgumentParser(description=__doc__)
    sub=cmd.add_subparsers(dest="action",required=True)
    b=sub.add_parser("build")
    for name in ("candidate","deps","work"):
        b.add_argument("--"+name,type=Path,required=True)
    b.add_argument("--cargo",type=Path)
    r=sub.add_parser("run")
    for name in ("work","temp","output"):
        r.add_argument("--"+name,type=Path,required=True)
    r.add_argument("--pilot",action="store_true")
    args=cmd.parse_args()
    (build if args.action=="build" else run)(args)
