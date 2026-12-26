"""Prepare a private build copy of the public candidate, with two observation cuts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
V = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
BASE = "trillionnium/crates/trnm-pon-node/src/store/storage_service/"
PINS = {
    "shard.rs": "6d5ed788928927bce0aaad7a6292ea0fc74d3740c8eee96c445fbbfe4553726d",
    "version.rs": "3c39464b2754e3ea5fac754694abf96a89725372d7c1e1c6c3266578b62e33c9",
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def require(v,label):
    if not v:
        raise ValueError(label)


def build(root,work):
    env = dict(os.environ,GIT_NO_LAZY_FETCH="1",CARGO_BUILD_JOBS="1",CARGO_NET_OFFLINE="true",
               CARGO_PROFILE_DEV_DEBUG="0",CARGO_INCREMENTAL="0")
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,env=env,check=True)
    require(subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,env=env,text=True).strip()==V,"revision")
    compiler = subprocess.check_output(["rustc","--version"],text=True).strip()
    require(compiler.startswith("rustc 1.95.0 "),"compiler")
    work.mkdir(mode=0o700)
    tree = work/"tree"
    tree.mkdir(mode=0o700)
    paths = subprocess.check_output(["git","ls-tree","-r","HEAD","trillionnium","config"],
                                    cwd=root,env=env,text=True).splitlines()
    for entry in paths:
        spec,path = entry.split("\t")
        mode,kind,oid = spec.split()
        require(mode in ("100644","100755") and kind=="blob" and not (root/path).is_symlink(), "file")
        data = (root/path).read_bytes()
        header = b"blob "+str(len(data)).encode()+b"\0"
        require(hashlib.sha1(header+data).hexdigest()==oid,"public snapshot "+path)
        out = tree/path
        out.parent.mkdir(parents=True,exist_ok=True)
        out.write_bytes(data)
    for name,pin in PINS.items():
        require(sha((tree/BASE/name).read_bytes())==pin,"candidate source")
    subprocess.run(["patch","--batch","--fuzz=0","-p1","-i",HERE/"pause.patch"],cwd=tree,check=True)
    with (work/"artifacts.jsonl").open("xb") as out:
        subprocess.run(["cargo","build","--locked","--offline","-j1","-p","trnm-pon-node","--lib",
                        "--target-dir",work/"target","--message-format=json-render-diagnostics"],
                       env=env,cwd=tree/"trillionnium",stdout=out,check=True)
    report = dict(revision=V,count=len(paths),rustc=compiler,patch=sha((HERE/"pause.patch").read_bytes()),source=PINS,
                  changed={n:sha((tree/BASE/n).read_bytes()) for n in PINS},
                  lock=sha((tree/"trillionnium/Cargo.lock").read_bytes()))
    (work/"source.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--work",type=Path,required=True)
    args=p.parse_args()
    build(args.candidate.resolve(),args.work.resolve())
