"""Run an independent matched pair with both synthetic ledgers on tmpfs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/"v10b_live_leases"
sys.path.insert(0,str(BASE))
import verify_lease as vp
import setup_lease
from verify_lease import a,check,compact
ORDER=("dense_native","dense_leased")
MIB=1024**2


def fs(p):
    return subprocess.check_output(["stat","-f","-c","%T",p],text=True).strip()


def run(args):
    source=args.root.resolve()
    ref=args.reference.resolve()
    stream=args.cargo_json.resolve()
    out=args.out.resolve()
    check(fs(out)=="tmpfs" and not list(out.iterdir()) and out.stat().st_mode&0o077==0,"fresh private tmpfs")
    check(shutil.disk_usage(out).free>3*1024*MIB,"room")
    check(setup_lease.pins(source,True)==setup_lease.pins(ref,False)==a.PATCHED,"same isolated live reader")
    check(a.digest(a.generate())==a.PIN,"same external caller")
    record=dict(filesystem=fs(out),target="local-synthetic-ledgers",status="running",
                order=ORDER,interval_ns=1_000_000_000,max_sample_kib=0,runs=[])
    verified=[]
    for stage in ORDER:
        check(fs(out)=="tmpfs" and shutil.disk_usage(out).free>3*1024*MIB,"same medium and capacity")
        env=dict(os.environ,TMPDIR=str(out))
        cmd=[sys.executable,"-B",str(BASE/"run_lease.py"),"--reference",str(ref),"--root",str(source),
             "--cargo-json",str(stream),"--stage",stage,"--out",str(out/stage)]
        with (out/(stage+".log")).open("xb") as log:
            p=subprocess.Popen(cmd,stdout=log,stderr=log,env=env,cwd=out,stdin=subprocess.DEVNULL)
            used=[]
            while p.poll() is None:
                size=subprocess.run(["du","-sk",out],capture_output=True)
                if size.returncode==0:
                    used.append(int(size.stdout.split()[0]))
                if used and used[-1]>2048*1024:
                    p.terminate()
                    p.wait()
                    raise RuntimeError("temporary storage threshold")
                try:
                    p.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    pass
        check(bool(used),"storage sample")
        record["max_sample_kib"]=max(record["max_sample_kib"],max(used))
        record["runs"].append(dict(stage=stage,sampled_kib=used,exit=p.returncode))
        (out/"medium.json").write_bytes(compact(record))
        check(p.returncode==0,"launcher")
        m,o=vp.native(out/stage,stage)
        x=o["joining"]
        _,prior,_=vp.h.recover(vp.h.HERE/"observations","middle_free")
        check(vp.p.same(x)==vp.p.same(prior),"receipt identity")
        verified.append((m["build"],vp.p.same(x),vp.series(x,a.STAGES[stage][-1])))
        print("verified",stage,m["runs"][0]["wall_ns"],max(used),flush=True)
    check(verified[0]==verified[1],"identical caller, observations and owner counters")
    record["status"]="complete"
    (out/"medium.json").write_bytes(compact(record))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("reference","root","cargo-json","out"):
        p.add_argument("--"+key,type=Path,required=True)
    run(p.parse_args())
