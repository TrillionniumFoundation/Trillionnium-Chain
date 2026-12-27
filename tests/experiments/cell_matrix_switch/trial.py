"""File-only public provider and fresh-process consumers, using local pipes."""
import argparse
from pathlib import Path
import json
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns

from catalog import HERE,PUB,RUNS,catalog,command,sequence,expected,check,compact,h
from local import send,take


def exchange(folder,root,cmd,files):
    t = monotonic_ns()
    p = subprocess.Popen([sys.executable,"-I","-B",str(HERE/"local.py")],cwd=folder,
                         stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    log = []
    send(p.stdin,cmd)
    try:
        while True:
            data = take(p.stdout)
            if data[:1]==b"X":
                result = json.loads(data[1:])
                break
            check(data[:1]==b"G","request")
            i, = [i for i,f in enumerate(files) if f["key"]==data[1:33]]
            count = int.from_bytes(data[33:35],"big")
            indices = [int.from_bytes(data[k:k+2],"big") for k in range(35,len(data),2)]
            check(count==len(indices) and indices==sorted(set(indices)),"unique requests")
            with (root/str(i)/data[1:33].hex()).open("rb") as f:
                body = b"".join(os.pread(f.fileno(),16384,j*16384) for j in indices)
            send(p.stdin,body)
            log.append([i,indices,len(data)+4,len(body)+4])
    finally:
        p.stdin.close()
        check(p.wait(timeout=20)==0,"successful read")
        p.stdout.close()
    return [len(cmd)+4,log,len(data)+4,monotonic_ns()-t,result]


def run(args):
    cases = catalog()
    args.out.mkdir(exist_ok=False)
    with TemporaryDirectory(dir=args.temp) as tmp:
        root = Path(tmp)
        for i in range(5):
            (root/str(i)).mkdir()
        for files,_ in cases.values():
            for i,f in enumerate(files):
                (root/str(i)/f["key"].hex()).write_bytes(f["data"])
        for k in RUNS:
            folder = root/k
            folder.mkdir()
            (folder/"manifest").mkdir()
            (folder/"chunk").mkdir()
            rows = []
            for v,selection,complete in sequence(k):
                cmd = command(cases,v,selection,complete)
                response = exchange(folder,root,cmd,cases[v][0])
                check(response[-1]["typed"]==(expected(cases,v) if complete else None),"typed output")
                rows.append([v,*response])
            scripts = [HERE/f for f in ("catalog.py","local.py","trial.py")]
            scripts += [PUB/"materials.py",PUB.parent/"cell_dht_pinned_retrieval/fixture.py"]
            rec = dict(code={f.name:h(f.read_bytes()).hex() for f in scripts},
                       profile=k,python=sys.version.split()[0],rows=rows)
            buf = compact(rec)+b"\n"
            (args.out/(k+".json")).write_bytes(buf)
            print(k,len(rows),len(buf),flush=True)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    p.add_argument("--out",type=Path,required=True)
    run(p.parse_args())
