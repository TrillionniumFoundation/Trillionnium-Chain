"""Owner-window checks, resident model consumption and controlled one-shard handoff."""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import zlib

HERE = Path(__file__).resolve().parent
PRE = Path(os.environ.get("CELL_HEIGHT_READS",HERE.parent/"cell_v10b_height_reads"))
sys.path.insert(0,str(PRE))
import desktop
from build import sha, require, encode
from disk import inputs, sync

PLAN = "5768897e3bd6c2a48fe6e165f8e8e7b775a0b5ba0e4f2e773fa27c944c7b0448"
RETAINED = "56cffe72ff528862b34ca7f01ad6abc67d6bfbc64584f4e86e806363354dc32354039e1a831f84278c766b0f6e6386e7c833bfddf217244b4803e03dd6b4088e"
TYPED = ["55f04fa405d735e87bbf742afc4c7da7b679ae26094ccaf62a4e547863380b77",
         "f26a138cdb937e7bcc67c730f1664dc2902e7081d4a976eb345b5b516d8e679b"]
MASK = (0,1,4,5)


def source():
    raw = desktop.source()
    require(sha(raw)=="6811231ccf7c7dcb1fd45ad6d014798720be7d27a50df17e41891ffc4fd740ed","known helper")
    body = raw.split(b"fn main() ->")[0].decode()
    for old,new in [("cold: bool,","cold: bool, h: u64,"),
                    ("retain_from_height: 20,","retain_from_height: plan.retain_from_height(),"),
                    ("retain_until_height: 100,","retain_until_height: plan.retain_until_height(),"),
                    ("current_height: 22,","current_height: h,"),
                    ("required_until_height: 100,","required_until_height: h+1,")]:
        require(body.count(old)==1,"unique helper field")
        body = body.replace(old,new)
    return body.encode()+(HERE/"reader.rs").read_bytes()


def build(base,work):
    deps,libs,meta = desktop.libraries(base)
    work.mkdir(mode=0o700)
    src = source()
    (work/"reader.rs").write_bytes(src)
    require(subprocess.check_output(["rustc","--version"],text=True).strip()==meta["compiler"],"Rust")
    cmd = ["rustc","--edition=2021","-Copt-level=1","-Cstrip=debuginfo","-Ccodegen-units=1",
           "-Coverflow-checks=yes","-L",f"dependency={deps}",work/"reader.rs","-o",work/"reader"]
    for k,v in sorted(libs.items()):
        cmd += ["--extern",f"{k}={v}"]
    subprocess.run(cmd,check=True)
    evidence = dict(build=meta,source=sha(src),binary=sha((work/"reader").read_bytes()))
    (work/"build.json").write_bytes(encode(evidence))


def issue_files(inbox):
    # Fixture preparation is separate from the release reader.
    raw,plan = inputs(inbox)
    require(plan==desktop.PLAN,"original roster")
    return raw


def phase(a,doc,branch,step,g,h):
    root = a.state/branch
    binary = a.work/"reader"
    started = time.monotonic_ns()
    p = subprocess.run([binary.resolve(),step,str(g),str(h)],cwd=root,timeout=125,
                       check=True,stdout=subprocess.PIPE)
    us = (time.monotonic_ns()-started)//1000
    lines = [json.loads(x) for x in p.stdout.splitlines()]
    row = lines[-1]
    elapsed = None
    output = None
    if step in ("one","partial"):
        elapsed = sync(root/"cache.sqlite")
    if row["decision"]=="current" and step in ("load","reopen"):
        if step=="load":
            elapsed = sync(root/"receiver.sqlite")
        output = []
        for label in ("parent","packed"):
            x = (root/(label+".input")).read_bytes()
            y = (root/(label+".output")).read_bytes()
            require(len(x)==len(y)==61432,"complete tensors")
            output.append([sha(x),sha(y)])
            for ext in ("input","output"):
                (root/(label+"."+ext)).unlink()
    doc["runs"].append([branch,step,g,h,us,p.returncode,elapsed,lines,output])
    print(branch,step,g,h,row["decision"],us,flush=True)
    return row


def build_evidence(a):
    rec = json.loads((a.work/"build.json").read_bytes())
    require(rec["source"]==sha(source()) and rec["binary"]==sha((a.work/"reader").read_bytes()),
            "same receiver")
    return rec


def select(a):
    msg = json.loads(a.offer.read_bytes())
    plan = zlib.decompress(base64.b64decode(msg["payload"],validate=True))
    require(msg==dict(generation=8,plan=PLAN,retained=RETAINED,start=98,until=110,at=99,
                    bytes=len(plan),sha256=sha(plan),payload=msg["payload"]) and len(plan)==148795,
            "known retained set")
    require(sha(plan)=="fd54d907c1b8ade1324c32cadb91435d1d06ff23c544f2c84c30c9b48a1647ce",
            "exact uncompressed CRP1")
    return plan


def issue(a):
    if not a.reuse:
        build(a.base,a.work)
    rec = build_evidence(a)
    plan = select(a)
    doc = dict(driver=rec,offer=sha(a.offer.read_bytes()),controller=sha((HERE/"client.py").read_bytes()),
               mode="copy" if a.previous else "regenerated",runs=[])
    raw = issue_files(a.inbox)
    a.state.mkdir(mode=0o700)
    for label in ("full","short"):
        d = a.state/label
        d.mkdir(mode=0o700)
        for f in ("parent","packed","plan-7.crp1"):
            (d/f).write_bytes(raw[f])
        (d/"plan-8.crp1").write_bytes(plan)
        owner = json.loads(raw["owner.json"])
        owner["typed"] = TYPED
        (d/"owner7.json").write_bytes(encode(owner))
        # Receiver configuration selects a prior-trusted view independently.
        owner.update(plan=PLAN,retained=RETAINED)
        (d/"owner8.json").write_bytes(encode(owner))
        if label=="short":
            for i in MASK:
                (d/f"s{i}").write_bytes(raw[f"s{i}"][96:] if i==0 else raw[f"s{i}"])
        elif a.previous:
            copies = []
            for name in ("cache.sqlite","cache.sqlite-wal"):
                path = a.previous/name
                if path.exists():
                    shutil.copyfile(path,d/name)
                    copies.append([name,path.stat().st_size,sha(path.read_bytes())])
            doc["copies"] = copies
        else:
            for i in MASK:
                (d/f"s{i}").write_bytes(raw[f"s{i}"][96:] if i==0 else raw[f"s{i}"])
            phase(a,doc,label,"partial",7,22)
            (d/"s0").write_bytes(raw["s0"][:96])
            phase(a,doc,label,"one",7,22)
    del raw
    phase(a,doc,"full","inspect",7,98)
    phase(a,doc,"full","inspect",8,98)
    level = phase(a,doc,"short","partial",8,99)
    require(level["ingest"]["after"]==[152689,51,51],"one missing input staged")
    row = phase(a,doc,"short","inspect",8,99)
    require(row["inventory"]["verified"]==desktop.ORDER[1:],"same missing descriptor")
    request = dict(generation=8,plan=PLAN,chunk=0,slot=0,operation=row["slot"],bytes=96)
    payload = encode(request)+b"\n"
    doc["request"] = sha(payload)
    with (a.work/"request.json").open("xb") as f:
        f.write(payload)
    (a.work/"pending.json").write_bytes(encode(doc))


def finish(a):
    doc = json.loads((a.work/"pending.json").read_bytes())
    require(doc["driver"]==build_evidence(a) and doc["controller"]==sha((HERE/"client.py").read_bytes()),
            "unchanged receiver")
    request = json.loads((a.work/"request.json").read_bytes())
    answer = json.loads(a.response.read_bytes())
    require(answer[:6]==[8,99,PLAN,0,0,request["operation"]] and len(bytes.fromhex(answer[7]))==96,
            "requested renewal shard")
    d = a.state/"short"
    (d/"s0").rename(d/"prior-0")
    (d/"s0").write_bytes(bytes.fromhex(answer[7]))
    doc["response"] = sha(a.response.read_bytes())
    phase(a,doc,"short","inspect",8,99)
    phase(a,doc,"short","one",8,99)
    for g in (7,8):
        row = phase(a,doc,"short","inspect",g,99)
        require(row["inventory"]["verified"]==desktop.ORDER,"exact four per binding")
    for label,heights in (("full",range(97,111)),("short",(99,100,109,110))):
        d = a.state/label
        for h in heights:
            for g in (7,8):
                r = phase(a,doc,label,"load",g,h)
                if r["decision"]=="current":
                    again = phase(a,doc,label,"reopen",g,h)
                    require("typed" in again and again["typed"]==r["typed"],"typed replay")
                    folder = d/f"copies-{g}-{h}"
                    folder.mkdir()
                    for f in d.glob("receiver.sqlite*"):
                        f.rename(folder/f.name)
        phase(a,doc,label,"inspect",8,110)
    with a.out.open("xb") as f:
        f.write(base64.b64encode(zlib.compress(encode(doc),9))+b"\n")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("issue","finish"))
    for k in ("work","base","state","inbox","previous","offer","response","out"):
        p.add_argument("--"+k,type=Path)
    p.add_argument("--reuse",action="store_true")
    a = p.parse_args()
    (issue if a.action=="issue" else finish)(a)
