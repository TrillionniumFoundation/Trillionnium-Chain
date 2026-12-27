"""Stage one public archive at a time, inspect client receipts, retain compact records."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns

from placement import KINDS,Profile,Planner,STATIC,sites,sha,need

HERE=Path(__file__).resolve().parent
EXAMPLE=8*16384


def digest(p,g,query):
    files=p.gens[g]
    a,b,c,r,e=files
    sample=lambda x:x[EXAMPLE:EXAMPLE+1024]
    target={"all":files,"one":[sample(a)],"matrix":[a,r,e],
            "mixed":[sample(a),sample(a[2048:]),sample(b),sample(c),r,e]}[query]
    return sha(b"".join(target))


def worker(root,phase,p,observed,state):
    t=monotonic_ns()
    data=subprocess.check_output([sys.executable,"-I","-B",str(HERE/"client.py"),
                                  str(root),phase,"--state",str(state)],cwd=root)
    elapsed=monotonic_ns()-t
    r=json.loads(data)
    r["time"].append(elapsed)
    for name,rows in r.items():
        if name in ("time","write","read"):
            continue
        for row in rows:
            g,key=row[:2]
            result=row[-3]
            if result is not None:
                need(result==digest(p,g,key),"byte identity")
                obs=f"{g}-{key}"
                if obs in observed:
                    need(observed[obs]==result,"repeated identity")
                observed[obs]=result
                row[-3]=obs
            else:
                need(phase in ("fresh","save"),"unexpected deferral")
    return r


def profile(p,cal,destination,tmp):
    planner=Planner(p)
    scores=json.loads(cal.read_bytes())
    for selected in dict.fromkeys((*STATIC,scores["selected"])):
        cost,scheme=planner.plan(selected)
        need(cost==scores["cards"][selected],"deployment cost")
        capture=dict(outputs={},name=selected,kind=p.kind)
        with TemporaryDirectory(dir=tmp) as d:
            folder=Path(d)
            state=folder/"handoff"
            for phase,task in (("-","bench"),("0","save"),("1","fresh")):
                root=folder/task
                root.mkdir()
                capture[task+"sites"]=sites(root,scheme,p.width,phase)
                capture[task]=worker(root,task,p,capture["outputs"],state)
            capture["resume"]=worker(root,"resume",p,capture["outputs"],state)
            need(capture["save"]["write"][0]==capture["resume"]["read"],"reopen")
        path=destination/f"{p.kind}-{selected}.json"
        with path.open("x") as f:
            json.dump(capture,f,separators=(",",":"))
            f.write("\n")
        print(path.name,path.stat().st_size,capture["resume"]["jobs"][0][4:10],flush=True)


if __name__=="__main__":
    q=argparse.ArgumentParser()
    q.add_argument("out",type=Path)
    q.add_argument("--cal",type=Path,default=HERE/"calibration")
    q.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    a=q.parse_args()
    a.out.mkdir()
    for kind in KINDS:
        profile(Profile(kind),a.cal/f"{kind}.json",a.out,a.temp)
