"""Receive and reopen only one lane of the fixed, public P/C sample."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import zlib


def require(ok,name):
    if not ok:
        raise ValueError(name)


def line(x):
    return json.dumps(x,separators=(",",":"),sort_keys=True).encode("ascii")+b"\n"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def describe(b,i,v):
    r = json.loads(b)
    require(b==line(r) and len(b)<15000 and set(r)=={"i","v","root","m","p"},"canonical line")
    require((r["i"],r["v"])==(i,v) and len(bytes.fromhex(r["root"]))==32,"lane")
    m,p = [base64.b64decode(r[k],validate=True) for k in ("m","p")]
    data = zlib.decompress(p)
    at = raw = 0
    coords = []
    while at<len(data):
        f,j = data[at:at+2]
        n = int.from_bytes(data[at+2:at+4],"big")
        require((f+j)%3==i and 0<n<=16384 and f<5,"piece allocation")
        coords.append((f,j))
        raw+=n
        at+=4+n
    require(at==len(data) and coords==sorted(set(coords)),"piece stream")
    return dict(root=r["root"],stage=v,site=i,sha=digest(b),bytes=len(b),pieces=len(coords),
                raw=raw,compressed=len(p),metadata_lane=len(m))


def save(path,b):
    with path.open("xb") as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("op",choices=("install","read"))
    parser.add_argument("folder",type=Path)
    parser.add_argument("i",type=int,choices=range(3))
    parser.add_argument("stage",choices=("P","C"),nargs="?")
    args = parser.parse_args()
    folder,i = args.folder,args.i
    start,t = time.time_ns(),time.monotonic_ns()
    if args.op=="install":
        require(args.stage is None,"install both")
        rows = [sys.stdin.buffer.readline(15000) for _ in range(2)]
        index = [describe(row,i,v) for row,v in zip(rows,"PC")]
        require(index[0]["root"]==index[1]["root"],"same selection")
        folder.mkdir()
        for b,v in zip(rows,"PC"):
            save(folder/(v+".json"),b)
        save(folder/"index.json",line(index))
        fd = os.open(folder,os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        report = dict(rows=index,stored=sum(map(len,rows))+len(line(index)))
    else:
        require(args.stage is not None,"read one lane")
        idx = (folder/"index.json").read_bytes()
        one = (folder/(args.stage+".json")).read_bytes()
        info = describe(one,i,args.stage)
        require(json.loads(idx)["PC".index(args.stage)]==info,"site copy")
        sys.stdout.buffer.write(one)
        sys.stdout.buffer.flush()
        report = dict(row=info,read=len(idx)+len(one))
    report.update(op=args.op,site=i,elapsed_ns=time.monotonic_ns()-t,utc_ns=[start,time.time_ns()])
    sys.stdout.buffer.write(line(report))


if __name__=="__main__":
    main()
