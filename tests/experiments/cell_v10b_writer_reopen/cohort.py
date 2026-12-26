"""Follow-up. One new request per whole slot through first read of 0,1,4,5."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from build import BUNDLE, HERE, require, sha
from disk import BASES, PIN, execute, inputs, sync


def load(binary, raw, plan):
    with tempfile.TemporaryDirectory(dir=BASES["disk"],prefix="cell-slot-") as temp:
        root = Path(temp)
        for name in ("owner.json","parent","packed","plan-7.crp1"):
            (root/name).write_bytes(raw[name])
        kind = subprocess.check_output(["findmnt","-n","-o","FSTYPE","-T",root],text=True).strip()
        run = dict(base="disk",trial=0,filesystem=kind,complete=False,steps=[])

        def call(action,digits):
            e = execute(binary,root,action,digits,plan)
            run["steps"].append(e)
            print(action,digits,e["us"],e["error"],flush=True)
            return e

        for digit in "0145":
            source = root/("s"+digit)
            source.write_bytes(raw[source.name])
            put = call("ingest",digit)
            source.unlink()
            put["sync"] = sync(root/"cache.sqlite")
            view = call("inspect","")
            if put["code"] or view["code"]:
                return run
            if digit=="4" and call("restore","014")["code"]:
                return run
        material = call("restore","0145")
        material["sync"] = sync(root/"receiver.sqlite")
        if material["code"]:
            return run
        view = call("reopen","0145")
        if view["code"]:
            return run
        require(material["row"]["lineage"]==view["row"]["lineage"],"readback")
        run["complete"] = True
        return run


def run(a):
    binary = a.work.resolve()/"inspector"
    b = json.loads((a.work/"build.json").read_bytes())
    require(b["projection"]==BUNDLE and b["binary"]==sha(binary.read_bytes()) and
            b["driver"]==sha((HERE/"inspector.rs").read_bytes()),"artifact provenance")
    raw,plan = inputs(a.inbox)
    root = BASES["disk"]
    paths = {"disk":[subprocess.check_output(["findmnt","-n","-o","FSTYPE","-T",root],
                                             text=True).strip(),["disk"]]}
    report = dict(build=b,owner=PIN,paths=paths,controller=sha((HERE/"disk.py").read_bytes()),
                  cohort=sha(Path(__file__).read_bytes()),runs=[load(binary,raw,plan)])
    with a.out.open("x") as f:
        json.dump(report,f,sort_keys=True,separators=(",",":"))
        f.write("\n")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("work","inbox","out"):
        p.add_argument("--"+name,type=Path,required=True)
    run(p.parse_args())
