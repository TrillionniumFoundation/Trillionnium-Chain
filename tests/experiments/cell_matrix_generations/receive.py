"""Read six public local versions from selected source files, then add one missing lane."""
import argparse
from base64 import b64decode
import json
from pathlib import Path
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
from device import LAYOUTS,EPOCHS,need,sha,line,write
from matrix import GENERATIONS,PAIRS
from read import Session


def inventory(root):
    return {k:sorted([p.name,p.stat().st_size] for p in (root/k).iterdir()) for k in LAYOUTS}


def run(a):
    utc,t=time.time_ns(),time.monotonic_ns()
    root=a.state
    need(a.add==(a.owner is None),"owner at first handoff only")
    if not a.add:
        owner=a.owner.read_bytes()
        obj=json.loads(owner)
        root.mkdir()
        for k in LAYOUTS:
            (root/k).mkdir()
            for g in GENERATIONS:
                write(root/k/f"{g}.map",b64decode(obj[k][str(g)],validate=True))
    before=inventory(root)
    ids=set()
    files=[]
    for _ in range(1 if a.add else 3):
        raw=sys.stdin.buffer.readline(14000)
        src=json.loads(raw)
        i=src["i"]
        need(i not in ids and i in range(3) and (not a.add or i==2),"source")
        ids.add(i)
        expected=(4,) if a.add else EPOCHS[i]
        files.append([i,len(raw),sha(raw)])
        for k in LAYOUTS:
            rows=src["lanes"][k]
            need(tuple(sorted(map(int,rows)))==expected,"selected material")
            for g in expected:
                write(root/k/f"{g}.{i}",b64decode(rows[str(g)],validate=True))
    after=inventory(root)
    s=time.monotonic_ns()
    results={}
    for k in LAYOUTS:
        unavailable=[g for g in GENERATIONS if any(
            not (root/k/f"{g}.{i}").is_file() for i in PAIRS[(g-2)%3])]
        need(unavailable==([] if a.add else [4]),"observed missing locations")
        config=(int(k.split("-")[0]),"pack","ranges")
        reader=Session(root,config,0)
        absent=unavailable[0] if unavailable else None
        results[k]=[reader.load(g,"full",outage=absent) for g in GENERATIONS]
    stop=time.monotonic_ns()
    return dict(add=a.add,owner=None if a.add else [len(owner),sha(owner)],files=files,
                before=before,after=after,results=results,elapsed_ns=stop-t,
                stages_ns=[s-t,stop-s],utc_ns=[utc,time.time_ns()])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("state",type=Path)
    p.add_argument("owner",nargs="?",type=Path)
    p.add_argument("--add",action="store_true")
    sys.stdout.buffer.write(line(run(p.parse_args())))
