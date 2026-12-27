"""Run a public fixed-role publication and restoration sequence in fresh directories."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from build import HERE,check,sha,encode
from hashlib import sha256
SPLIT=HERE.parent/"cell_v10b_split_metadata"
KEY="9b5b994c370716273b6896aca1bfb61538f7eedd08ea77d776a88329601ccd03"


def stamp(path,raw):
    with path.open("xb")as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_DIRECTORY|os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def one(build,replica,inbox,root):
    output=[]
    key=None
    pin=None
    frontier=None
    base=json.loads((SPLIT/"receipt.json").read_bytes())
    labels=iter((10,20,21,30,31,32))
    def dispatch(args):
        before=time.monotonic_ns()
        row=subprocess.run(args,cwd=root,check=True,timeout=140,stdout=subprocess.PIPE)
        return json.loads(row.stdout),time.monotonic_ns()-before
    for n,at in enumerate(labels):
        args=[build/"issue",str(n)]+([frontier]if n else [])
        (initial,frontier,event),duration=dispatch(args)
        if n==0:
            pin=initial
        check(pin==initial,"same fixture")
        path=root/("initial.json"if n==0 else f"event-{n-1}.json")
        payload=encode(event)
        stamp(path,payload)
        clocks=[at]if n!=5 else[32,799,800,900]
        views=[]
        for now in clocks:
            state,ns=dispatch([build/"consumer",str(n),pin,frontier,str(now)])
            check(state["key"]==KEY and state["checkpoint"]==frontier,"pinned replay")
            views.append([state,ns])
        x=dict(step=n,journal=[len(payload),sha(path)],issue_ns=duration,views=views)
        if n in (1,4):
            check(views[0][0]["current"][0]=="current","fresh publisher")
            key=views[0][0]["key"]
            dest=root/f"native-{n}.json"
            before=time.monotonic_ns()
            subprocess.run([sys.executable,"-B",str(SPLIT/"receiver.py"),"--inbox",str(inbox),
                            "--build",str(replica),"--out",str(dest),"--key",key,"--tmp",str(root)],
                           cwd=root,stdout=subprocess.PIPE,timeout=240,check=True)
            x["fetch_ns"]=time.monotonic_ns()-before
            actual=json.loads(dest.read_bytes())
            check(actual["key"]==base["key"]==key and len(actual["trials"])==6,"same lookup")
            times=[]
            for trial,reference in zip(actual["trials"],base["trials"],strict=True):
                times.append([s[2]for s in trial["steps"]])
                for a,b in zip(trial["steps"],reference["steps"],strict=True):
                    check(a[2]>0,"measurement")
                    a[2]=b[2]
            check(actual==base,"identical M09 restores before local activation fixture")
            x["native"]=times
            x["normalized"]=sha256(encode(actual)).hexdigest()
            probe,ns=dispatch([build/"consumer",str(n),pin,frontier,str(at)])
            check(probe==views[0][0],"unchanged after reading")
            x["after"]=[probe,ns]
        output.append(x)
    return output


def run(build,replica,inbox,tmp,out):
    info=json.loads((build/"build.json").read_bytes())
    check(all(sha(build/k)==v for k,v in info["bins"].items()),"lifecycle executable")
    samples=[]
    for _ in range(2):
        with tempfile.TemporaryDirectory(dir=tmp)as path:
            samples.append(one(build,replica,inbox,Path(path).resolve()))
    check(all(sha(build/k)==v for k,v in info["bins"].items()),"unchanged lifecycle executable")
    result=dict(build=info,trials=samples,production=False,installed=False,authority=False)
    stamp(out,encode(result))
    print("lifecycle",sha(out),out.stat().st_size)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("build","replica","inbox","temp","output"):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    run(a.build.resolve(),a.replica.resolve(),a.inbox.resolve(),a.temp,a.output)
