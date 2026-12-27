"""Compile a local V11 libtest with archived release dependencies for a scoped replay."""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HEAD="66585be5b018df47fcc005ea9cb9ef544dd3e88d"
TREE="d21ed868cdca076817ba0cdb8f004fd1bcda58ed"
BASE="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
PRIOR="trnm_pon_node-14c8be264b67c89b"
IMAGE="189d5ba70f8dd19a593bb52800e69719ba1a72a9698f322b47875b6d28eabe44"
SCOPE="ingress::public_v3::request_observation::"


def check(ok,why):
    if not ok:
        raise ValueError(why)


def digest(file):
    with file.open("rb")as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def index(release):
    # Cargo's local fingerprints are join keys. Retain the content hashes separately.
    entries=collections.defaultdict(list)
    for path in sorted((release/".fingerprint").glob("*/lib-*")):
        if "." in path.name or path.stat().st_size!=16:
            continue
        crate=path.name[4:]
        item=release/"deps"/("lib"+crate+"-"+path.parent.name.split("-")[-1]+".rlib")
        if item.is_file():
            key=int.from_bytes(bytes.fromhex(path.read_text()),"little")
            entries[key,crate].append((item,path))
    before=release/"deps"/PRIOR
    check(digest(before)==IMAGE,"known prior executable")
    folder=release/".fingerprint"/("trnm-pon-node-"+PRIOR.split("-")[-1])
    path=folder/"test-lib-trnm_pon_node.json"
    old=json.loads(path.read_bytes())
    check(json.loads(old["features"])==["default"],"default")
    deps={}
    for _,k,_,v in old["deps"]:
        [(item,f)]=entries[v,k]
        deps[k]=(item,dict(name=item.name,fingerprint=f.read_text(),
                           sha256=digest(item),profile=json.loads(f.with_suffix(".json").read_bytes())["profile"]))
    check(len(deps)==len(old["deps"])==21,"direct externs")
    return deps,digest(path)


def run(root,release,out):
    def git(*args):
        return subprocess.check_output(["git",*args],cwd=root,text=True).strip()
    check(git("rev-parse","HEAD")==HEAD and git("rev-parse","HEAD^{tree}")==TREE and
          not git("status","--porcelain"),"clean V11")
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],check=True,cwd=root)
    check(git("rev-parse",BASE+":trillionnium/Cargo.lock")==git("rev-parse","HEAD:trillionnium/Cargo.lock"),
          "same lock")
    changed=git("diff","--name-only",BASE,"HEAD","--","trillionnium").splitlines()
    check(changed==["trillionnium/crates/trnm-pon-node/"+p for p in
          ("examples/support/distributed_source_inventory.rs","src/ingress/public_v3/request_observation.rs",
           "src/ingress/public_v3/request_observation_snapshot_tests.rs")],"other crates unchanged")
    pkg=root/"trillionnium/crates/trnm-pon-node"
    compiler=subprocess.check_output(["rustc","-Vv"],cwd=pkg,text=True)
    check(compiler.startswith("rustc 1.95.0 ")and "host: x86_64-unknown-linux-gnu"in compiler,"compiler")
    deps,previous=index(release)
    out.mkdir()
    flags=["--edition=2021","--crate-name","trnm_pon_node","--test","src/lib.rs",
           "--cfg",'feature="default"',"-C","opt-level=1","-C","debuginfo=0",
           "-C","overflow-checks=yes","-C","debug-assertions=yes"]
    binary=out/"v11-libtest"
    cmd=["rustc",*flags,"-L","dependency="+str(release/"deps"),"-o",str(binary)]
    for k,(p,row)in sorted(deps.items()):
        cmd+=["--extern",k+"="+str(p)]
    env=dict(os.environ,CARGO_MANIFEST_DIR=str(pkg),CARGO_PKG_VERSION="0.1.0",CARGO_PKG_NAME="trnm-pon-node")
    now=time.monotonic_ns()
    with (out/"build.log").open("xb")as f:
        task=subprocess.run(cmd,cwd=pkg,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=1400)
    elapsed=time.monotonic_ns()-now
    if task.returncode:
        print((out/"build.log").read_text()[-720:],file=sys.stderr)
        raise ValueError("rustc exit "+str(task.returncode))
    check((deps,previous)==index(release)and not git("status","--porcelain"),"stable inputs")
    registry=subprocess.check_output([binary,"--list","--format","terse"],cwd=pkg,text=True)
    (out/"names").write_text(registry)
    info=dict(base=BASE,head=HEAD,tree=TREE,flags=flags,compiler=compiler,elapsed_ns=elapsed,
              prior_image=IMAGE,source_fingerprint_sha256=previous,exit=task.returncode,
              dependencies={k:v for k,(_,v)in sorted(deps.items())},
              binary=digest(binary),registry=hashlib.sha256(registry.encode()).hexdigest(),
              listed=len(registry.splitlines()),cargo_build=False,production=False)
    (out/"build.json").write_text(json.dumps(info,sort_keys=True,indent=2)+"\n")
    print("compiled",info["binary"],info["listed"],elapsed,flush=True)
    print([x for x in registry.splitlines()if "registry_snapshot_does_not"in x],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkout",type=Path)
    p.add_argument("prior_release",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    run(a.checkout.resolve(),a.prior_release.resolve(),a.output.resolve())
