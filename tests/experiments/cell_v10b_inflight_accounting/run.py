"""Drive orderly cross-process pauses with a separate unmodified resume binary."""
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

from base import HERE, V, require, sha
PRIOR = Path(os.environ.get("CELL_CATALOG",HERE.parent/"cell_v10b_catalog_handoff"))
sys.path.insert(0,str(PRIOR))
import catalog
from catalog import short
from check_catalog import records as historical

STAGES = ("fund","pause-root","resume-root","pause-slot","resume-slot","complete","old",
          "handoff","resume","both","pause-first","resume-first","active","pause-last",
          "resume-last","pay","final","reopen")
PATCHED = ("pause-root","pause-slot")
CODE = ("run.py","base.py","resume.rs","pause.patch")


def prior(candidate=None):
    return historical(argparse.Namespace(records=PRIOR/"records",candidate=candidate,deps=None,work=None))


def files(root):
    values = catalog.support(root)
    original = values["catalog.rs"]
    require(sha(original)=="b22cadfb01557d7112c891796daa8591c348e0d174536f3eae6229d83babb779",
            "original catalog driver")
    text = original.decode()
    text = text.replace('"fund" | "store"', '"fund" | "pause-root"')
    text = text.replace("fn main() ->", 'include!("resume.rs");\nfn main() ->')
    anchor = '    match a.as_str() {'
    require(text.count(anchor)==1,"unique dispatch")
    text = text.replace(anchor,'''    out["start_sample"]=sampled(&j)?;
    if !phases(&a,&mut s,&mut node,&mut j,&mut out,&mut blocks,&mut reads,&mut checks)? {
    match a.as_str() {''')
    text = text.replace('    out["end"] = s.point',
                        '    }\n    out["end_sample"]=sampled(&j)?;\n    out["end"] = s.point')
    values["catalog.rs"] = text.encode()
    values["resume.rs"] = (HERE/"resume.rs").read_bytes()
    return values


def artifacts(deps, receipt):
    if receipt is None:
        return {n:deps/f"lib{n}-{v}.rlib" for n,v in catalog.ARTIFACTS.items()}
    result = {}
    for line in receipt.read_text().splitlines():
        row = json.loads(line)
        if row["reason"]!="compiler-artifact":
            continue
        name = row["target"]["name"]
        if name not in catalog.ARTIFACTS:
            continue
        for path in map(Path,row["filenames"]):
            if path.suffix==".rlib" and path.parent.resolve() in (deps,deps.parent):
                require(result.setdefault(name,path)==path,"one selected rlib")
    require(set(result)==set(catalog.ARTIFACTS),"direct inputs")
    return result


def build(a):
    root = a.candidate.resolve()
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,check=True)
    values = files(root)
    cut = a.cut.resolve()
    spec = json.loads((cut/"source.json").read_bytes())
    require(spec["revision"]==V and spec["patch"]==sha((HERE/"pause.patch").read_bytes()),
            "stop-only library")
    require(spec["rustc"]==subprocess.check_output(["rustc","--version"],text=True).strip(),"rustc")
    work = a.work.resolve()
    work.mkdir(mode=0o700)
    for name,value in values.items():
        (work/name).write_bytes(value)
    proof = dict(sources=spec,drivers={n:sha((HERE/n).read_bytes()) for n in CODE},
                 helpers={k:sha(v) for k,v in values.items()},ordinary=catalog.provenance(root),builds={})
    for role,deps,receipt in [("ordinary",a.deps.resolve(),a.cargo),
                              ("early_return",cut/"target/debug/deps",cut/"artifacts.jsonl")]:
        libs = artifacts(deps,receipt)
        cmd = ["rustc","--edition=2021","-Copt-level=1","-Ccodegen-units=1","-Cdebuginfo=0",
               "-Cstrip=debuginfo","-Coverflow-checks=yes","catalog.rs","-L",f"dependency={deps}","-o",role]
        for name,path in sorted(libs.items()):
            cmd += ["--extern",f"{name}={path}"]
        subprocess.run(cmd,cwd=work,check=True)
        proof["builds"][role] = dict(binary=sha((work/role).read_bytes()),
                                    rlibs={name:sha(f.read_bytes()) for name,f in libs.items()})
    (work/"compiled.json").write_text(short(proof)+"\n")
    return proof


def execute(a):
    work = a.work.resolve()
    if not a.reuse:
        meta = build(a)
    else:
        meta = json.loads((work/"compiled.json").read_bytes())
        require(meta["drivers"]=={n:sha((HERE/n).read_bytes()) for n in CODE},"driver")
    for name,row in meta["builds"].items():
        require(sha((work/name).read_bytes())==row["binary"],"binary identity")
    out = a.out.resolve()
    out.mkdir(mode=0o700)
    arch = prior()
    meta.update(trials={},smoke=a.smoke)
    with tempfile.TemporaryDirectory(dir=a.temp) as tmp:
        root = Path(tmp)
        catalog.fixture(root)
        for step in (STAGES[:6]+("pilot",) if a.smoke else STAGES):
            if step=="resume-root":
                shutil.rmtree(root/"seeds")
            if (root/"scratch").exists():
                shutil.rmtree(root/"scratch")
            (root/"scratch").mkdir()
            role = "early_return" if step in PATCHED else "ordinary"
            t = time.monotonic_ns()
            proc = subprocess.run([work/role,step],cwd=root,stdout=subprocess.PIPE,timeout=270,check=True)
            elapsed = (time.monotonic_ns()-t)//1000
            sample = json.loads(proc.stdout)
            raw = short(sample).encode()
            # Lossless storage of the *new* trace. Borrow a historical field only
            # after matching the semantic bytes from this completed process.
            old = arch.get(step,{})
            equal = sorted(k for k,v in sample.items() if k in old and short(v)==short(old[k]))
            extra = {k:v for k,v in sample.items() if k not in equal}
            packed = base64.b64encode(zlib.compress(short(extra).encode(),9))+b"\n"
            (out/(step+".txt")).write_bytes(packed)
            meta["trials"][step] = dict(role=role,elapsed_us=elapsed,receipt=sha(raw),packed=sha(packed),
                                        same_fields=equal,exit=proc.returncode)
            print(step,role,elapsed,sample["end"][0],sample["end"][5:7],sample["end"][7][3],
                  len(packed),flush=True)
    (out/"metadata.json").write_text(json.dumps(meta,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","deps","cut","work","out","temp"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--cargo",type=Path)
    p.add_argument("--smoke",action="store_true")
    p.add_argument("--reuse",action="store_true")
    execute(p.parse_args())
