"""Prepare an intentionally incomplete public receiver. Complete it via one pinned response."""
import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zlib

HERE = Path(__file__).resolve().parent
WRITER = Path(os.environ.get("CELL_WRITER",HERE.parent/"cell_v10b_writer_reopen"))
sys.path.insert(0,str(WRITER))
import build
import disk
from build import sha, require, encode, SOURCE, BUNDLE

BASE = "b22ac9720fa1d212e5695f62b398244266c563479ab92f511a24697dc0df379b"
PLAN = "c07e4f3f20a839649c89c02d9c5445ac17fed570794fd9189e6f031f47de314f"
SELECTED = (0,1,4,5)
ORDER = [s*13+j for s in SELECTED for j in range(13)]
KEY = dict(generation=7,plan=PLAN,chunk=0,slot=0,bytes=96)


def source():
    # All edits select application inputs in the earlier standalone driver.
    s = (WRITER/"inspector.rs").read_bytes()
    require(sha(s)==BASE,"public driver")
    t = s.decode()
    for old,new in [
        ("current_height: 20,", "current_height: 22,"),
        ('let data = &input[offset..offset + n];',
         '''let action=std::env::args().nth(1).unwrap();
            if action=="partial" && s==0 && j==0 { assert_eq!(n,96); continue; }
            if action=="one" && (s!=0 || j!=0) { continue; }
            let data = &input[offset..offset + n];'''),
        ('"ingest" | "resume" => ingest','"partial" | "one" => ingest')]:
        require(t.count(old)==1,"unique original site")
        t = t.replace(old,new)
    return t.encode()


def libraries(base):
    base = base.resolve()
    meta = json.loads((base/"build.json").read_bytes())
    build.sources(None,base,True)
    require(meta["source"]==SOURCE and meta["projection"]==BUNDLE and meta["driver"]==BASE,
            "exact earlier local public projection")
    deps = base/"target/release/deps"
    libs = {}
    for line in (base/"libs.jsonl").read_text().splitlines():
        obj = json.loads(line)
        if obj["reason"]!="compiler-artifact" or obj["target"]["name"] not in meta["libs"]:
            continue
        for p in map(Path,obj["filenames"]):
            if p.parent.resolve() in (deps,deps.parent) and p.suffix==".rlib":
                require(libs.setdefault(obj["target"]["name"],p)==p,"one release input")
    require(set(libs)=={"hex","serde_json","trnm_data_availability"} and
            {k:sha(p.read_bytes()) for k,p in libs.items()}==meta["libs"],"actual public M09 libraries")
    return deps,libs,meta


def compile_driver(a):
    deps,libs,meta = libraries(a.base)
    src = source()
    a.work.mkdir(mode=0o700)
    (a.work/"reader.rs").write_bytes(src)
    compiler = subprocess.check_output(["rustc","--version"],text=True).strip()
    require(compiler==meta["compiler"] and compiler.startswith("rustc 1.95.0 "),"toolchain")
    cmd = ["rustc","--edition=2021","-Copt-level=1","-Cstrip=debuginfo","-Ccodegen-units=1",
           "-Coverflow-checks=yes","-L",f"dependency={deps}",a.work/"reader.rs","-o",a.work/"reader"]
    for k,v in sorted(libs.items()):
        cmd += ["--extern",f"{k}={v}"]
    subprocess.run(cmd,check=True)
    return dict(build=meta,adapter=sha(src),script=sha((HERE/"desktop.py").read_bytes()),
                binary=sha((a.work/"reader").read_bytes()),runs=[])


def call(a,doc,stage,chosen):
    t = time.monotonic_ns()
    cmd = [(a.work/"reader").resolve(),stage,chosen]
    p = subprocess.run(cmd,cwd=a.cache,stdout=subprocess.PIPE,timeout=130,check=True)
    us = (time.monotonic_ns()-t)//1000
    lines = [json.loads(x) for x in p.stdout.splitlines()]
    require(lines[-1]["plan"]==PLAN,"same native CRP1 commitment")
    row = lines[-1]["record"]
    sync = None
    if stage in ("partial","one","restore"):
        sync = disk.sync(a.cache/("receiver.sqlite" if stage=="restore" else "cache.sqlite"))
    doc["runs"].append([stage,chosen,us,p.returncode,sync,lines])
    return row


def write(path,data):
    with path.open("xb") as out:
        out.write(data)


def issue(a):
    doc = compile_driver(a)
    a.cache.mkdir(mode=0o700)
    # Existing parent/child controls are retained untouched in the public inbox.
    raw,pin = disk.inputs(a.inbox)
    require(pin==PLAN,"immutable package")
    for name in ("owner.json","plan-7.crp1","parent","packed"):
        write(a.cache/name,raw[name])
    doc["metadata"] = sum((a.cache/k).stat().st_size for k in ("owner.json","plan-7.crp1","parent","packed"))
    for s in SELECTED:
        k = "s"+str(s)
        write(a.cache/k,raw[k][96:] if not s else raw[k])
    del raw
    row = call(a,doc,"partial","0145")
    for s in SELECTED:
        (a.cache/("s"+str(s))).rename(a.cache/("withheld-input-"+str(s)))
    inv = call(a,doc,"inspect","")
    require(row["before"]==[0,0,0] and inv["verified"]==ORDER[1:] and inv["partial"]==[],
            "exact one-slot shortfall")
    hold = call(a,doc,"restore","145")
    require(hold["lineage"] is None and hold["available"]==[12,13,0,0,13,13] and
            not (a.cache/"receiver.sqlite").exists(),"no complete lineage requested yet")
    request = encode(KEY)+b"\n"
    doc["request"] = [len(request),sha(request)]
    write(a.work/"waiting.json",encode(doc))
    write(a.work/"request.json",request)


def complete(a):
    doc = json.loads((a.work/"waiting.json").read_bytes())
    require(sha((a.work/"reader").read_bytes())==doc["binary"],"same receiver")
    body = a.answer.read_bytes()
    answer = json.loads(body)
    require(body==encode(answer)+b"\n" and answer[:5]==[7,22,PLAN,0,0],"requested response")
    shard = bytes.fromhex(answer[6])
    require(len(shard)==96 and answer[5][2][0]=="verified","selected response")
    doc["answer"] = [len(body),sha(body)]
    before = call(a,doc,"inspect","")
    require(before["verified"]==ORDER[1:],"same reopened incomplete cache")
    write(a.cache/"s0",shard)
    call(a,doc,"one","0")
    (a.cache/"s0").rename(a.cache/"received-slot")
    inv = call(a,doc,"inspect","")
    require(inv["verified"]==ORDER and not inv["partial"],"all four inputs per binding")
    ready = call(a,doc,"restore","0145")
    again = call(a,doc,"reopen","0145")
    require(ready["lineage"]==again["lineage"] and again["lineage"][1]==22,"reopened TCV3")
    write(a.out,encode(doc)+b"\n")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("issue","complete"))
    for name in ("work","cache","base","inbox","answer","out"):
        p.add_argument("--"+name,type=Path)
    args = p.parse_args()
    (issue if args.action=="issue" else complete)(args)
