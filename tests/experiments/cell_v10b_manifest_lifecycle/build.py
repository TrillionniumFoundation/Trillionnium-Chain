"""Compile a fixed observer and a separate issuer using only the public V10b fixture."""
import argparse
from pathlib import Path
import json
import os
import subprocess
from hashlib import sha256
HERE=Path(__file__).resolve().parent
M15="trillionnium/crates/trnm-release-bundle/src/"
PATHS=[M15+p for p in ["pq_release.rs","pq_release/tests.rs","pq_release/current_tests.rs"]]+[
       "trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs",
       "trillionnium/crates/trnm-protocol/src/pq_frame.rs"]
NAMES={"trnm_release_bundle","trnm_crypto_primitives","trnm_protocol","hex","serde_json","zeroize"}
REV="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
STREAM="c1433fe11c7ae3ea5f9d9e94e0223995e845f4f63ecded6fbe045548cbbe92b2"


def check(ok,key):
    if not ok:
        raise ValueError(key)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(",",":")).encode()+b"\n"


def generated(tests):
    header=tests[tests.index("use trnm_crypto_primitives"):tests.index("#[path")].strip()
    fixture=tests[tests.index("struct Fixture"):tests.index("fn authority(")]
    sigs=tests[tests.index("fn signatures("):tests.index("fn metadata(")]
    return header+"\n"+fixture+sigs


def build(src,stream,deps,out):
    def command(*args):
        return subprocess.check_output(args,cwd=src,env=dict(os.environ,GIT_NO_LAZY_FETCH="1"))
    check(command("git","rev-parse","HEAD").decode().strip()==REV and
          not command("git","status","--porcelain"),"clean pinned tree")
    command("bash","scripts/project-preflight.sh","--audit")
    compiler=command("rustc","-V").decode().strip()
    check(compiler.startswith("rustc 1.95.0 ")and sha(stream)==STREAM,"development profile")
    for p in PATHS:
        check((src/p).read_bytes()==command("git","show","HEAD:"+p),"public source")
    libs={}
    for line in stream.read_text().splitlines():
        task=json.loads(line)
        if task["reason"]=="compiler-artifact" and task["target"]["name"]in NAMES:
            for path in map(Path,task["filenames"]):
                if path.suffix==".rlib" and path.parent==deps:
                    key=task["target"]["name"]
                    check(libs.setdefault(key,path)==path,"one Cargo library")
    check(set(libs)==NAMES,"all libraries")
    out.mkdir(mode=0o700)
    for k in ("consumer.rs","issue.rs"):
        (out/k).write_bytes((HERE/k).read_bytes())
    (out/"common.inc").write_text((HERE/"consumer.rs").read_text().split("\n",1)[1])
    (out/"fixtures.inc").write_text(generated((src/PATHS[1]).read_text()))
    meta=dict(compiler=compiler,cargo=sha(stream),source=REV,inputs={k:sha(src/k)for k in PATHS},
              libs={p.name:sha(p)for p in libs.values()},
              drivers={p.name:sha(p)for p in out.iterdir()},bins={})
    for name in ("consumer","issue"):
        cmd=["rustc","--edition=2021","-Copt-level=1","-Cstrip=debuginfo","-Ccodegen-units=1",
             "-Coverflow-checks=yes","-L",f"dependency={deps}",name+".rs","-o",name]
        if name=="issue":
            cmd.extend(["--cfg","issuer"])
        for k,path in sorted(libs.items()):
            cmd.extend(["--extern",f"{k}={path}"])
        subprocess.run(cmd,cwd=out,check=True)
        meta["bins"][name]=sha(out/name)
    (out/"build.json").write_bytes(encode(meta))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("source","stream","deps","build"):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    build(a.source.resolve(),a.stream,a.deps.resolve(),a.build.resolve())
