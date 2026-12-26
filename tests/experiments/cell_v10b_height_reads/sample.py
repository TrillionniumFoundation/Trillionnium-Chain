"""Complete 20..99 cold reader and a separate 22..99 paid-repair-history prefix."""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import zlib

HERE = Path(__file__).resolve().parent
CLOSE = Path(os.environ.get("CELL_REPAIR_CLOSE",HERE.parent/"cell_v10b_repair_close"))
sys.path.insert(0,str(CLOSE))
import close
from close import (PRE, V, PAUSES, RECOVER, catalog, artifacts, sources, hashes, sha,
                   previous, require, short, original, observe)

WAVES = ("39","59","79","99")
ARMS = ("direct","repair")
PLAN = "c07e4f3f20a839649c89c02d9c5445ac17fed570794fd9189e6f031f47de314f"
ASK = dict(generation=7,plan=PLAN,chunk=0,slot=0,bytes=96)
REQUEST = (short(ASK)+"\n").encode()


def inputs(candidate):
    v = sources(candidate)
    v["early.rs"] = v["early.rs"].split(b"fn main() ->")[0]+(HERE/"sample.rs").read_bytes()
    return v


def build(a):
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=a.candidate,check=True)
    if a.reuse:
        prefix = json.loads((a.common/"compiled.json").read_bytes())
    else:
        prefix = observe.build(argparse.Namespace(candidate=a.candidate,work=a.common,cut=a.cut,
                                                 deps=a.deps,cargo=a.cargo))
    ref = json.loads((PRE/"records/metadata.json").read_bytes())
    require(prefix["candidate"]==catalog.provenance(a.candidate) and prefix["sources"]==ref["sources"]
            and prefix["drivers"]==ref["drivers"] and prefix["build_inputs"]==hashes(sources(a.candidate)),
            "same public prefix sources")
    for k,item in prefix["builds"].items():
        require(sha((a.common/k).read_bytes())==item["binary"],"prefix executable")
    deps = a.deps.resolve()
    libs = artifacts(deps,a.cargo)
    require({k:sha(v.read_bytes()) for k,v in libs.items()}==prefix["builds"]["ordinary"]["rlibs"],
            "unchanged observer dependencies")
    src = inputs(a.candidate)
    a.work.mkdir(mode=0o700)
    for k,v in src.items():
        (a.work/k).write_bytes(v)
    cmd = ["rustc","--edition=2021","-Copt-level=1","-Ccodegen-units=1","-Cdebuginfo=0",
           "-Cstrip=debuginfo","-Coverflow-checks=yes","catalog.rs","-L",f"dependency={deps}","-o","sample"]
    for k,v in sorted(libs.items()):
        cmd += ["--extern",f"{k}={v}"]
    subprocess.run(cmd,cwd=a.work,check=True)
    return dict(prefix=prefix,inputs=hashes(src),binary=sha((a.work/"sample").read_bytes()),
                drivers={k:sha((HERE/k).read_bytes()) for k in ("sample.rs","sample.py")},runs={})


def call(root,exe,step,trace):
    if (root/"scratch").exists():
        shutil.rmtree(root/"scratch")
    (root/"scratch").mkdir()
    t = time.monotonic_ns()
    proc = subprocess.run([exe.resolve(),step],cwd=root,stdout=subprocess.PIPE,timeout=265,check=True)
    us = (time.monotonic_ns()-t)//1000
    row = json.loads(proc.stdout)
    trace.append([step,exe.name,us,proc.returncode,sha(short(row).encode())])
    print(root.name,step,us,row["end"]["sequence"],flush=True)
    return row


def write(path,value):
    with path.open("xb") as out:
        out.write((short(value)+"\n").encode())


def pack(a,arm,trace,result,meta):
    data = base64.b64encode(zlib.compress(short(result).encode(),9))+b"\n"
    with (a.out/(arm+".txt")).open("xb") as out:
        out.write(data)
    meta["runs"][arm] = dict(packed=sha(data),phases=trace)


def start(a):
    ref = original()
    meta = build(a)
    a.out.mkdir(mode=0o700)
    for arm in ARMS:
        root = a.work/arm
        root.mkdir(mode=0o700)
        catalog.fixture(root)
        data,trace = {},[]
        if arm=="direct":
            data["direct"] = call(root,a.work/"sample","direct",trace)
            shutil.rmtree(root/"seeds")
            for k in WAVES:
                data[k] = call(root,a.work/"sample",k,trace)
            pack(a,arm,trace,data,meta)
        else:
            for k in RECOVER:
                if k in PAUSES:
                    shutil.rmtree(root/"seeds")
                role = "stop" if k in PAUSES else "ordinary"
                item = call(root,a.common/role,k,trace)
                require(set(item)==set(ref[k]),"same validated shape")
                data[k] = {n:v for n,v in item.items() if v!=ref[k][n]}
            write(a.work/"waiting.json",dict(meta=meta,data=data,trace=trace))


def finish(a):
    waiting = json.loads((a.work/"waiting.json").read_bytes())
    data,trace,meta = waiting["data"],waiting["trace"],waiting["meta"]
    root = a.work/"repair"
    require(sha((a.work/"sample").read_bytes())==meta["binary"],"same public driver")
    request = (a.request.read_bytes() if a.request else REQUEST)
    require(request==REQUEST,"only the requested public slot")
    data["slot"] = call(root,a.work/"sample","slot",trace)
    answer = data["slot"]["requested"]
    require(answer[:5]==[7,22,PLAN,0,0] and len(bytes.fromhex(answer[-1]))==96,"exact public response")
    write(a.out/"answer.json",answer)
    meta["request"] = sha(request)
    for k in WAVES:
        data[k] = call(root,a.work/"sample",k,trace)
    pack(a,"repair",trace,data,meta)
    write(a.out/"metadata.json",meta)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("start","finish","local"))
    for k in ("work","out"):
        p.add_argument("--"+k,type=Path,required=True)
    for k in ("candidate","common","cut","deps","cargo","request"):
        p.add_argument("--"+k,type=Path)
    p.add_argument("--reuse",action="store_true")
    args = p.parse_args()
    if args.action!="finish":
        start(args)
    if args.action!="start":
        finish(args)
