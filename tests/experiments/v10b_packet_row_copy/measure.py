"""Interleave fresh paired Node replays with the pinned history scaling caller."""
import argparse
from base64 import b64encode
import json
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time
import zlib

import prepare

HERE=Path(__file__).resolve().parent
SCALE=HERE.parent/"v10b_history_scaling"
sys.path.insert(0,str(SCALE))
import run as historical

ARMS=("base","copy")
PLAN=((64,0),(256,1),(256,0),(64,1),(256,1),(64,0),(64,1),(256,0))
INPUTS={64:"4516f4afedfbb1d9f335892c3a46ef5d76315cdebdcc7ddaebc8540f84a6b81d",
        256:"58f7d9ddf1c1e948fa7e370b2b0131d6c7df8de6331878f68d461cefbed7aebd"}
PREP="c4aa4964ea80a5d20c700bd9d2a0852b3defbabb10c3c6b5e74bbf81ffb3c45e"
RUNNER="42499221e802ebe6dcfaef9c1267cc2eb1fe22147b4d792481b584a7d21a7e1f"
CALLER="57ad6f875a4f9786bc88541c82842f0ae6b23bc33dba1971d98ecb42016c1fc2"
check=prepare.check


def source():
    owner,prior=historical.load()
    code=historical.generated(owner)
    check(prior.sha(HERE/"prepare.py")==PREP and prior.sha(SCALE/"run.py")==RUNNER
          and prepare.digest(code)==CALLER,"same caller")
    return code,prior


def pack(data):
    text=b64encode(zlib.compress(data,9))
    header=f"zlib-base64-v1 {len(data)} {prepare.digest(data)}\n".encode()
    raw=header+b"".join(text[i:i+100]+b"\n" for i in range(0,len(text),100))
    check(len(raw)<60_000,"bounded text record")
    return raw


def main(args):
    check(sys.platform=="linux","Linux")
    code,prior=source()
    pin=prior.sources()["candidate"]
    paths={k:getattr(args,k+"_root").resolve() for k in ARMS}
    streams={k:getattr(args,k+"_json").resolve() for k in ARMS}
    check(paths["base"]!=paths["copy"],"separate checkouts")
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    meta=dict(script=prior.sha(HERE/"measure.py"),prepare=PREP,caller=CALLER,prior=RUNNER,
              flags=prior.FLAGS,pairs=args.pairs,builds={},runs=[])
    with tempfile.TemporaryDirectory(prefix="row-pair-") as wd:
        temp=Path(wd)
        (temp/"transfers.rs").write_bytes((historical.BASE/"transfers.rs").read_bytes())
        (temp/"observer.rs").write_bytes(code)
        prior.HERE=temp
        binaries,artifacts={},{}
        for k in ARMS:
            prepare.audit(paths[k],k=="copy")
            binaries[k],meta["builds"][k],artifacts[k]=prior.build(paths[k],streams[k],temp/k,pin)
            meta["builds"][k]["reader"]=prior.sha(paths[k]/prepare.PATH)
        a,b=[meta["builds"][k] for k in ARMS]
        check(a["profiles"]==b["profiles"] and a["rustc"]==b["rustc"],"paired builds")
        check(artifacts["base"]["trnm_protocol"].parent!=artifacts["copy"]["trnm_protocol"].parent
              and a["linked"]["trnm_pon_node"]!=b["linked"]["trnm_pon_node"],"distinct targets and Node")
        for pair,(n,first) in enumerate(PLAN[:args.pairs*2]):
            for slot,arm in enumerate((first,1-first)):
                k=ARMS[arm]
                index=2*pair+slot
                check(prior.sha(binaries[k])==meta["builds"][k]["binary"],"unchanged program")
                print("begin",index,n,k,flush=True)
                with tempfile.TemporaryDirectory(dir=temp) as db:
                    t=resource.getrusage(resource.RUSAGE_CHILDREN)
                    tick=time.perf_counter_ns()
                    p=subprocess.run([binaries[k],str(n),"8","legacy","1","128"],cwd=db,
                                     timeout=600,capture_output=True,stdin=subprocess.DEVNULL,
                                     env={"LANG":"C","TMPDIR":db,"RAYON_NUM_THREADS":"2"})
                    wall=time.perf_counter_ns()-tick
                    u=resource.getrusage(resource.RUSAGE_CHILDREN)
                if p.stderr:
                    sys.stderr.buffer.write(p.stderr)
                check(p.returncode==0 and not p.stderr,"native replay")
                cpu=round(1e9*(u.ru_utime+u.ru_stime-t.ru_utime-t.ru_stime))
                result=json.loads(p.stdout)
                check(prior.compact(result)==p.stdout and
                      prepare.digest(prior.compact(result["history"]))==INPUTS[n],"original history")
                s=result["sample"]
                check(s["confirmed"]==80*n and len(s["rows"])==128,"confirmed and recovered")
                (out/f"sample-{index}.z64").write_bytes(pack(prior.compact(s)))
                meta["runs"].append(dict(pair=pair,arm=k,batch=n,stdout=prepare.digest(p.stdout),
                                         wall_ns=wall,cpu_ns=cpu,exit=0,stderr_bytes=0))
                print("end",index,n,k,round(wall/1e9,3),flush=True)
        for k in ARMS:
            prepare.audit(paths[k],k=="copy")
            check({name:prior.sha(p) for name,p in artifacts[k].items()}==meta["builds"][k]["linked"],
                  "same linked libraries")
        check(source()[0]==code and prior.sha(HERE/"measure.py")==meta["script"],"same scripts")
        (out/"receipt.json").write_bytes(prior.compact(meta))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for flag in ("base-root","copy-root","base-json","copy-json","out"):
        parser.add_argument("--"+flag,type=Path,required=True)
    parser.add_argument("--pairs",type=int,choices=(2,4),default=4)
    main(parser.parse_args())
