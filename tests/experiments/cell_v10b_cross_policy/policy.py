"""Local CPV4 lifecycle controls using a completed two-machine receiver copy."""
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

HERE = Path(__file__).resolve().parent
TERM = Path(os.environ.get("CELL_CROSS_TERM",HERE.parent/"cell_v10b_cross_term"))
EXPERIMENTS = Path(os.environ.get("CELL_EXPERIMENTS",HERE.parent))
sys.path.insert(0,str(TERM))
import client
from build import encode, sha, require

ISSUER = EXPERIMENTS/"cell_dht_cpv4_authorization/authorization.rs"
BASE = "406108920c615b1146a2f293c2304f62e2bf86232a2537acfd63cafeffd1bb42"
DEPS = {"getrandom","hex","trnm_crypto_primitives","trnm_protocol","trnm_data_availability","serde_json","zeroize"}
EVENTS = [
    ("a",1,91,115,False),
    ("b",2,98,101,False),
    ("b",3,101,109,False),
    ("b",4,103,109,True),
]


def source():
    raw = ISSUER.read_bytes()
    require(sha(raw)==BASE,"public dev issuer")
    existing = raw.decode()
    # Keep the public, transient standard signer. Only the development times and
    # statements vary. No keys are imported from the node or a prior run.
    body = existing[existing.index("const NETWORK:"):existing.index("fn loader(")]
    i = body.index('    for (name, sequence')
    j = body.index('        let statement',i)
    tuples = ",\n".join(f'        ("{k}", {n}, {t0}, {t1}, {str(w).lower()})' for k,n,t0,t1,w in EVENTS)
    body = (body[:i]+'    for (name, sequence, issued_at, expires_at, withdrawn) in [\n'+
            tuples+'\n    ] {\n'+body[j:]).replace("not_before: 100,","not_before: 90,")
    pre = client.source()
    require(sha(pre)=="f46b3ed4875d3ca1fdd58ce714f94dbe2b38d7e5aaf12b8b6f6e25c41fe49661","earlier reader")
    head = pre.split(b"fn main()")[0]
    imports = b"""use trnm_data_availability::cell::pq::*;
use trnm_crypto_primitives::pq_auth::PqNativeSigningKey;
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
use zeroize::Zeroizing;
use std::io::Write;
"""
    return head+imports+body.encode()+(HERE/"policy.rs").read_bytes()


def release(base):
    deps,base_libs,build = client.desktop.libraries(base)
    libs = dict(base_libs)
    for line in (base/"libs.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["reason"]!="compiler-artifact" or r["target"]["name"] not in DEPS:
            continue
        k = r["target"]["name"]
        if k=="getrandom" and "0.2." not in r["package_id"]:
            continue
        for p in map(Path,r["filenames"]):
            if p.parent.resolve() in (deps,deps.parent) and p.suffix==".rlib":
                require(libs.setdefault(k,p)==p,"one matching release input")
    require(set(libs)==DEPS,"pinned dependency set")
    return deps,libs,build


def build(base,work):
    deps,libs,meta = release(base)
    work.mkdir(mode=0o700)
    code = source()
    (work/"program.rs").write_bytes(code)
    require(subprocess.check_output(["rustc","--version"],text=True).strip()==meta["compiler"],"Rust")
    cmd = ["rustc","--edition=2021","-Copt-level=1","-Cstrip=debuginfo","-Ccodegen-units=1",
           "-Coverflow-checks=yes","-L",f"dependency={deps}",work/"program.rs","-o",work/"program"]
    for k,v in sorted(libs.items()):
        cmd += ["--extern",f"{k}={v}"]
    subprocess.run(cmd,check=True)
    record = dict(base=meta,libraries={k:sha(p.read_bytes()) for k,p in libs.items()},
                  program=sha(code),binary=sha((work/"program").read_bytes()))
    (work/"build.json").write_bytes(encode(record))


# Each pair of clocks is monotone. Time is independent of the selected block.
# The old statement naturally expires before receipt of the new signed one.
CALLS = [
    (7,99,97,2),(8,99,97,2),
    (7,99,98,2),(8,99,98,2),
    (7,99,100,2),(8,99,100,2),
    (7,100,100,2),(8,100,100,2),
    (8,100,101,2),(8,100,101,3),
    (8,101,102,3),(8,102,103,4),
    (8,109,104,4),(8,110,104,4),
]


def run(a):
    if not a.reuse:
        build(a.base,a.work)
    entry = json.loads((a.work/"build.json").read_bytes())
    binary = (a.work/"program").resolve()
    require(sha(source())==entry["program"] and sha(binary.read_bytes())==entry["binary"],"local program")
    log = dict(entry=entry,files={},controller=sha((HERE/"policy.py").read_bytes()),rounds=[])
    for turn in range(2):
        with tempfile.TemporaryDirectory(dir=a.temp) as td:
            path = Path(td)
            # Local public payloads only. The active issuer receives no key input.
            for name in ("parent","packed","owner7.json","owner8.json","plan-7.crp1","plan-8.crp1",
                         "cache.sqlite","cache.sqlite-wal","receiver.sqlite","receiver.sqlite-wal"):
                folder = a.cache if not name.startswith("receiver.") else a.cache/"copies-8-99"
                src = folder/name
                if name.endswith("-wal") and not src.exists():
                    continue
                shutil.copyfile(src,path/name)
                item = [(path/name).stat().st_size,sha((path/name).read_bytes())]
                require(log["files"].setdefault(name,item)==item,"same application inputs")
            round_log = []
            for arg in [("issue",),*(("read",*job) for job in CALLS)]:
                started = time.monotonic_ns()
                proc = subprocess.run([binary,*map(str,arg)],cwd=path,stdout=subprocess.PIPE,timeout=130,check=True)
                us = (time.monotonic_ns()-started)//1000
                lines = [json.loads(x) for x in proc.stdout.splitlines()]
                row = lines[-1]
                output = []
                for label in ("parent","packed"):
                    if "typed" in row:
                        x = (path/(label+".input")).read_bytes()
                        y = (path/(label+".output")).read_bytes()
                        require(len(x)==len(y)==61432,"complete output")
                        output.append([sha(x),sha(y)])
                        for suffix in ("input","output"):
                            (path/(label+"."+suffix)).unlink()
                    else:
                        require(not any((path/(label+"."+s)).exists() for s in ("input","output")),
                                "no unapproved output")
                round_log.append([list(arg),us,proc.returncode,lines,output])
                print(turn,arg,row.get("term"),row.get("reason"),len(output),flush=True)
            log["rounds"].append(round_log)
    with a.out.open("xb") as out:
        out.write(base64.b64encode(zlib.compress(encode(log),9))+b"\n")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("base","work","cache","temp","out"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--reuse",action="store_true")
    run(p.parse_args())
