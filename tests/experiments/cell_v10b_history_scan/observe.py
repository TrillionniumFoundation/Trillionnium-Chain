"""Native public development history and two local recovery paths."""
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
PREV=Path(os.environ.get("CELL_PAUSE",HERE.parent/"cell_v10b_inflight_accounting"))
sys.path.insert(0,str(PREV))
from run import artifacts,catalog,short,prior,PRIOR
from base import V,require,sha
from check_catalog import audit

PREP=("fund","store","serve","execute")
TRIALS={"direct":("finish",),"resume":("short","partial","finish","again")}
SIDECARS=("anchor","tasks","subjects","receipts")


def inputs(root,role):
    values=catalog.support(root)
    base=values["catalog.rs"]
    require(sha(base)=="b22cadfb01557d7112c891796daa8591c348e0d174536f3eae6229d83babb779","fixture identity")
    if role=="emit":
        src=base.replace(b'fn main() ->',b'include!("fixture.rs");\nfn main() ->')
        src=src.replace(b'        "fund" =>',
                    b'        "serve" | "execute" => emit(&mut s,&mut node,&mut j,&a,&mut blocks,'
                    b'&mut checks,&mut reads,&mut out)?,\n        "fund" =>')
        helper="fixture.rs"
    else:
        src=base.split(b"fn main() ->")[0]+b'include!("scan.rs");\n'
        helper="scan.rs"
    values["catalog.rs"]=src
    values[helper]=(HERE/helper).read_bytes()
    return values


def build(a,role,meta):
    root=a.candidate.resolve()
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,check=True)
    work=a.work/role
    work.mkdir(mode=0o700)
    values=inputs(root,role)
    for n,v in values.items():
        (work/n).write_bytes(v)
    deps=a.deps.resolve()
    libs=artifacts(deps,a.cargo)
    pins={k:sha(p.read_bytes()) for k,p in libs.items()}
    require(meta.setdefault("rlibs",pins)==pins,"same ordinary dependencies")
    cmd=["rustc","--edition=2021","-Copt-level=1","-Ccodegen-units=1","-Cdebuginfo=0",
         "-Cstrip=debuginfo","-Coverflow-checks=yes","catalog.rs","-L",f"dependency={deps}","-o","test"]
    for n,p in sorted(libs.items()):
        cmd+=["--extern",f"{n}={p}"]
    subprocess.run(cmd,cwd=work,check=True)
    meta[role]=dict(binary=sha((work/"test").read_bytes()),inputs={k:sha(v) for k,v in values.items()})


def lists(root):
    return {n:sha((root/(n+".json")).read_bytes()) for n in SIDECARS if (root/(n+".json")).exists()}


def measure(root):
    files=[p for p in root.rglob("*") if p.is_file()]
    return [len(files),sum(p.stat().st_size for p in files),sum(512*p.stat().st_blocks for p in files)]


def invoke(a,task,meta,role,step,root,old):
    if (root/"scratch").exists():
        shutil.rmtree(root/"scratch")
    (root/"scratch").mkdir()
    if step=="serve":
        shutil.rmtree(root/"seeds")
    before=lists(root)
    binary=a.work/role/"test"
    require(sha(binary.read_bytes())==meta[role]["binary"],"observer")
    use=resource.getrusage(resource.RUSAGE_CHILDREN)
    t=time.monotonic_ns()
    p=subprocess.run([binary.resolve(),step],cwd=root,stdout=subprocess.PIPE,check=True)
    elapsed=(time.monotonic_ns()-t)//1000
    now=resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu=[round((getattr(now,f)-getattr(use,f))*1e6) for f in ("ru_utime","ru_stime")]
    row=json.loads(p.stdout)
    if step in ("fund","store"):
        require(row==old[step],"same original funding and first plan")
    else:
        raw=base64.b64encode(zlib.compress(short(row).encode(),9))+b"\n"
        with (a.out/(task+".txt")).open("xb") as f:
            f.write(raw)
    entry=dict(role=role,step=step,exit=p.returncode,wall_us=elapsed,cpu_us=cpu,
               before=before,after=lists(root),receipt=sha(short(row).encode()),disk=measure(root))
    meta["trace"][task]=entry
    (a.work/"progress.json").write_text(short(meta)+"\n")
    print(task,elapsed,cpu,row["end"][5],flush=True)


def execute(a):
    control=prior(a.candidate.resolve())
    audit(control)
    if a.action=="prepare":
        a.out.mkdir(mode=0o700)
        a.work.mkdir(mode=0o700)
        meta=dict(revision=V,candidate=catalog.provenance(a.candidate.resolve()),
                  rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
                  driver=sha(Path(__file__).read_bytes()),trace={})
        build(a,"emit",meta)
        root=a.work/"history"
        root.mkdir(mode=0o700)
        catalog.fixture(root)
        for step in PREP:
            invoke(a,step,meta,"emit",step,root,control)
        with (a.work/"prepared.json").open("xb") as f:
            f.write(short(meta).encode())
    else:
        meta=json.loads((a.work/"prepared.json").read_bytes())
        require(meta["driver"]==sha(Path(__file__).read_bytes()),"same driver")
        build(a,"read",meta)
        source=a.work/"history"
        require(not (source/"seeds").exists() and not any(p.is_symlink() for p in source.rglob("*")),
                "owned synthetic source")
        for name,steps in TRIALS.items():
            root=a.work/name
            shutil.copytree(source,root,ignore=shutil.ignore_patterns("scratch"))
            for step in steps:
                invoke(a,name+"-"+step,meta,"read",step,root,control)
        with (a.out/"metadata.json").open("xb") as f:
            f.write((short(meta)+"\n").encode())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("prepare","recover"))
    for name in ("candidate","deps","work","out","cargo"):
        parser.add_argument("--"+name,type=Path,required=name!="cargo")
    execute(parser.parse_args())
