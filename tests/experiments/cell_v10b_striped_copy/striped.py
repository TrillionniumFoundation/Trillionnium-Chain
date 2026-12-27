"""Consume exact returned envelopes with a clean native cache per placement."""
import argparse
import hashlib
from itertools import combinations
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from site_files import validate, sha, require, items

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/"cell_v10b_passive_replica"
V = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
NAMES = {"trnm_data_availability", "hex", "serde_json"}


def compact(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()+b"\n"


def file_sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def build(root, log, deps, build_dir):
    def command(*cmd):
        return subprocess.check_output(cmd,cwd=root,env=dict(os.environ,GIT_NO_LAZY_FETCH="1"))
    require(command("git","rev-parse","HEAD").decode().strip()==V and
            not command("git","status","--porcelain"),"clean pinned checkout")
    command("bash","scripts/project-preflight.sh","--audit")
    rust = command("rustc","--version").decode().strip()
    require(rust.startswith("rustc 1.95.0 "),"compiler")
    sources = {}
    for name in ("erasure.rs","erasure/provider.rs","erasure/retained_plan.rs",
                 "erasure/retained_plan/file.rs","erasure/custody.rs","version_content.rs",
                 "version_content_closure_v3.rs"):
        n = "trillionnium/crates/trnm-data-availability/src/cell/"+name
        data = (root/n).read_bytes()
        require(data==command("git","show","HEAD:"+n),"tracked "+n)
        sources[name]=sha(data)
    libs={}
    for line in log.read_text().splitlines():
        item=json.loads(line)
        if item["reason"]=="compiler-artifact" and item["target"]["name"] in NAMES:
            for path in map(Path,item["filenames"]):
                if path.parent.resolve()==deps and path.suffix==".rlib":
                    key=item["target"]["name"]
                    require(libs.setdefault(key,path)==path,"unique library")
    require(set(libs)==NAMES,"receiver libraries")
    b=build_dir.resolve()
    b.mkdir(mode=0o700)
    (b/"receiver.rs").write_bytes((BASE/"receiver.rs").read_bytes())
    cmd=["rustc","--edition=2021","-Copt-level=1","-Cstrip=debuginfo","-Ccodegen-units=1",
         "-Coverflow-checks=yes","-L",f"dependency={deps}","receiver.rs","-o","consumer"]
    for key,path in sorted(libs.items()):
        cmd+=["--extern",f"{key}={path}"]
    subprocess.run(cmd,cwd=b,check=True)
    info=dict(receiver=V,compiler=rust,sources=sources,cargo=file_sha(log),
              library={f.name:file_sha(f)for f in libs.values()},
              driver=file_sha(b/"receiver.rs"),binary=file_sha(b/"consumer"))
    (b/"build.json").write_bytes(compact(info))


def routes(reverse):
    for selected in combinations(range(6),4):
        order=sorted(set(i//2 for i in selected),reverse=reverse)
        yield "".join(map(str,selected)),[(i,"".join(str(s)for s in selected if s//2==i)) for i in order]


def gather(folder, inv):
    objects={}
    reports=[]
    for site in range(3):
        for mode in range(3):
            names=items(site)
            requested=names if mode==2 else [names[mode]]
            raw=(folder/f"response-{site}-{mode}.json").read_bytes()
            row=json.loads(raw)
            require(raw==compact(row) and sorted(row)==["data","requested","site","stored"] and
                    row["site"]==site and row["stored"]==names and
                    row["requested"]==sorted(row["data"])==requested,"request and response")
            digits="".join(n[1] for n in requested)
            objects[digits]={n:validate(n,row["data"][n],inv) for n in requested}
            reports.append([site,digits,len(raw),sha(raw)])
    return objects,reports


def run(b,folder,reverse,tmp,out):
    info=json.loads((b/"build.json").read_bytes())
    exe=b/"consumer"
    require(file_sha(exe)==info["binary"] and info["driver"]==file_sha(BASE/"receiver.rs"),"receiver")
    owner=(BASE/"owner.json").read_bytes()
    inv=json.loads(owner)["inventory"]
    data,reports=gather(folder,inv)
    summary=dict(build=info,owner=sha(owner),responses=reports,reverse=reverse,cases=[])
    for wanted,sequence in routes(reverse):
        steps=[]
        with tempfile.TemporaryDirectory(dir=tmp) as path:
            d=Path(path)
            (d/"owner.json").write_bytes(owner)
            for name in ["plan-7.crp1","parent","packed"]:
                text=(BASE/"objects"/(name+".txt")).read_bytes().decode("ascii")
                (d/name).write_bytes(validate(name,text,inv))
            held=""
            def observe(action,which):
                require(not (d/"receiver.sqlite").exists(),"cold owner")
                start=time.monotonic_ns()
                result=subprocess.run([exe,action,which],cwd=d,stdout=subprocess.PIPE,timeout=125,check=True)
                ns=time.monotonic_ns()-start
                row=json.loads(result.stdout)
                require(row["plan"]==json.loads(owner)["plan"],"plan")
                steps.append([action,which,ns,row["record"]])
            for site,digits in sequence:
                for name,payload in data[digits].items():
                    with (d/name).open("xb") as f:
                        f.write(payload)
                observe("ingest",digits)
                for name in data[digits]:
                    (d/name).unlink()
                held="".join(sorted(held+digits))
                observe("restore",held)
                require((steps[-1][-1]["lineage"] is not None)==(held==wanted),"defer or restore")
            require(held==wanted,"complete subset")
        summary["cases"].append([wanted,steps])
        print(wanted,len(steps),steps[-1][2],flush=True)
    with out.open("xb") as f:
        f.write(compact(summary))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    cmd=p.add_subparsers(dest="action",required=True)
    make=cmd.add_parser("build")
    for name in ("checkout","cargo","deps","build"):
        make.add_argument(name,type=Path)
    consume=cmd.add_parser("run")
    for name in ("build","inbox","temp","output"):
        consume.add_argument(name,type=Path)
    consume.add_argument("--reverse",action="store_true")
    a=p.parse_args()
    if a.action=="build":
        build(a.checkout.resolve(),a.cargo.resolve(),a.deps.resolve(),a.build)
    else:
        run(a.build.resolve(),a.inbox,a.reverse,a.temp,a.output)
