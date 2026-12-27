"""Translate two public lanes to one unchanged phase.py invocation."""
import argparse
import base64
import hashlib
import json
import lzma
from pathlib import Path
import resource
import subprocess
import sys
import time
import zlib

HERE=Path(__file__).resolve().parent
PHASE=HERE/"phase.py"
if not PHASE.is_file():
    PHASE=HERE.parent/"cell_matrix_phased/phase.py"


def need(ok,name):
    if not ok:
        raise ValueError(name)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def line(info):
    return json.dumps(info,sort_keys=True,separators=(",",":")).encode("ascii")+b"\n"


def accept(v):
    lanes={}
    observations=[]
    selected=None
    for _ in range(2):
        raw=sys.stdin.buffer.readline(14000)
        p=json.loads(raw)
        i=p["i"]
        need(p["v"]==v and i in range(3) and i not in lanes and line(p)==raw,"phase and site")
        need(p["f"] in ("pack","split") and len(raw)<14000,"layout")
        if selected is None:
            selected=p["f"],p["n"]
        need(selected==(p["f"],p["n"]),"matching lanes")
        lanes[i]=base64.b64decode(p["b"],validate=True)
        observations.append([i,len(raw),sha(raw)])
    return selected,lanes,observations


def reconstruct(kind,n,lanes):
    data={k:lzma.decompress(b) if kind=="split" else b for k,b in lanes.items()}
    need(all(2*len(x)==n for x in data.values()),"lane extent")
    if 2 in data:
        other=1 if 0 in data else 0
        data[other]=bytes(x^y for x,y in zip(data[1-other],data[2]))
    buf=bytearray(n)
    buf[::2]=data[0]
    buf[1::2]=data[1]
    return lzma.decompress(buf) if kind=="pack" else bytes(buf)


def convert(raw,root,v):
    # Recreate the frozen phase.py input format locally. No other site request.
    n=int.from_bytes(raw[:4],"big")
    metadata=raw[4:4+n]
    z=4+n
    pieces=[bytearray() for _ in range(3)]
    previous=None
    while z<len(raw):
        f,j=raw[z:z+2]
        size=int.from_bytes(raw[z+2:z+4],"big")
        need(0<size<=16384 and (previous is None or previous<(f,j)),"piece order")
        previous=f,j
        pieces[(f+j)%3].extend(raw[z:z+4+size])
        z+=4+size
    need(z==len(raw),"piece extent")
    rows=[]
    for i,b in enumerate(pieces):
        lane=metadata[i*n//3:(i+1)*n//3]
        m=base64.b64encode(lane).decode()
        p=base64.b64encode(zlib.compress(b,9)).decode()
        rows.append(line(dict(i=i,v=v,m=m,p=p,root=root)))
    return b"".join(rows)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("op",choices=("parent","child"))
    p.add_argument("state",type=Path)
    p.add_argument("pins",nargs="*")
    p.add_argument("--reader",type=Path)
    a=p.parse_args()
    utc,t,cpu=time.time_ns(),time.monotonic_ns(),time.process_time_ns()
    v="P" if a.op=="parent" else "C"
    if v=="P":
        need(len(a.pins)==2,"root and CID")
        root=a.pins[0]
        extra=0
    else:
        need(not a.pins,"saved selection")
        pins=(a.state/"pins").read_bytes()
        root=pins[:32].hex()
        extra=len(pins)
    (kind,n),lanes,received=accept(v)
    start=time.monotonic_ns()
    raw=reconstruct(kind,n,lanes)
    done=time.monotonic_ns()
    packet=convert(raw,root,v)
    cmd=[sys.executable,"-I","-B",str(PHASE),a.op,str(a.state),*a.pins]
    if a.reader:
        cmd+=["--reader",str(a.reader.resolve())]
    launch=time.monotonic_ns()
    reply=subprocess.check_output(cmd,input=packet,timeout=80)
    finish=time.monotonic_ns()
    receiver=json.loads(reply)
    need(receiver["op"]==a.op and receiver["root"]==root,"selected result")
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    obs=dict(layout=kind,received=received,extent=n,raw=[len(raw),sha(raw)],
             extra_pin_read=extra,internal=[len(packet),len(reply)],receiver=receiver,
             wrapper_peak_bytes=rss if sys.platform=="darwin" else rss*1024,
             wrapper_cpu_ns=time.process_time_ns()-cpu,utc_ns=[utc,time.time_ns()],
             stages_ns=[start-t,done-start,launch-done,finish-launch],elapsed_ns=finish-t)
    sys.stdout.buffer.write(line(obs))


if __name__=="__main__":
    main()
