"""Re-run the pre-copy repair and continue the very same branch through payment or expiry."""
import argparse
import base64
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zlib

HERE = Path(__file__).resolve().parent
PRE = Path(os.environ.get("CELL_PRE_COPY",HERE.parent/"cell_v10b_pre_copy"))
sys.path.insert(0,str(PRE))
import observe
from observe import require, sha, short, V, PAUSES, RECOVER, catalog, artifacts, sources

spec = importlib.util.spec_from_file_location("pre_copy_checker",PRE/"verify.py")
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)
CONTINUE = ("active","deadline","storage-block","storage-observe","storage-rest","choice","prune","receive","reopen")
BRANCHES = ("paid","expiry")
INPUTS = ("prepare.py","observe.py","early.rs","pause.patch","verify.py")
PINS = "5022f2ac5b790933fb3d9de310bd8d070ed3d95b684cd3ba9fc5924f24143ae0"


def key(stage,step):
    return ("prefix-" if stage=="repair" else "term-")+step


def steps():
    for stage,flow in (("repair",RECOVER),("term",CONTINUE)):
        for step in flow:
            role = "close" if stage=="term" else "stop" if step in PAUSES else "ordinary"
            yield step,role,key(stage,step)


def original():
    data = (PRE/"records/metadata.json").read_bytes()
    require(sha(data)==PINS,"existing public prefix reference")
    z = json.loads(data)
    raw = (PRE/"records/repair.txt").read_bytes()
    require(sha(raw)==z["runs"]["repair"]["packed"],"public repair reference")
    return json.loads(zlib.decompress(base64.b64decode(raw.strip(),validate=True)))


def inputs(candidate):
    src = sources(candidate)
    src["early.rs"] = src["early.rs"].split(b"fn main() ->")[0]+(HERE/"close.rs").read_bytes()
    return src


def hashes(source):
    return {k:sha(v) for k,v in source.items()}


def codes():
    return {str(p.parent.name)+"/"+p.name:sha(p.read_bytes()) for p in
            [*(PRE/k for k in INPUTS),HERE/"close.rs",HERE/"close.py"]}


def prepare(a):
    candidate = a.candidate.resolve()
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=candidate,check=True)
    if a.reuse:
        meta = json.loads((a.common/"compiled.json").read_bytes())
    else:
        meta = observe.build(argparse.Namespace(candidate=candidate,work=a.common,cut=a.cut,
                                                deps=a.deps,cargo=a.cargo))
    ref = json.loads((PRE/"records/metadata.json").read_bytes())
    require(meta["candidate"]==catalog.provenance(candidate) and meta["sources"]==ref["sources"]
            and meta["drivers"]==ref["drivers"] and meta["build_inputs"]==hashes(sources(candidate)),
            "exact earlier stopping and unmodified resume drivers")
    for role,item in meta["builds"].items():
        require(sha((a.common/role).read_bytes())==item["binary"],"common executable")
    deps = a.deps.resolve()
    libs = artifacts(deps,a.cargo)
    require({k:sha(v.read_bytes()) for k,v in libs.items()}==meta["builds"]["ordinary"]["rlibs"],
            "unchanged settlement owner")
    src = inputs(candidate)
    work = a.work.resolve()
    if not a.reuse:
        work.mkdir(mode=0o700)
        for k,v in src.items():
            (work/k).write_bytes(v)
        cmd = ["rustc","--edition=2021","-Copt-level=1","-Ccodegen-units=1","-Cdebuginfo=0",
               "-Cstrip=debuginfo","-Coverflow-checks=yes","catalog.rs","-L",f"dependency={deps}","-o","close"]
        for k,v in sorted(libs.items()):
            cmd += ["--extern",f"{k}={v}"]
        subprocess.run(cmd,cwd=work,check=True)
    require(all((work/k).read_bytes()==v for k,v in src.items()),"actual local continuation source")
    return dict(prefix=meta,drivers=codes(),inputs=hashes(src),binary=sha((work/"close").read_bytes()),runs={})


def pack(out,arm,records):
    files = {}
    for group,keys in (("first",[k for k in records if k.startswith("prefix-") or k[5:] in CONTINUE[:5]]),
                       ("last",[key("term",k) for k in CONTINUE[5:]])):
        data = base64.b64encode(zlib.compress(short({k:records[k] for k in keys}).encode(),9))+b"\n"
        with (out/(arm+"-"+group+".txt")).open("xb") as f:
            f.write(data)
        files[group] = sha(data)
        print(arm,group,len(data),flush=True)
    return files


def trial(a,arm,ref):
    with tempfile.TemporaryDirectory(dir=a.temp) as tmp:
        root = Path(tmp)
        catalog.fixture(root)
        trace = []
        records = {}
        for step,role,name in steps():
            if role=="stop":
                shutil.rmtree(root/"seeds")
            if (root/"scratch").exists():
                shutil.rmtree(root/"scratch")
            (root/"scratch").mkdir()
            cmd = [a.work.resolve()/role,step,arm] if role=="close" else [a.common.resolve()/role,step]
            t = time.monotonic_ns()
            p = subprocess.run(cmd,cwd=root,timeout=265,stdout=subprocess.PIPE,check=True)
            us = (time.monotonic_ns()-t)//1000
            row = json.loads(p.stdout)
            print(arm,name,us,row["end"]["sequence"],row["end"]["balances"][0],flush=True)
            trace.append([name,role,us,p.returncode,sha(short(row).encode())])
            if role!="close":
                # Omit only entire unchanged fields after comparing this fresh receipt.
                require(set(row)==set(ref[step]),"same shape as validated control")
                records[name] = {k:v for k,v in row.items() if v!=ref[step][k]}
                if step=="repair":
                    require(row["repair"][0]=="New" and row["repair"][8][0],"original observed CPU")
                    (root/"new-repair.json").write_text(short(row["repair"]))
            else:
                records[name] = row
        return dict(phases=trace,files=pack(a.out,arm,records))


def run(a):
    ref = original()
    meta = prepare(a)
    a.out.mkdir(mode=0o700)
    for arm in BRANCHES:
        meta["runs"][arm] = trial(a,arm,ref)
    (a.out/"metadata.json").write_text(json.dumps(meta,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("candidate","common","deps","cut","work","out","temp"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--cargo",type=Path)
    p.add_argument("--reuse",action="store_true")
    run(p.parse_args())
