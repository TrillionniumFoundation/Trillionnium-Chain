"""A file-only holder for one of three lanes of two public releases."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import time


def need(ok,name):
    if not ok:
        raise ValueError(name)


def line(row):
    return json.dumps(row,sort_keys=True,separators=(",",":")).encode("ascii")+b"\n"


def describe(raw,i,v):
    p = json.loads(raw)
    need(raw==line(p) and len(raw)<14000 and set(p)=={"i","v","f","n","b"},"packet")
    need((p["i"],p["v"])==(i,v) and p["f"] in ("pack","split"),"assigned lane")
    body = base64.b64decode(p["b"],validate=True)
    need(p["n"]>0 and p["n"]%2==0,"even extent")
    if p["f"]=="pack":
        need(2*len(body)==p["n"],"compressed half")
    return dict(i=i,v=v,f=p["f"],extent=p["n"],lane=len(body),bytes=len(raw),
                sha=hashlib.sha256(raw).hexdigest())


def store(where,body):
    with where.open("xb") as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("op",choices=["install","read"])
    p.add_argument("root",type=Path)
    p.add_argument("i",type=int,choices=[0,1,2])
    p.add_argument("v",choices=["P","C"],nargs="?")
    a = p.parse_args()
    utc,t = time.time_ns(),time.monotonic_ns()
    if a.op=="install":
        need(a.v is None,"both phases")
        rows = [sys.stdin.buffer.readline(14000) for _ in range(2)]
        entries = [describe(b,a.i,v) for b,v in zip(rows,"PC")]
        need(entries[0]["f"]==entries[1]["f"],"one layout")
        a.root.mkdir()
        for b,v in zip(rows,"PC"):
            store(a.root/(v+".json"),b)
        store(a.root/"index.json",line(entries))
        fd=os.open(a.root,os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        report=dict(rows=entries,stored=sum(map(len,rows))+len(line(entries)))
    else:
        need(a.v is not None,"select P or C")
        index=(a.root/"index.json").read_bytes()
        raw=(a.root/(a.v+".json")).read_bytes()
        info=describe(raw,a.i,a.v)
        need(info==json.loads(index)["PC".index(a.v)],"saved packet")
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()
        report=dict(row=info,read=len(raw)+len(index))
    report.update(op=a.op,site=a.i,elapsed_ns=time.monotonic_ns()-t,utc_ns=[utc,time.time_ns()])
    sys.stdout.buffer.write(line(report))


if __name__=="__main__":
    main()
