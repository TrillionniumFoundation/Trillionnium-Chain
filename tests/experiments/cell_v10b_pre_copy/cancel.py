"""One additional authorized sponsorship-cancellation comparison."""
import argparse
import base64
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import zlib
from observe import HERE, sha, short, require, artifacts, catalog, sources

FLOW = ("prepare","intent","empty","cancel","expire","post-expiry")


def cancel_inputs(root):
    v=sources(root)
    v["early.rs"]=v["early.rs"].split(b"fn main() ->")[0]+(HERE/"cancel.rs").read_bytes()
    return v


def run(a):
    root=a.candidate.resolve()
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,check=True)
    common=a.work.resolve()
    meta=json.loads((common/"compiled.json").read_bytes())
    for name,row in meta["builds"].items():
        require(sha((common/name).read_bytes())==row["binary"],"known observer")
    observer=common/"cancel-step"
    observer.mkdir(mode=0o700)
    libs=artifacts(a.deps.resolve(),a.cargo)
    require({k:sha(v.read_bytes()) for k,v in libs.items()}==meta["builds"]["ordinary"]["rlibs"],
            "identical ordinary libraries")
    src=cancel_inputs(root)
    for k,v in src.items():
        (observer/k).write_bytes(v)
    cmd=["rustc","--edition=2021","-Copt-level=1","-Ccodegen-units=1","-Cdebuginfo=0",
         "-Cstrip=debuginfo","-Coverflow-checks=yes","catalog.rs","-L",f"dependency={a.deps.resolve()}",
         "-o","cancel"]
    for k,v in sorted(libs.items()):
        cmd+=["--extern",f"{k}={v}"]
    subprocess.run(cmd,cwd=observer,check=True)
    trace=[]
    observed={}
    with tempfile.TemporaryDirectory(dir=a.temp) as temp:
        state=Path(temp)
        catalog.fixture(state)
        for stage in FLOW:
            if stage=="intent":
                shutil.rmtree(state/"seeds")
            if (state/"scratch").exists():
                shutil.rmtree(state/"scratch")
            (state/"scratch").mkdir()
            role="stop" if stage=="intent" else "cancel" if stage=="cancel" else "ordinary"
            exe=(observer if role=="cancel" else common)/role
            start=time.monotonic_ns()
            res=subprocess.run([exe,stage],check=True,cwd=state,stdout=subprocess.PIPE,timeout=270)
            us=(time.monotonic_ns()-start)//1000
            row=json.loads(res.stdout)
            observed[stage]=row
            trace.append([stage,role,us,res.returncode,sha(short(row).encode())])
            print(stage,us,row["end"]["sequence"],row["end"]["balances"][0],flush=True)
    data=base64.b64encode(zlib.compress(short(observed).encode(),9))+b"\n"
    record=dict(binary=sha((observer/"cancel").read_bytes()),
                files={k:sha((HERE/k).read_bytes()) for k in ("cancel.py","cancel.rs")},
                inputs={k:sha(v) for k,v in src.items()},phases=trace,packed=sha(data))
    with (a.out/"cancel.txt").open("xb") as raw:
        raw.write(data)
    with (a.out/"cancel.json").open("x") as out:
        out.write(json.dumps(record,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","deps","work","out","temp"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--cargo",type=Path)
    run(p.parse_args())
