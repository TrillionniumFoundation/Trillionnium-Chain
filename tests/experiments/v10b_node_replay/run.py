"""Build one unchanged caller twice and run the two native test profiles in paired order."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
PIN="ddc9aa81692e491548cbe4dc0a5fb6982267a0b4515a658a18e40941b78d1d7b"
LIBS=("trnm_pon_node","trnm_protocol","trnm_crypto_primitives","trnm_mvcc_fee","hex","serde_json")
SCRIPTS=("run.py","observer.rs","transfers.rs","pins.json")
LABELS=("main","candidate")
FLAGS=["--edition=2021","-C","opt-level=2","-C","codegen-units=1","-C","debug-assertions=yes",
       "-C","overflow-checks=yes","-C","debuginfo=0"]
# A = main with one worker, B = candidate with one, C/D = corresponding eight.
ORDER=((0,1,3,2),(1,2,0,3),(2,3,1,0),(3,0,2,1))


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def compact(value):
    return (json.dumps(value,separators=(",",":"))+"\n").encode()


def sha(p):
    h=sha256()
    with p.open("rb") as f:
        while chunk:=f.read(1<<20):
            h.update(chunk)
    return h.hexdigest()


def sources():
    check(sha(HERE/"pins.json")==PIN,"pins")
    pins=json.loads((HERE/"pins.json").read_bytes())
    check(sha(HERE/"transfers.rs")==pins["fixture"],"original transfer helper")
    return pins


def preflight(root,pin):
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,check=True)
    for path,expected in pin["inputs"].items():
        check(sha(root/path)==expected,"changed input "+path)
    rev=subprocess.check_output(["git","rev-parse","HEAD","HEAD:trillionnium","HEAD:config"],
                                text=True,cwd=root).splitlines()
    check(rev==[pin["revision"],pin["trees"]["trillionnium"],pin["trees"]["config"]],"source revision")


def selected(stream,root):
    files={name:{} for name in LIBS}
    last=None
    for line in stream.read_bytes().splitlines():
        if not line.strip():
            continue
        item=last=json.loads(line)
        if item.get("reason")!="compiler-artifact" or item["profile"]["test"]:
            continue
        name=item["target"]["name"]
        if name in files:
            for raw in item["filenames"]:
                p=Path(raw)
                if p.suffix==".rlib" and p.is_file():
                    files[name][p.resolve()]=item
    check(last and last.get("reason")=="build-finished" and last.get("success") is True,"complete build")
    check(all(len(paths)==1 for paths in files.values()),"unique linked libraries required")
    libs={k:next(iter(v)) for k,v in files.items()}
    node=files["trnm_pon_node"][libs["trnm_pon_node"]]
    check(Path(node["manifest_path"]).resolve()==root/"trillionnium/crates/trnm-pon-node/Cargo.toml",
          "build belongs to checkout")
    deps=libs["trnm_protocol"].parent
    check(deps.name=="deps" and all(path.parent==deps or (name=="trnm_pon_node" and path.parent==deps.parent)
                                   for name,path in libs.items()),"shared dependency path")
    check(node["features"]==["default"],"default Node")
    profiles={k:v[libs[k]]["profile"] for k,v in files.items()}
    p=profiles["trnm_pon_node"]
    check(p["opt_level"]=="3" and p["debug_assertions"] and p["overflow_checks"] and
          p["debuginfo"]==0 and p["test"] is False,"test profile")
    return libs,deps,profiles


def plan(group):
    cycle=group//2
    batch=(64,256)[(group+cycle)%2]
    producer="legacy" if cycle in (0,3) else "authenticated"
    arms=ORDER[cycle]
    return [(LABELS[a%2],batch,1 if a<2 else 8,producer) for a in arms]


def build(root,stream,tmp,pin):
    preflight(root,pin)
    libs,deps,profiles=selected(stream,root)
    rustc=os.environ.get("RUSTC","rustc")
    version=subprocess.check_output([rustc,"--version"],cwd=root,text=True).strip()
    check(version.startswith("rustc 1.95.0 "),"Rust version")
    tmp.mkdir()
    for name in ("transfers.rs","observer.rs"):
        (tmp/name).write_bytes((HERE/name).read_bytes())
    exe=tmp/"observe"
    cmd=[rustc,*FLAGS,"-L","dependency="+str(deps)]
    for name,path in libs.items():
        cmd+=["--extern",f"{name}={path}"]
    subprocess.run([*cmd,"observer.rs","-o",exe],cwd=tmp,check=True)
    meta=dict(revision=pin["revision"],cargo_json=sha(stream),binary=sha(exe),rustc=version,
              linked={k:sha(p) for k,p in libs.items()},profiles=profiles)
    return exe,meta,libs


def run(args):
    check(sys.platform=="linux","Linux")
    out=args.out.resolve()
    pins=sources()
    roots={name:getattr(args,name+"_root").resolve() for name in LABELS}
    streams={name:getattr(args,name+"_cargo_json").resolve() for name in LABELS}
    scripts={k:sha(HERE/k) for k in SCRIPTS}
    meta=dict(flags=FLAGS,scripts=scripts,builds={},runs=[])
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="chain-pair-") as w:
        tmp=Path(w)
        exes={}
        artifacts={}
        for name in LABELS:
            exes[name],meta["builds"][name],artifacts[name]=build(roots[name],streams[name],tmp/name,pins[name])
        a,b=(meta["builds"][k] for k in LABELS)
        check(a["profiles"]==b["profiles"] and a["rustc"]==b["rustc"],"paired toolchain and profiles")
        check(artifacts["main"]["trnm_protocol"].parent!=artifacts["candidate"]["trnm_protocol"].parent,
              "separate targets")
        expected={}
        for g in range(8):
            samples=[]
            for name,batch,workers,owner in plan(g):
                check(sha(exes[name])==meta["builds"][name]["binary"],"executable changed")
                with tempfile.TemporaryDirectory(dir=tmp) as db:
                    before=resource.getrusage(resource.RUSAGE_CHILDREN)
                    started=time.perf_counter_ns()
                    proc=subprocess.run([exes[name],str(batch),str(workers),owner],cwd=db,capture_output=True,
                        stdin=subprocess.DEVNULL,timeout=300,env={"LANG":"C","TMPDIR":db,"RAYON_NUM_THREADS":"2"})
                    wall=time.perf_counter_ns()-started
                    after=resource.getrusage(resource.RUSAGE_CHILDREN)
                cpu=round(1e9*(after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime))
                if proc.stderr:
                    sys.stderr.buffer.write(proc.stderr)
                check(proc.returncode==0 and not proc.stderr,"native execution")
                obj=json.loads(proc.stdout)
                check(compact(obj)==proc.stdout and list(obj)==["history","sample"],"exact stdout")
                history,sample=obj["history"],obj["sample"]
                check(history["batch"]==batch and sample["workers"]==workers and sample["producer"]==owner
                      and sample["confirmed"]==10*batch,"trial fields")
                if batch not in expected:
                    expected[batch]=history
                    (out/f"history-{batch}.json").write_bytes(compact(history))
                check(compact(expected[batch])==compact(history),"identical packet, state and observation evidence")
                samples.append(sample)
                meta["runs"].append(dict(group=g,name=name,batch=batch,workers=workers,producer=owner,
                                          stdout=sha256(proc.stdout).hexdigest(),wall_ns=wall,cpu_ns=cpu,
                                          exit=0,stderr_bytes=0))
                print(g,name,batch,workers,owner,round(wall/1e9,3),flush=True)
            (out/f"group-{g}.json").write_bytes(compact(samples))
        for name in LABELS:
            preflight(roots[name],pins[name])
            check({k:sha(p) for k,p in artifacts[name].items()}==meta["builds"][name]["linked"],
                  "unchanged linked libraries")
        check(scripts=={k:sha(HERE/k) for k in SCRIPTS},"observer changed")
        (out/"receipt.json").write_bytes(compact(meta))
        print("recorded",len(meta["runs"]),"replays",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for label in LABELS:
        parser.add_argument("--"+label+"-root",type=Path,required=True)
        parser.add_argument("--"+label+"-cargo-json",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    run(parser.parse_args())
