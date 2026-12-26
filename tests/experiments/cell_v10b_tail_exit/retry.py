"""Resume native observation from a copy of the stopped public development history."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import time

from drive import HERE, require, sha, short, sidecars


def resume(source,driver,work,out):
    require(not work.exists() and not out.exists(),"fresh output paths")
    old=json.loads((HERE/"first.json").read_bytes())
    progress=json.loads((source/"progress.json").read_bytes())
    require([r[0] for r in old["trace"]]==[r[0] for r in progress["trace"]] and
            all(x[4:]==y[4:] for x,y in zip(old["trace"],progress["trace"],strict=True)),
            "closed 12-stage prefix")
    base=source/"history"
    require(not (base/"seeds").exists() and not any(p.is_symlink() for p in base.rglob("*")),
            "owned synthetic tree")
    pre=sidecars(base)
    require(pre==old["trace"][-1][-1],"same 171 saved")
    binary=driver/"ordinary"
    spec=json.loads((driver/"compiled.json").read_bytes())
    digest=sha(binary.read_bytes())
    require(digest==spec["builds"]["ordinary"]["binary"],"ordinary observer")
    work.mkdir(mode=0o700)
    for p in base.iterdir():
        if p.name=="scratch":
            continue
        target=work/p.name
        if p.is_dir():
            shutil.copytree(p,target)
        else:
            require(p.is_file(),"ordinary source file")
            shutil.copy2(p,target)
    (work/"scratch").mkdir()
    require(pre==sidecars(work),"copied application files")
    t=time.monotonic_ns()
    p=subprocess.run([binary.resolve(),"resume-paid"],cwd=work,stdout=subprocess.PIPE,check=True)
    elapsed=(time.monotonic_ns()-t)//1000
    row=json.loads(p.stdout)
    require(pre==sidecars(base),"untouched source lists")
    result=dict(before=pre,after=sidecars(work),observer=digest,elapsed_us=elapsed,exit_code=p.returncode,
                response=sha(short(row).encode()),checkpoint=sha((HERE/"first.json").read_bytes()),
                adapter=sha(Path(__file__).read_bytes()))
    with out.open("xb") as f:
        f.write((short(result)+"\n").encode())
    print("record",result["response"],row["lookup"],row["observed"],row["start"],row["end"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("checkpoint","driver","work","out"):
        parser.add_argument("--"+arg,type=Path,required=True)
    args=parser.parse_args()
    resume(args.checkpoint,args.driver,args.work,args.out)
