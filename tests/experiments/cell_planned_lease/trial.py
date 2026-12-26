"""Matched native policy runs, each in a separate development database."""
import argparse
from pathlib import Path
import json
import os
import shutil
import subprocess
import tempfile

from plan import HERE, PRIOR, BASE, programs, require, sha, terms
from build import ROOT, library, link, stage
from journal import snapshot
from run import BACKENDS, MARKS, provenance
from programs import driver


def cases():
    for b in BACKENDS:
        for c,n in [(14,3),(16,2),(18,1)]:
            for width in range(1,n+1):
                for start in [4,5]:
                    for policy in ["bounded","all"]:
                        yield b,c,width,start,policy,0
                    if n==3:
                        yield b,c,width,start,"bounded",1


def one(work,b,c,q,h,policy,late):
    d,e=terms(policy,h,q)
    env=dict(os.environ,TEST_REPAIR_DEADLINE=str(d),TEST_VERSION_END=str(e),TEST_LATE_START=str(late))
    with tempfile.TemporaryDirectory(prefix="planned-") as tmp:
        root=Path(tmp)

        def call(binary,action,*args):
            r=subprocess.run([work/("lease-"+binary),action,b,*map(str,args)],cwd=root,
                             timeout=120,capture_output=True,text=True,env=env)
            require(r.returncode==(91 if action=="attempt" else 0),
                    (action,b,c,q,h,policy,late,r.stderr[-1250:]))
            if action=="attempt":
                events=[s for s in r.stderr.splitlines() if s.startswith("observed ")]
                require(not r.stdout and events==[f"observed {i+1} {v}" for i,v in enumerate(MARKS[:c])],
                        "interruption marker")
                return events[-1]
            return json.loads(r.stdout)

        setup=call("control","prepare")
        pins={n:sha((root/n).read_bytes()) for n in ["tasks.json","prefix","plan","contract"]}
        marker=call("instrumented","attempt",c)
        initial=snapshot(root)
        result=call("confirmation","confirmed",h+late,q)
        final=snapshot(root)
        shutil.rmtree(root/"source")
        last=call("confirmation","offline",h+late,q)
        require(final==snapshot(root) and all(sha((root/n).read_bytes())==v for n,v in pins.items()),
                "stable ledger and terms")
        return dict(backend=b,cut=c,width=q,start=h,policy=policy,delay=late,deadline=d,end=e,
                    marker=marker,setup=setup,initial=initial,local=result,final=final,again=last)


def meta(work):
    return dict(schema=1,production=False,inputs=provenance(),sender=sha(driver()),
                profile=sha((ROOT/"config/pon/devnet-v1.json").read_bytes()),
                code={k:sha(v) for k,v in programs().items()},
                scripts={n:sha((HERE/n).read_bytes()) for n in ("plan.py","trial.py")},
                binaries={k:sha((work/("lease-"+k)).read_bytes()) for k in programs()})


def measure(work,libs,folder):
    folder.mkdir()
    header=meta(work)
    files={}
    for j,case in enumerate(cases()):
        print(j,*case,flush=True)
        row=one(work,*case)
        p=folder/f"runs-{j//5:02}.jsonl"
        with p.open("a") as f:
            f.write(json.dumps(row,separators=(",",":"),sort_keys=True)+"\n")
        files[p.name]=sha(p.read_bytes())
    require(meta(work)==header,"unchanged programs")
    header.update(libraries=libs,files=files)
    (folder/"metadata.json").write_text(json.dumps(header,indent=2,sort_keys=True)+"\n")


def build_one(work,instrumented,offline):
    libs=library(work,instrumented,offline)
    for k,v in programs().items():
        if (k=="instrumented")==instrumented:
            link(work,libs,v,"lease-"+k)
    return {n:{k:v for k,v in lib.items() if k!="path"} for n,lib in libs.items()}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--offline",action="store_true")
    args=parser.parse_args()
    require(not args.out.exists(),"use a fresh directory")
    with tempfile.TemporaryDirectory(prefix="lease-build-") as temp:
        work=Path(temp)/"checkout"
        stage(work)
        a=build_one(work,True,args.offline)
        b=build_one(work,False,args.offline)
        measure(work,dict(instrumented=a,control=b),args.out)


if __name__=="__main__":
    main()
