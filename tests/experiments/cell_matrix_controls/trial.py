"""Same six public file reads or four direct reads, with metered control retention."""
import argparse
from pathlib import Path
import json
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns

from reader import SWITCH, take, send
from catalog import catalog,command,sequence,check,compact,h

HERE = Path(__file__).resolve().parent
STRATEGIES = (("replace",53680),("larger",53680),("replace",95046))


def exchange(folder,root,cmd,files,limit,policy):
    request = json.loads(cmd)
    pieces = bytes(request.pop("members"))
    full = request.pop("complete")
    body = compact(request)
    envelope = h(body)+h(cmd)+bytes((int(full),len(pieces)))+pieces
    t = monotonic_ns()
    p = subprocess.Popen([sys.executable,"-I","-B",str(HERE/"reader.py"),str(limit),policy],
                         cwd=folder,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    log,miss = [],[]
    send(p.stdin,envelope)
    try:
        while True:
            packet = take(p.stdout)
            if packet[:1]==b"X":
                result = json.loads(packet[1:])
                break
            if packet[:1]==b"C":
                check(not miss and not log and packet[1:]==h(body),"control request")
                send(p.stdin,body)
                miss = [len(packet)+4,len(body)+4]
                continue
            check(packet[:1]==b"G","piece request")
            i, = [i for i,f in enumerate(files) if f["key"]==packet[1:33]]
            count = int.from_bytes(packet[33:35],"big")
            indices = [int.from_bytes(packet[k:k+2],"big") for k in range(35,len(packet),2)]
            check(count==len(indices) and indices==sorted(set(indices)),"indices")
            with (root/str(i)/packet[1:33].hex()).open("rb") as f:
                data = b"".join(os.pread(f.fileno(),16384,j*16384) for j in indices)
            send(p.stdin,data)
            log.append([i,indices,len(packet)+4,len(data)+4])
    finally:
        p.stdin.close()
        check(p.wait(timeout=20)==0,"worker")
        p.stdout.close()
    return [len(envelope)+4,miss,log,len(packet)+4,monotonic_ns()-t,result]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    args = p.parse_args()
    cases = catalog()
    args.out.mkdir(exist_ok=False)
    scripts = [HERE/"reader.py",HERE/"trial.py",SWITCH/"local.py",SWITCH/"catalog.py"]
    with TemporaryDirectory(dir=args.temp) as temp:
        root = Path(temp)
        for i in range(5):
            (root/str(i)).mkdir()
        for v in ("P","D"):
            for i,f in enumerate(cases[v][0]):
                (root/str(i)/f["key"].hex()).write_bytes(f["data"])
        for k in ("both","left-first","right-first"):
            for policy,limit in STRATEGIES:
                name = f"{k}-{policy}-{limit}"
                folder = root/name
                folder.mkdir()
                for sub in ("manifest","chunk","public"):
                    (folder/sub).mkdir()
                rows = []
                for v,indices,complete in sequence(k):
                    cmd = command(cases,v,indices,complete)
                    row = exchange(folder,root,cmd,cases[v][0],limit,policy)
                    rows.append([v,*row])
                rec = dict(code={f.name:h(f.read_bytes()).hex() for f in scripts},policy=policy,
                           budget=limit,profile=k,python=sys.version.split()[0],rows=rows)
                (args.out/(name+".json")).write_bytes(compact(rec)+b"\n")
                print(name,len(rows),[sum(s)+n for _,n,s,*_ in rows],flush=True)


if __name__=="__main__":
    main()
