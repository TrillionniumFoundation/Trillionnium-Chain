"""Local first-read coverage of the fifteen four-slot projections. No network use."""
import argparse
import itertools
import json
from pathlib import Path
import subprocess
import tempfile

from build import BUNDLE, HERE, require, sha
from disk import BASES, PIN, execute, inputs, sync


def one(binary, raw, plan, digits, n):
    with tempfile.TemporaryDirectory(dir=BASES["disk"],prefix="cell-projection-") as temp:
        root = Path(temp)
        names = ["s"+d for d in digits]
        for name in ["owner.json","parent","packed","plan-7.crp1",*names]:
            (root/name).write_bytes(raw[name])
        kind = subprocess.check_output(["findmnt","-n","-o","FSTYPE","-T",root],text=True).strip()
        report = dict(base="disk",trial=n,filesystem=kind,complete=False,steps=[])

        def call(action, selected):
            e = execute(binary,root,action,selected,plan)
            report["steps"].append(e)
            return e

        put = call("ingest",digits)
        for name in names:
            (root/name).unlink()
        put["sync"] = sync(root/"cache.sqlite")
        view = call("inspect","")
        if put["code"] or view["code"]:
            return report
        restored = call("restore",digits)
        restored["sync"] = sync(root/"receiver.sqlite")
        if restored["code"]:
            return report
        reader = call("reopen",digits)
        if reader["code"]:
            return report
        require(restored["row"]["lineage"]==reader["row"]["lineage"],"reopened view")
        report["complete"] = True
        return report


def run(a):
    binary = a.work.resolve()/"inspector"
    b = json.loads((a.work/"build.json").read_bytes())
    require(b["projection"]==BUNDLE and b["binary"]==sha(binary.read_bytes()) and
            b["driver"]==sha((HERE/"inspector.rs").read_bytes()),"artifact provenance")
    raw,plan = inputs(a.inbox)
    kind = subprocess.check_output(["findmnt","-n","-o","FSTYPE","-T",BASES["disk"]],text=True).strip()
    report = dict(build=b,owner=PIN,paths={"disk":[kind,["disk"]]},
                  controller=sha((HERE/"disk.py").read_bytes()),
                  matrix=sha(Path(__file__).read_bytes()),runs=[])
    for n,selection in enumerate(itertools.combinations("012345",4)):
        digits = "".join(selection)
        rec = one(binary,raw,plan,digits,n)
        print(digits,rec["complete"],flush=True)
        report["runs"].append(rec)
    with a.out.open("x") as out:
        json.dump(report,out,sort_keys=True,separators=(",",":"))
        out.write("\n")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("work","inbox","out"):
        p.add_argument("--"+name,type=Path,required=True)
    run(p.parse_args())
