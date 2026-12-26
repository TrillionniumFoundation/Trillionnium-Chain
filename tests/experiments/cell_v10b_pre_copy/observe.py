"""Isolated, budget-preserving pre-publication pauses and ordinary resumes."""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zlib

from prepare import HERE, V, require, sha
EARLIER = Path(os.environ.get("CELL_PAUSE",HERE.parent/"cell_v10b_inflight_accounting"))
sys.path.insert(0,str(EARLIER))
from run import artifacts, catalog, short

SCRIPT = ("observe.py","prepare.py","early.rs","pause.patch")
PAUSES = ("intent","reserve")
FIRST = ("prepare","reserve","initial","again","finish","reopen")
PREFIX = ("prepare","intent","empty","staged","wait","after-wait")
RECOVER = PREFIX+("fund-repair","repair","repair-read","resolve","again","finish","reopen")
ABSTAIN = PREFIX+("expire","post-expiry")
ARMS = {"reserved":FIRST,"repair":RECOVER,"lapse":ABSTAIN}


def sources(root):
    values=catalog.support(root)
    src=values["catalog.rs"]
    require(sha(src)=="b22cadfb01557d7112c891796daa8591c348e0d174536f3eae6229d83babb779","fixture")
    values["catalog.rs"]=src.split(b"fn main() ->")[0]+b'include!("early.rs");\n'
    values["early.rs"]=(HERE/"early.rs").read_bytes()
    return values


def build(a):
    root=a.candidate.resolve()
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,check=True)
    values=sources(root)
    cut=a.cut.resolve()
    spec=json.loads((cut/"source.json").read_bytes())
    require(spec["revision"]==V and spec["patch"]==sha((HERE/"pause.patch").read_bytes()),"isolated test")
    require(spec["rustc"]==subprocess.check_output(["rustc","--version"],text=True).strip(),"compiler")
    work=a.work.resolve()
    work.mkdir(mode=0o700)
    for name,value in values.items():
        (work/name).write_bytes(value)
    proof=dict(candidate=catalog.provenance(root),sources=spec,drivers={n:sha((HERE/n).read_bytes()) for n in SCRIPT},
               build_inputs={n:sha(v) for n,v in values.items()},builds={})
    for role,deps,receipt in [("ordinary",a.deps.resolve(),a.cargo),("stop",cut/"target/debug/deps",cut/"artifacts.jsonl")]:
        libs=artifacts(deps,receipt)
        cmd=["rustc","--edition=2021","-Copt-level=1","-Ccodegen-units=1","-Cdebuginfo=0",
             "-Cstrip=debuginfo","-Coverflow-checks=yes","catalog.rs","-L",f"dependency={deps}","-o",role]
        for name,path in sorted(libs.items()):
            cmd+=["--extern",f"{name}={path}"]
        subprocess.run(cmd,cwd=work,check=True)
        proof["builds"][role]=dict(binary=sha((work/role).read_bytes()),
                                    rlibs={k:sha(p.read_bytes()) for k,p in libs.items()})
    (work/"compiled.json").write_text(short(proof)+"\n")
    return proof


def run(a):
    out=a.out.resolve()
    work=a.work.resolve()
    proof=json.loads((work/"compiled.json").read_bytes()) if a.reuse else build(a)
    require(proof["drivers"]=={n:sha((HERE/n).read_bytes()) for n in SCRIPT},"driver")
    for role,row in proof["builds"].items():
        require(sha((work/role).read_bytes())==row["binary"],"binary")
    out.mkdir(mode=0o700)
    proof.update(pilot=a.pilot,runs={})
    for arm,steps in ({"repair":RECOVER}.items() if a.pilot else ARMS.items()):
        observed={}
        trace=[]
        with tempfile.TemporaryDirectory(dir=a.temp) as td:
            root=Path(td)
            catalog.fixture(root)
            for step in steps:
                if step in PAUSES:
                    shutil.rmtree(root/"seeds")
                if (root/"scratch").exists():
                    shutil.rmtree(root/"scratch")
                (root/"scratch").mkdir()
                role="stop" if step in PAUSES else "ordinary"
                at=time.monotonic_ns()
                proc=subprocess.run([work/role,step],cwd=root,stdout=subprocess.PIPE,timeout=270,check=True)
                us=(time.monotonic_ns()-at)//1000
                row=json.loads(proc.stdout)
                observed[step]=row
                trace.append([step,role,us,proc.returncode,sha(short(row).encode())])
                print(arm,step,us,row["end"]["sequence"],
                      {k:v for k,v in row.items() if k.endswith("_error")},flush=True)
                if (step in ("initial","resolve","again") and "storage_error" in row or
                    step in ("repair","repair-read") and "repair_error" in row):
                    break
        data=base64.b64encode(zlib.compress(short(observed).encode(),9))+b"\n"
        (out/(arm+".txt")).write_bytes(data)
        proof["runs"][arm]=dict(packed=sha(data),phases=trace)
    (out/"metadata.json").write_text(json.dumps(proof,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","cut","deps","out","work","temp"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--cargo",type=Path)
    p.add_argument("--pilot",action="store_true")
    p.add_argument("--reuse",action="store_true")
    run(p.parse_args())
