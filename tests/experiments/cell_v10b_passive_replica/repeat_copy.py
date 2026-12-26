"""Close and sync this fixture's static inputs before another disposable restore."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def repeat(a):
    d = a.received.resolve()
    anchor = (HERE/"owner.json").read_bytes()
    if (d/"owner.json").read_bytes() != anchor:
        raise ValueError("owner")
    owner = json.loads(anchor)
    names = ["owner.json", "plan-7.crp1.txt", "parent.txt", "packed.txt"]+[f"s{i}.txt" for i in range(6)]
    inventory = {}
    for n in names:
        with (d/n).open("rb") as f:
            data = f.read()
            os.fsync(f.fileno())
        with (d/n).open("rb") as f:
            if data != f.read():
                raise ValueError("reopen")
        item = [len(data),hashlib.sha256(data).hexdigest()]
        if n != "owner.json" and item != owner["inventory"][n[:-4]][-2:]:
            raise ValueError("file")
        inventory[n] = item
    fd = os.open(d, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    cmd = [sys.executable, "-B", HERE/"replica.py"]
    for key in ("candidate","deps","work","received","out","temp","cargo"):
        if getattr(a,key):
            cmd += ["--"+key, getattr(a,key)]
    subprocess.run(cmd, check=True)
    old = json.loads(a.first.read_bytes())
    current = json.loads(a.out.read_bytes())
    if old["files"] != current["files"] or old["steps"] != current["steps"]:
        raise ValueError("restore did not match")
    report = dict(synced=inventory, directory_fsynced=True, reloaded=True,
                  binary=current["binary"], owner=current["owner"], same_steps=True,
                  steps_hash=hashlib.sha256(json.dumps(current["steps"],sort_keys=True).encode()).hexdigest())
    with a.summary.open("x") as output:
        json.dump(report,output,sort_keys=True,indent=2)
        output.write("\n")
    print(json.dumps(report,sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for field in ("candidate","deps","work","received","out","summary","first","temp"):
        p.add_argument("--"+field,type=Path,required=True)
    p.add_argument("--cargo",type=Path)
    repeat(p.parse_args())
