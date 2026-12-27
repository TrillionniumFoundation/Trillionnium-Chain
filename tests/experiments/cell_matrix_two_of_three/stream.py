"""Offline decode-to-digest comparison for public fixture lanes, excluding model loading."""
from argparse import ArgumentParser
from base64 import b64decode
from hashlib import sha256
from itertools import combinations
import json
import lzma
from pathlib import Path
import time
import tracemalloc

from phase23 import reconstruct,need,line

HERE=Path(__file__).resolve().parent
EXPORT=HERE/"records/export"
BLOCK=8192


def inflate(data,size):
    codec=lzma.LZMADecompressor()
    block=codec.decompress(data,max_length=size)
    while True:
        if block:
            yield block
        if codec.eof:
            need(not codec.unused_data,"one compressed stream")
            return
        need(not codec.needs_input,"complete compressed input")
        block=codec.decompress(b"",max_length=size)


def merge(positions,left,right):
    need(len(left)==len(right),"equal parity lanes")
    a,b=positions
    z=bytearray(2*len(left))
    if b==2:
        z[a::2]=left
        z[1-a::2]=bytes(u^v for u,v in zip(left,right))
    else:
        z[::2]=left
        z[1::2]=right
    return z


def small(mode,data):
    i,j=sorted(data)
    if mode=="pack":
        compressed=merge((i,j),data[i],data[j])
        yield from inflate(compressed,BLOCK)
    else:
        parts=(inflate(data[k],BLOCK//2) for k in (i,j))
        for a,b in zip(*parts,strict=True):
            yield merge((i,j),a,b)


def once(method,mode,extent,lanes):
    tracemalloc.start()
    tick=time.monotonic_ns()
    cpu=time.process_time_ns()
    source=(reconstruct(mode,extent,lanes),) if method=="full" else small(mode,lanes)
    digest=sha256()
    size=largest=count=0
    for b in source:
        size+=len(b)
        largest=max(largest,len(b))
        digest.update(b)
        count+=1
    _,peak=tracemalloc.get_traced_memory()
    elapsed=time.monotonic_ns()-tick
    cost=time.process_time_ns()-cpu
    tracemalloc.stop()
    return dict(method=method,raw=[size,digest.hexdigest()],blocks=count,largest=largest,
                traced_peak=peak,elapsed_ns=elapsed,cpu_ns=cost)


def main():
    p=ArgumentParser()
    p.add_argument("out",type=Path)
    args=p.parse_args()
    rows=[]
    for mode in ("pack","split"):
        for v in "PC":
            for idx,pair in enumerate(combinations(range(3),2)):
                packets=[json.loads((EXPORT/mode/f"{k}{v}.json").read_bytes()) for k in pair]
                lanes={r["i"]:b64decode(r["b"],validate=True) for r in packets}
                extent=packets[0]["n"]
                order=("full","stream") if (idx+(v=="P"))%2 else ("stream","full")
                obs=[once(method,mode,extent,lanes) for method in order]
                need(obs[0]["raw"]==obs[1]["raw"],"equal complete digests")
                rows.append(dict(mode=mode,v=v,pair=pair,obs=obs))
    with args.out.open("xb") as f:
        f.write(line(rows))
    print("PASS",len(rows),"decode pairs")


if __name__=="__main__":
    main()
