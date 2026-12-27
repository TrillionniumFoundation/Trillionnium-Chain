"""Run request-observation tests with the original named-test reader, then grouped."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
from compile_test import digest,check,TREE,HEAD,SCOPE

CHECKER="6f211d1a23521e9960df94ebd6de63c6c9733489d795eb7d2d4eaac1b790db28"


def run(root,build,record):
    exe=build/"v11-libtest"
    reader=root/"scripts/ci/check_required_native_test.py"
    pkg=root/"trillionnium/crates/trnm-pon-node"
    receipt=json.loads((build/"build.json").read_bytes())
    def start():
        check(receipt["head"]==HEAD and receipt["tree"]==TREE and digest(reader)==CHECKER and
              receipt["binary"]==digest(exe),"input files")
        check(subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()==HEAD and
              not subprocess.check_output(["git","status","--porcelain"],cwd=root),"source")
        registry=subprocess.check_output([exe,"--list","--format","terse"],cwd=pkg)
        check(receipt["registry"]==hashlib.sha256(registry).hexdigest(),"registry")
        return [s[:-6]for s in registry.decode().splitlines()if s.startswith(SCOPE)and s.endswith(": test")]
    methods=start()
    check(len(set(methods))==len(methods)>4,"request observation")
    record.mkdir()
    status=[]
    for i,test in enumerate(methods):
        file=record/f"test-{i}.log"
        t=time.monotonic_ns()
        with file.open("xb")as f:
            p=subprocess.run([exe,test,"--exact","--test-threads=1"],stdout=f,stderr=subprocess.STDOUT,
                             cwd=pkg,timeout=60)
        elapsed=time.monotonic_ns()-t
        r=subprocess.run([sys.executable,"-B",reader,file,"--test",test],
                         cwd=root,capture_output=True,text=True,timeout=30)
        status.append(dict(name=test,elapsed_ns=elapsed,exit=p.returncode,reader_exit=r.returncode,
                           verdict=json.loads(r.stdout)if r.returncode==0 else None,body=file.read_text()))
    print("individual",len(status),sum(s["exit"]==s["reader_exit"]==0 for s in status),flush=True)
    groups=[]
    for i,threads in enumerate([1,4,4,1]):
        t=time.monotonic_ns()
        p=subprocess.run([exe,SCOPE,"--test-threads="+str(threads)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                         cwd=pkg,timeout=120)
        groups.append(dict(threads=threads,exit=p.returncode,body=p.stdout.decode(),elapsed_ns=time.monotonic_ns()-t))
    check(methods==start(),"stable observations")
    print("groups",[x["exit"] for x in groups],flush=True)
    result=dict(binary=receipt["binary"],checker=CHECKER,exact=status,groups=groups,
                production=False,hosted=False)
    (record/"tests.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkout",type=Path)
    p.add_argument("build",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    run(a.checkout.resolve(),a.build.resolve(),a.output.resolve())
