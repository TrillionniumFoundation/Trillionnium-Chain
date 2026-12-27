"""Store and return selected public lanes. No model generator or sockets."""
import argparse
from base64 import b64decode,b64encode
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time

LAYOUTS=("16384-pack-ranges","1024-pack-ranges")
EPOCHS=((2,3,5,6),(2,4,5,7),(3,6,7))


def line(x):
    return json.dumps(x,separators=(",",":"),sort_keys=True).encode()+b"\n"


def need(ok,what):
    if not ok:
        raise ValueError(what)


def sha(data):
    return sha256(data).hexdigest()


def write(file,body):
    with file.open("xb") as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())


def issue(stores,out):
    out.mkdir()
    def get(k,v,ext):
        return b64encode((stores/k/f"{v}.{ext}").read_bytes()).decode()
    spec={k:{str(v):get(k,v,"map") for v in range(2,8)} for k in LAYOUTS}
    write(out/"owner.json",line(spec))
    for i in range(3):
        obj={k:{str(v):get(k,v,str(i)) for v in range(2,8)} for k in LAYOUTS}
        write(out/f"{i}.json",line(dict(i=i,lanes=obj)))


def inventory(raw,i):
    data=json.loads(raw)
    need(raw==line(data) and data["i"]==i and set(data["lanes"])==set(LAYOUTS),"site")
    sizes={k:{g:len(b64decode(b,validate=True)) for g,b in table.items()}
           for k,table in data["lanes"].items()}
    need(all(sorted(map(int,row))==list(range(2,8)) for row in sizes.values()),"all versions")
    return dict(sizes=sizes,sha=sha(raw),bytes=len(raw),site=i)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("op",choices=("install","read"))
    p.add_argument("dir",type=Path)
    p.add_argument("i",type=int,choices=range(3))
    p.add_argument("--four",action="store_true")
    a=p.parse_args()
    i,d=a.i,a.dir
    utc,t=time.time_ns(),time.monotonic_ns()
    if a.op=="install":
        need(not a.four,"install all assigned bytes")
        raw=sys.stdin.buffer.readline(14000)
        idx=inventory(raw,i)
        d.mkdir()
        write(d/"lanes.json",raw)
        write(d/"index.json",line(idx))
        fd=os.open(d,os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        result=dict(index=idx,stored=len(raw)+len(line(idx)))
    else:
        need(not a.four or i==2,"selected additional site")
        raw=(d/"lanes.json").read_bytes()
        idx=(d/"index.json").read_bytes()
        need(inventory(raw,i)==json.loads(idx),"retained data")
        table=json.loads(raw)["lanes"]
        selected=(4,) if a.four else EPOCHS[i]
        reply=line(dict(i=i,lanes={k:{str(g):table[k][str(g)] for g in selected} for k in LAYOUTS}))
        sys.stdout.buffer.write(reply)
        sys.stdout.buffer.flush()
        result=dict(read=len(raw)+len(idx),sha=sha(reply),bytes=len(reply),origins=selected)
    result.update(site=i,op=a.op,elapsed_ns=time.monotonic_ns()-t,utc_ns=[utc,time.time_ns()])
    sys.stdout.buffer.write(line(result))


if __name__=="__main__":
    main()
