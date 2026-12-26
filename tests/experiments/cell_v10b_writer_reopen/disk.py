"""Ordinary bounded writes, flush, reopen, materialization and cache-hit controls."""
import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import zlib

from build import HERE, BUNDLE, require, sha

PIN = "4f16bc3f30dc244baa3dd1bd1ec9e58de63e50c1b0fa7eed07d60cc0c6d697ed"
BASES = {"tmp":Path("/tmp"), "disk":Path("/var/tmp"), "ram":Path("/dev/shm")}


def microseconds(t):
    return (time.monotonic_ns()-t)//1000


def inputs(where):
    owner = (where/"owner.json").read_bytes()
    require(sha(owner)==PIN,"fixed roster")
    raw = {"owner.json":owner}
    info = json.loads(owner)
    require(set(info["inventory"]) == {"parent","packed","plan-7.crp1"} | {f"s{i}" for i in range(6)}, "names")
    for name,entry in info["inventory"].items():
        blob = (where/(name+".txt")).read_bytes()
        packed = base64.b64decode(blob,validate=True)
        value = zlib.decompress(packed)
        require(entry == [len(value),sha(value),len(packed),sha(packed),len(blob),sha(blob)], "original data")
        raw[name] = value
    return raw,info["plan"]


def sync(path):
    # All native processes have exited. The owner keeps the complete database
    # namespace and never modifies the lock identity or SQLite's WAL policy.
    start = time.monotonic_ns()
    files = []
    for file in (path, path.with_name(path.name+"-wal")):
        if file.exists():
            with file.open("rb") as f:
                os.fsync(f.fileno())
                files.append(os.fstat(f.fileno()).st_size)
    fd = os.open(path.parent, os.O_DIRECTORY|os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return [files,microseconds(start)]


def execute(exe, root, action, digits, plan):
    initial = time.monotonic_ns()
    try:
        proc = subprocess.run([exe,action,digits],cwd=root,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,timeout=120)
        code = proc.returncode
        text = proc.stdout
        error = proc.stderr
    except subprocess.TimeoutExpired as e:
        code,text,error = -1,e.stdout or b"",b"process timeout"
    elapsed = microseconds(initial)
    lines = [json.loads(x) for x in text.splitlines() if x]
    row = None
    if not code:
        receipt = lines.pop()
        require(receipt["plan"] == plan,"immutable CRP1")
        row = receipt["record"]
        message = None
    else:
        message = ("CacheWriterBusy" if b"CacheWriterBusy" in error else
                   "process timeout" if code==-1 else "Deadline" if b"deadline" in error.lower() else "other")
    return dict(action=action,selected=digits,us=elapsed,events=lines,code=code,error=message,row=row)


def trial(exe, dest, raw, plan, n):
    with tempfile.TemporaryDirectory(dir=BASES[dest],prefix="cell-native-") as temp:
        root = Path(temp)
        for name in ("owner.json","parent","packed","plan-7.crp1"):
            (root/name).write_bytes(raw[name])
        kinds = subprocess.check_output(["findmnt","-n","-o","FSTYPE","-T",root],text=True).strip()
        report = dict(base=dest,trial=n,filesystem=kinds,steps=[],complete=False)
        def call(action, slots):
            entry = execute(exe,root,action,slots,plan)
            report["steps"].append(entry)
            return entry

        def put(action, slots):
            for x in slots:
                name = "s"+x
                (root/name).write_bytes(raw[name])
            entry = call(action,slots)
            for x in slots:
                (root/("s"+x)).unlink()
            entry["sync"] = sync(root/"cache.sqlite")
            inventory = call("inspect","")
            print(dest,n,action,slots,entry["us"],entry["code"],entry["error"],
                  None if inventory["code"] else inventory["row"]["usage"],flush=True)
            return not entry["code"] and not inventory["code"]

        def build(slots):
            entry = call("restore",slots)
            if len(slots)<4:
                return not entry["code"]
            entry["sync"] = sync(root/"receiver.sqlite")
            if entry["code"]:
                return False
            clean = call("reopen",slots)
            if clean["code"]:
                return False
            require(clean["row"]["lineage"] == entry["row"]["lineage"],"durable read")
            # Drop this complete owner namespace only after both processes exit.
            for path in root.glob("receiver.sqlite*"):
                path.unlink()
            return True

        for digits, loads in [("014",("014",)), ("5",("0145",)), ("23",("0123","012345"))]:
            if not put("ingest",digits):
                # A separate, finite owner request. Never reset an in-flight budget.
                if not put("resume",digits):
                    return report
            for slots in loads:
                if not build(slots):
                    return report
        if not put("resume","012345"):
            return report
        report["complete"] = build("012345")
        return report


def run(a):
    binary = a.work.resolve()/"inspector"
    proof = json.loads((a.work/"build.json").read_bytes())
    require(proof["projection"]==BUNDLE and proof["binary"]==sha(binary.read_bytes()) and
            proof["driver"]==sha((HERE/"inspector.rs").read_bytes()), "build provenance")
    raw, plan = inputs(a.inbox)
    filesystem = {}
    for k,p in BASES.items():
        filesystem[k] = [subprocess.check_output(["findmnt","-n","-o","FSTYPE","-T",p],text=True).strip(),
                         [j for j,q in BASES.items() if os.stat(p).st_dev == os.stat(q).st_dev]]
    report = dict(build=proof,paths=filesystem,owner=PIN,controller=sha(Path(__file__).read_bytes()),runs=[])
    for n,order in enumerate((("ram","disk","tmp"),("tmp","disk","ram"))):
        for base in order:
            if a.only and a.only != base:
                continue
            report["runs"].append(trial(binary,base,raw,plan,n))
            name = a.out.with_suffix(".progress.json")
            name.write_text(json.dumps(report,sort_keys=True,separators=(",",":"))+"\n")
    if a.only:
        print("diagnostic subset",a.only,flush=True)
    with a.out.open("x") as output:
        json.dump(report,output,sort_keys=True,separators=(",",":"))
        output.write("\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("work","inbox","out"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--only",choices=BASES)
    run(p.parse_args())
