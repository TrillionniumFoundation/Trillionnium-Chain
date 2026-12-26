"""Fresh public catalog transition and two read-only exports at the overlap."""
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
CATALOG = Path(os.environ.get("CELL_CATALOG",HERE.parent/"cell_v10b_catalog_handoff"))
sys.path.insert(0,str(CATALOG))
import catalog
from catalog import short, sha, require, STAGES
from check_catalog import records, audit, Plan, cases

V = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
FIRST = STAGES[:5]+("offer",)
LAST = ("one",)+STAGES[5:]


def driver():
    base = (CATALOG/"catalog.rs").read_bytes()
    require(sha(base)=="b22cadfb01557d7112c891796daa8591c348e0d174536f3eae6229d83babb779","catalog")
    point = base.index(b'        "pilot" | "old" =>')
    return base[:point]+(HERE/"observe.rs").read_bytes()+b"\n"+base[point:]


def reference(root=None):
    require(sha((CATALOG/"records/metadata.json").read_bytes())==
            "face75437b3898e3ae1db9ec60335bbd73eef8dcdce51b116288585220912374","catalog reference")
    return records(argparse.Namespace(candidate=root,deps=None,work=None,records=CATALOG/"records"))


def build(a):
    helper = catalog.support
    def additions(root):
        return {**helper(root),"catalog.rs":driver()}
    catalog.support = additions
    try:
        a.smoke = False
        meta = catalog.build(a,a.work.resolve())
    finally:
        catalog.support = helper
    return dict(build=meta,source={n:sha((HERE/n).read_bytes()) for n in ("source.py","observe.rs")},
                phases=[],items={})


def write(path,b):
    with path.open("xb") as f:
        f.write(b)


def run(a,stages,proof,prior):
    root = a.work/"history"
    binary = a.work/"observe"
    require(sha(binary.read_bytes())==proof["build"]["binary"],"observer identity")
    for step in stages:
        if step=="old":
            shutil.rmtree(root/"seeds")
        if (root/"scratch").exists():
            shutil.rmtree(root/"scratch")
        (root/"scratch").mkdir()
        start = time.monotonic_ns()
        proc = subprocess.run([binary.resolve(),step],cwd=root,stdout=subprocess.PIPE,timeout=270,check=True)
        us = (time.monotonic_ns()-start)//1000
        sample = json.loads(proc.stdout)
        proof["phases"].append([step,us,proc.returncode,sha(short(sample).encode())])
        print(step,us,sample["end"][0],sample["end"][5],flush=True)
        if step in STAGES:
            require(sample==prior[step],"complete historical receipt "+step)
        else:
            proof["items"][step] = sample
            require(sample["start"]==sample["end"]==prior["resume"]["end"],"same chain and M12")
            if step=="one":
                answer = (short(sample["one"])+"\n").encode()
                write(a.out/"response.json",answer)
                proof["answer"] = [len(answer),sha(answer)]


def start(a):
    old = reference(a.candidate)
    proof = build(a)
    a.out.mkdir(mode=0o700)
    root = a.work/"history"
    root.mkdir(mode=0o700)
    catalog.fixture(root)
    run(a,FIRST,proof,old)
    f = (root/"notice.crp1").read_bytes()
    raw = base64.b64encode(zlib.compress(f,9))
    plans = proof["items"]["offer"]["plans"]
    msg = dict(generation=8,plan=plans[1],retained=plans[3],start=98,until=110,at=99,
               bytes=len(f),sha256=sha(f),payload=raw.decode())
    body = (short(msg)+"\n").encode()
    require(plans[1]==Plan(8,old["fund"]["chain"],cases()).plan,"original next plan")
    write(a.out/"offer.json",body)
    proof["offer"] = [len(body),sha(body)]
    write(a.work/"state.json",short(proof).encode())


def finish(a):
    proof = json.loads((a.work/"state.json").read_bytes())
    query = (a.out/"request.json").read_bytes()
    pins = proof["items"]["offer"]["plans"]
    expected = dict(generation=8,plan=pins[1],operation=pins[4][0][3],chunk=0,slot=0,bytes=96)
    require(query==(short(expected)+"\n").encode(),"single public slot")
    proof["request"] = [len(query),sha(query)]
    run(a,LAST,proof,reference())
    write(a.out/"metadata.json",(short(proof)+"\n").encode())


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("start","finish"))
    for k in ("candidate","work","out","deps","cargo"):
        p.add_argument("--"+k,type=Path)
    a = p.parse_args()
    (start if a.action=="start" else finish)(a)
