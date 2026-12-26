"""Local repair policy comparison with real per-transaction confirmation observations."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from programs import HERE, BASE, ROOT, driver, require, sha, window
from build import library, link, stage
from journal import snapshot
from run import BACKENDS, MARKS, compile_one, provenance

POLICIES=("current","confirmed")


def run_case(work,b,cut,q,h,policy):
    with tempfile.TemporaryDirectory(prefix="observed-repair-") as d:
        root=Path(d)

        def step(binary,action,*args):
            r=subprocess.run([work/binary,action,b,*map(str,args)],cwd=root,
                             capture_output=True,timeout=120,text=True)
            require(r.returncode==(91 if action=="attempt" else 0),
                    (b,cut,q,h,policy,action,r.returncode,r.stderr[-1250:]))
            if action=="attempt":
                events=[x for x in r.stderr.splitlines() if x.startswith("observed ")]
                require(not r.stdout and events==[f"observed {i+1} {stage}"
                                                  for i,stage in enumerate(MARKS[:cut])],"boundary")
                return events[-1]
            return json.loads(r.stdout)

        setup=step("control","prepare")
        marker=step("instrumented","attempt",cut)
        initial=snapshot(root)
        local=step("confirmation",policy,h,q)
        final=snapshot(root)
        shutil.rmtree(root/"source")
        again=step("confirmation","offline",h,q)
        require(snapshot(root)==final,"offline state changed")
        return dict(backend=b,cut=cut,width=q,start=h,policy=policy,setup=setup,
                    marker=marker,initial=initial,local=local,final=final,again=again)


def meta(work):
    return dict(schema=1,parent=provenance(),production=False,schedule=sha(window()),driver=sha(driver()),
        development=sha((ROOT/"config/pon/devnet-v1.json").read_bytes()),
        scripts={n:sha((HERE/n).read_bytes()) for n in ("programs.py","experiment.py","confirmation.rs")},
        binaries={n:sha((work/n).read_bytes()) for n in ("control","instrumented","confirmation")})


def measure(work,libs,out):
    out.mkdir()
    manifest=meta(work)
    files={}
    for b in BACKENDS:
        i=0
        for cut,n in ((14,3),(16,2),(18,1)):
            for q in range(1,n+1):
                for h in (4,5):
                    for mode in POLICIES:
                        print(b,cut,q,h,mode,flush=True)
                        row=run_case(work,b,cut,q,h,mode)
                        p=out/f"{b}-{i//4}.jsonl"
                        with p.open("a") as f:
                            f.write(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n")
                        files[p.name]=sha(p.read_bytes())
                        i+=1
    require(manifest==meta(work),"program changed")
    manifest.update(libraries=libs,files=files)
    (out/"metadata.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--offline",action="store_true")
    args=p.parse_args()
    require(not args.out.exists(),"use new directory")
    with tempfile.TemporaryDirectory(prefix="confirmed-repair-") as tmp:
        work=Path(tmp)/"checkout"
        stage(work)
        _,a=compile_one(work,True,args.offline)
        _,b=compile_one(work,False,args.offline)
        libs=library(work,False,args.offline)
        require(b=={n:{k:v for k,v in lib.items() if k!="path"} for n,lib in libs.items()},
                "unchanged libraries")
        link(work,libs,driver(),"confirmation")
        measure(work,dict(control=b,instrumented=a),args.out)


if __name__=="__main__":
    main()
