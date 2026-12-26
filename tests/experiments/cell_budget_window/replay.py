"""Measure block-limited repair dispatch and version service on both development backends."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from source import BASE, HERE, driver, require, sha
from build import library, link, probe, stage
from journal import snapshot
from run import BACKENDS, MARKS, compile_one, provenance


def design():
    for cut, n in [(14,3),(16,2),(18,1)]:
        for width in range(1,n+1):
            for start in range(8,12):
                yield cut,width,start,"send"
                yield cut,width,start,"guard"
    # Already copied. Reconcile with only the target on either side of expiry.
    for start in (11,12):
        yield 19,1,start,"send"


def execute(work, backend, cut, width, start, mode):
    with tempfile.TemporaryDirectory(prefix="repair-window-") as d:
        owner = Path(d)

        def call(name, action, args=()):
            result = subprocess.run([work/name,action,backend,*map(str,args)], cwd=d, timeout=120,
                                    text=True,capture_output=True)
            status = 91 if action=="attempt" else 0
            require(result.returncode==status,(name,action,result.returncode,result.stderr[-1500:]))
            if status:
                seen=[s for s in result.stderr.splitlines() if s.startswith("observed ")]
                require(not result.stdout and seen==[f"observed {i+1} {k}" for i,k in enumerate(MARKS[:cut])],
                        "interruption point")
                return seen[-1]
            return json.loads(result.stdout)

        setup=call("control","prepare")
        def pins():
            return {n:sha((owner/n).read_bytes()) for n in ("tasks.json","contract","plan","prefix")}
        original=pins()
        marker=call("instrumented","attempt",[cut])
        prefix=snapshot(owner)
        if cut==19:
            shutil.rmtree(owner/"source")
        first=call("sponsor",mode,[start,width])
        if cut != 19:
            shutil.rmtree(owner/"source")
        after=snapshot(owner)
        last=call("sponsor","reopen",[start,width])
        require(snapshot(owner)==after and pins()==original, "reopen changed persistent state")
        return dict(backend=backend,cut=cut,width=width,start=start,mode=mode,marker=marker,
                    setup=setup,prefix=prefix,first=first,after=after,last=last)


def metadata(work):
    return dict(schema=1, parent=provenance(), production=False,
                program=sha(driver()), scripts={n:sha((HERE/n).read_bytes())
                  for n in ["schedule.rs","source.py","replay.py"]},
                binaries={n:sha((work/n).read_bytes()) for n in ["control","instrumented","sponsor"]})


def measure(work, libraries, folder):
    folder.mkdir()
    manifest = metadata(work)
    hashes = {}
    for b in BACKENDS:
        for j,case in enumerate(design()):
            print(b,j,case,flush=True)
            row = execute(work,b,*case)
            p = folder / f"{b}-{j//10}.jsonl"
            with p.open("a") as f:
                f.write(json.dumps(row,separators=(",",":"),sort_keys=True)+"\n")
            hashes[p.name] = sha(p.read_bytes())
    require(manifest==metadata(work), "program changed")
    manifest.update(files=hashes,libraries=libraries)
    (folder/"metadata.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--offline",action="store_true")
    args=p.parse_args()
    require(not args.out.exists(),"use a fresh output directory")
    with tempfile.TemporaryDirectory(prefix="window-funding-") as d:
        work=Path(d)/"checkout"
        stage(work)
        _,a=compile_one(work,True,args.offline)
        _,b=compile_one(work,False,args.offline)
        libs=library(work,False,args.offline)
        require(b=={n:{k:v for k,v in lib.items() if k!="path"} for n,lib in libs.items()},
                "unchanged link libraries")
        link(work,libs,driver(),"sponsor")
        measure(work,dict(control=b,instrumented=a),args.out)


if __name__=="__main__":
    main()
