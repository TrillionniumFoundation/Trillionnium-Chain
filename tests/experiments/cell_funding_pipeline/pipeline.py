"""Two-stage funding experiment using the signed development transaction and native owners."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
PREVIOUS=HERE.parent/"cell_planned_lease"
sys.path.insert(0,str(PREVIOUS))
from plan import programs, replace, require, sha
from trial import BACKENDS, MARKS, provenance, snapshot
from build import ROOT, library, link, stage


def driver():
    old=programs()["confirmation"].decode()
    first=old[:old.index("fn main()")]
    terms=old[old.index("fn terms()"):]
    first=replace(first,"nonce: u64) -> (NativeFundingSourceV1, Vec<u8>) {\n    let amount = 200u64;",
                  "nonce: u64, amount: u64) -> (NativeFundingSourceV1, Vec<u8>) {")
    return (first+terms).encode()+(HERE/"pipeline.rs").read_bytes()


def one(work,b,q,p,c):
    env=dict(os.environ,TEST_REPAIR_DEADLINE="14",TEST_VERSION_END="16")
    with tempfile.TemporaryDirectory(prefix="pipeline-") as temp:
        root=Path(temp)
        def call(action):
            interrupt=action=="attempt"
            cmd=([work/"lease-instrumented",action,b,str(c)] if interrupt else
                 [work/"funding-pipeline",action,b,str(q),str(p)])
            r=subprocess.run(cmd,cwd=root,env=env,capture_output=True,text=True,timeout=120)
            require(r.returncode==(91 if interrupt else 0),(action,b,q,p,c,r.stderr[-1250:]))
            if interrupt:
                events=[s for s in r.stderr.splitlines() if s.startswith("observed ")]
                require(not r.stdout and events==[f"observed {i+1} {v}" for i,v in enumerate(MARKS[:c])],
                        "marker sequence")
                return events[-1]
            return json.loads(r.stdout)

        setup=call("prepare")
        pins={n:sha((root/n).read_bytes()) for n in ["tasks.json","prefix","plan","contract"]}
        marker=call("attempt")
        before=snapshot(root)
        local=call("recover")
        after=snapshot(root)
        shutil.rmtree(root/"source")
        again=call("offline")
        require(snapshot(root)==after and pins=={n:sha((root/n).read_bytes()) for n in pins},
                "stable ledger and terms")
        return dict(backend=b,width=q,spare=p,cut=c,setup=setup,marker=marker,initial=before,
                    local=local,final=after,again=again)


def generate(work,destination,libraries):
    destination.mkdir()
    binaries=("lease-instrumented","funding-pipeline")
    def inputs():
        return dict(base=provenance(),schema=1,production=False,
            profile=sha((ROOT/"config/pon/devnet-v1.json").read_bytes()),
            libraries=libraries,code=sha(driver()),marker=sha(programs()["instrumented"]),
            script=sha((HERE/"pipeline.py").read_bytes()),
            binaries={k:sha((work/k).read_bytes()) for k in binaries})
    meta=inputs()
    records={}
    for b in BACKENDS:
        for q in range(1,5):
            for p in range(4):
                print(b,q,p,flush=True)
                f=destination/f"{b}-{q}-{p}.jsonl"
                with f.open('w') as out:
                    for cut in [14,16,18,19]:
                        row=one(work,b,q,p,cut)
                        out.write(json.dumps(row,separators=(",",":"),sort_keys=True)+"\n")
                records[f.name]=sha(f.read_bytes())
    require(inputs()==meta,"input change")
    meta["files"]=records
    (destination/"metadata.json").write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n")


def build_all(work,offline):
    result={}
    for mode,src,label in [("instrumented",programs()["instrumented"],"lease-instrumented"),
                           ("control",driver(),"funding-pipeline")]:
        libs=library(work,mode=="instrumented",offline)
        link(work,libs,src,label)
        result[mode]={n:{k:v for k,v in entry.items() if k!="path"} for n,entry in libs.items()}
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--offline",action="store_true")
    args=p.parse_args()
    require(not args.out.exists(),"use a new directory")
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)/"work"
        stage(work)
        generate(work,args.out,build_all(work,args.offline))
