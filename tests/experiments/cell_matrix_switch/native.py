"""Generate or run a file-only Rust consumer on the public crate."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic_ns
from catalog import HERE,PUB,RUNS,catalog,pieces,check,sequence,command,expected


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def source():
    p = PUB/"probe.rs"
    check(sha(p)=="a616bfec3580520da7af35368cf8e968fc6aff77f9c1ca3d0522e81ebe053b57","original probe")
    raw = p.read_text()
    prefix = """use serde_json::{json, Value};
use sha2::{Digest, Sha512};
use std::{fs, io, path::Path, sync::atomic::AtomicBool, time::{Duration, Instant}};
use trnm_data_availability::cell::*;
"""
    return prefix+raw[raw.index("const RELEASE_BYTES:"):raw.index("    fn files(&self)")]+(
        "}\n"+raw[raw.index("fn typed("):raw.index("fn one(")]+(HERE/"observer.rs").read_text())


def run(args):
    cases = catalog()
    doc = {"probe":sha256(source().encode()).hexdigest(),"binary":sha(args.binary),"runs":{}}
    for label in RUNS:
        rows = []
        with TemporaryDirectory(dir=args.temp) as d:
            w = Path(d)
            (w/"payload").mkdir()
            (w/"receiver").mkdir()
            for v in ("P",RUNS[label]):
                for f in cases[v][0]:
                    for x in pieces(f["data"]):
                        (w/"payload"/sha256(x).hexdigest()).write_bytes(x)
            for v,indices,complete in sequence(label):
                message = command(cases,v,indices,complete)
                t = monotonic_ns()
                buf = subprocess.check_output([args.binary.resolve()],cwd=w,input=message,timeout=45)
                elapsed = monotonic_ns()-t
                report = json.loads(buf)
                check(report["typed"]==(expected(cases,v) if complete else None),"exact tensors")
                check(report["scan"]==([1,1573202,101] if complete else None),"content scan")
                rows.append([v,len(message),len(buf),elapsed,report])
        doc["runs"][label] = rows
        print(label,len(rows),flush=True)
    with args.out.open("x") as f:
        f.write(json.dumps(doc,sort_keys=True,separators=(",",":"))+"\n")


if __name__=="__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="command",required=True)
    emit = sub.add_parser("emit")
    emit.add_argument("out",type=Path)
    r = sub.add_parser("run")
    r.add_argument("binary",type=Path)
    r.add_argument("out",type=Path)
    r.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    args = p.parse_args()
    if args.command=="emit":
        with args.out.open("x") as f:
            f.write(source())
    else:
        run(args)
