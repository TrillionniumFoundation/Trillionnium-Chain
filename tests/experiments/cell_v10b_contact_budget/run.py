"""All transfers use local pipes between self-started workers on disposable public data."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns
import argparse
import json
import shutil
import subprocess
import sys

from contact import OLD,HERE
sys.path.insert(0,str(OLD))
from pipes import send,take,require,store,compact,hx
from exercise import prepare,PIN,finish,read,DEFAULT

PROFILES = ((8399,8354),(8445,8354),(8446,8354),(12668,12531),
            (12669,12530),(12669,12531))
POLICIES = ("pair","cheap","coverage","offline")


def worker(cwd,*args):
    return subprocess.Popen([sys.executable,"-I","-B",str(HERE/"contact.py"),*map(str,args)],
                            stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=cwd)


def query(cwd,actors,t,policy,b,r,advice):
    start = monotonic_ns()
    child = worker(cwd,PIN,t,policy,b,r,advice)
    ledger = []
    amount = [0,0,0]
    limits = {}
    try:
        while True:
            body = take(child.stdout)
            require(body,"worker completion")
            if body[:1]==b"X":
                data,cpu = json.loads(body[1:])
                break
            site = body[35]
            kind = chr(body[0])
            if kind in ("S","D"):
                estimated = len(body)+8+4177*(1 if kind=="S" else 2)
                require(amount[site]+estimated<=limits[site] and
                        sum(amount)+estimated<=(b if t==32 else 8399),"before dispatch")
            actor = actors[site]
            send(actor.stdin,body)
            result = take(actor.stdout)
            tx,rx = len(body)+4,len(result)+4
            if kind=="L":
                limits = {result[k]:int.from_bytes(result[k+1:k+3],"big") for k in range(0,len(result),3)}
            elif kind in ("S","D"):
                require(tx+rx==estimated,"actual charge")
                amount[site] += tx+rx
            ledger.append([kind,site,body[36:].hex(),tx,rx])
            send(child.stdin,result)
    finally:
        finish(child)
    return [data,ledger,cpu,monotonic_ns()-start,sum(p.stat().st_size for p in cwd.iterdir())]


def path(args,later):
    with TemporaryDirectory(dir=args.temp) as d:
        base = Path(d)
        prepare(args.experiments,base,[0,1,2],"rotate")
        store(base/"role3/later",str(later).encode())
        actors = {}
        startup = []
        def start(s):
            t = monotonic_ns()
            p = worker(base/f"role{s}","actor",s)
            require(p.stdout.read(1)==b"+","ready")
            actors[s] = p
            startup.append([s,monotonic_ns()-t])
        rows = []
        try:
            for s in [3,0,1]:
                start(s)
            seed = base/"seed"
            seed.mkdir()
            parent = read(seed,actors,21,"P","batch")
            require(parent[2][0]=="loaded","parent seed")
            start(2)
            for b,r in PROFILES:
                for p in POLICIES:
                    label = f"b{b}-r{r}-{p}"
                    tmp = base/label
                    shutil.copytree(seed,tmp)
                    hint = later if p=="offline" else -1
                    first = query(tmp,actors,32,p,b,r,hint)
                    rows.append([b,r,p,first])
            for s in [0,1,2]:
                if s!=later:
                    finish(actors.pop(s))
            for row in rows:
                b,r,p = row[:3]
                tmp = base/f"b{b}-r{r}-{p}"
                last = query(tmp,actors,799,p,b,r,-1)
                fallback = read(tmp,actors,799,"P","batch")
                require(fallback[2][4:]==parent[2][4:],"same parent")
                row.extend([last,fallback])
        finally:
            for p in actors.values():
                finish(p)
        return dict(seed=parent,ready=startup,later=later,rows=rows)


def run(args):
    args.out.mkdir(exist_ok=False)
    sources = [HERE/"run.py",HERE/"contact.py",OLD/"exercise.py",OLD/"consumer.py",OLD/"pipes.py",
               OLD.parent/"cell_v10b_recovery_io/repair.py"]
    for i in range(3):
        result = path(args,i)
        result.update(python=sys.version.split()[0],code={p.name:hx(p.read_bytes()) for p in sources})
        data = compact(result)+b"\n"
        (args.out/f"{i}.json").write_bytes(data)
        print(i,len(result["rows"]),len(data),flush=True)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--temp",type=Path)
    p.add_argument("--experiments",type=Path,default=DEFAULT)
    run(p.parse_args())
