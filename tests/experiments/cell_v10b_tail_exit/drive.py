"""Two voluntarily exiting development children and ordinary cold reconciliation."""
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
EARLIER = Path(os.environ.get("CELL_PAUSE",HERE.parent/"cell_v10b_inflight_accounting"))
sys.path.insert(0,str(EARLIER))
from run import artifacts, catalog, short, prior, PRIOR
from base import V, require, sha
from check_catalog import audit

SCRIPT = ("compile.py","drive.py","exit.rs","pause.patch")
STEPS = ("fund","store","old","handoff","depart-ack","resume-ack","both","switch","active",
         "retire","before-tail","depart-paid","resume-paid","final","reopen")
FILES = ("tasks","subjects","receipts")


def sources(root):
    values=catalog.support(root)
    src=values["catalog.rs"]
    require(sha(src)=="b22cadfb01557d7112c891796daa8591c348e0d174536f3eae6229d83babb779","fixture")
    for point,addition in (
        (b'fn main() ->',b'include!("exit.rs");\nfn main() ->'),
        (b'        "fund" =>',b'        "depart-ack" | "resume-ack" | "before-tail" | "depart-paid" | "resume-paid" => {\n'
                           b'            s.extra(&a,&mut node,&mut j,&mut blocks,&mut checks,&mut reads,&mut out)?;\n'
                           b'        }\n        "fund" =>'),
        (b'if k < prefix {',b'if prefix==79 && k==77 { NativeBudgetReplayV1::Pending } else if k < prefix {')
    ):
        require(src.count(point)==1,"observer splice")
        src=src.replace(point,addition)
    values["catalog.rs"]=src
    values["exit.rs"]=(HERE/"exit.rs").read_bytes()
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



def sidecars(root):
    return [[n,len(json.loads((root/(n+".json")).read_bytes())),sha((root/(n+".json")).read_bytes())]
            for n in FILES if (root/(n+".json")).exists()]


def run(a):
    out=a.out.resolve()
    work=a.work.resolve()
    old=prior(a.candidate.resolve())
    audit(old)
    proof=build(a)
    proof.update(trace=[],reference=sha((PRIOR/"records/metadata.json").read_bytes()))
    root=work/"history"
    root.mkdir(mode=0o700)
    catalog.fixture(root)
    out.mkdir(mode=0o700,exist_ok=True)
    require(not list(out.iterdir()),"empty destination")
    extra={}
    for step in STEPS:
        if step=="old":
            shutil.rmtree(root/"seeds")
        if (root/"scratch").exists():
            shutil.rmtree(root/"scratch")
        (root/"scratch").mkdir()
        pre=sidecars(root)
        role="stop" if step=="depart-ack" else "ordinary"
        at=time.monotonic_ns()
        p=subprocess.run([work/role,step],cwd=root,stdout=subprocess.PIPE,check=True)
        elapsed=(time.monotonic_ns()-at)//1000
        post=sidecars(root)
        row=p.stdout.decode().split() if step=="depart-ack" else json.loads(p.stdout)
        if step in ("depart-ack","depart-paid"):
            require(pre==post,"no application save")
        if step=="depart-ack":
            require(len(row)==4 and row[0]=="FINAL_ACK","observed ACK")
        proof["trace"].append([step,role,elapsed,p.returncode,sha(short(row).encode()),pre,post])
        (work/"progress.json").write_text(short(proof)+"\n")
        print(step,elapsed,post[-1][1],flush=True)
        if step in old:
            require(row==old[step],"historical identity "+step)
        else:
            extra[step]=row
            (work/"partial.json").write_text(short(extra)+"\n")
    body=base64.b64encode(zlib.compress(short(extra).encode(),9))+b"\n"
    (out/"extra.txt").write_bytes(body)
    proof.update(packed=sha(body))
    (out/"metadata.json").write_text(short(proof)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("candidate","cut","deps","out","work"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--cargo",type=Path)
    run(p.parse_args())
