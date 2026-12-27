"""Two encodings of the same public model, preserving the original compressed declarations."""
import argparse
import base64
import hashlib
import json
import lzma
from pathlib import Path
import time
import zlib
from source23 import describe,line,need

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/"cell_matrix_relay/records/export"


def public(v):
    m = bytearray()
    bodies = {}
    for i in range(3):
        original = json.loads((BASE/f"{i}{v}.json").read_bytes())
        m.extend(base64.b64decode(original["m"]))
        raw = zlib.decompress(base64.b64decode(original["p"]))
        at=0
        while at<len(raw):
            f,j = raw[at:at+2]
            n = int.from_bytes(raw[at+2:at+4],"big")
            need((f,j) not in bodies and (f+j)%3==i,"original allocation")
            bodies[f,j]=raw[at:at+4+n]
            at+=4+n
        need(at==len(raw),"original stream")
    return len(m).to_bytes(4,"big")+bytes(m)+b"".join(bodies[k] for k in sorted(bodies))


def layout(b,mode):
    mixed = lzma.compress(b,preset=1) if mode=="pack" else b
    need(len(mixed)%2==0,"even source")
    a,c = mixed[::2],mixed[1::2]
    lanes = (a,c,bytes(x^y for x,y in zip(a,c)))
    if mode=="split":
        lanes=tuple(lzma.compress(z,preset=1) for z in lanes)
    return len(mixed),lanes


def main():
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    a=p.parse_args()
    a.out.mkdir()
    utc,t=time.time_ns(),time.monotonic_ns()
    data={v:public(v) for v in "PC"}
    log={}
    for mode in ("pack","split"):
        dest=a.out/mode
        dest.mkdir()
        for v,b in data.items():
            start=time.monotonic_ns()
            size,lanes=layout(b,mode)
            cost=time.monotonic_ns()-start
            infos=[]
            for i,lane in enumerate(lanes):
                raw=line(dict(i=i,v=v,f=mode,n=size,b=base64.b64encode(lane).decode()))
                infos.append(describe(raw,i,v))
                (dest/f"{i}{v}.json").write_bytes(raw)
            log[mode+v]=dict(sha=hashlib.sha256(b).hexdigest(),raw=len(b),codec_ns=cost,rows=infos)
    report=line(dict(exports=log,elapsed_ns=time.monotonic_ns()-t,utc_ns=[utc,time.time_ns()]))
    (a.out/"export.json").write_bytes(report)
    print([(k,[e["bytes"] for e in v["rows"]]) for k,v in log.items()])


if __name__=="__main__":
    main()
