"""Exhaust the nine source-pair transitions on separate temporary file stores."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from itertools import product
from source23 import line,need

HERE=Path(__file__).resolve().parent
PHASE=HERE.parent/"cell_matrix_phased"
RELAY=HERE.parent/"cell_matrix_relay"
ROOT="fb9f4db8d6422e6c720dfe8bf2dd8eb2dd23bcf204f3327067a73b4e9dab6b46"
CID="620265514963d4bf92b30611301b5ca28ec75b8454343b0c45c29e1d77197280"
PAIRS=("01","02","12")


def call(folder,program,argv,stdin=b""):
    return subprocess.check_output([sys.executable,"-I","-B",program,*argv],cwd=folder,
                                   input=stdin,timeout=120)


def run(mode,opts,base):
    dest=opts.out/mode
    dest.mkdir()
    sites=[]
    installed=[]
    for i in range(3):
        s=base/f"s{i}"
        s.mkdir()
        sites.append(s)
        shutil.copyfile(HERE/"source23.py",s/"source23.py")
        body=b"".join((opts.offers/mode/f"{i}{v}.json").read_bytes() for v in "PC")
        installed.append(call(s,"source23.py",["install","store",str(i)],body))
    (dest/"installs.jsonl").write_bytes(b"".join(installed))
    receiver=base/"receiver"
    receiver.mkdir()
    for src in (HERE/"phase23.py",PHASE/"phase.py",RELAY/"restore.py"):
        shutil.copyfile(src,receiver/src.name)
    extra=["--reader",opts.reader.resolve()] if opts.reader else []
    for p,q in product(PAIRS,repeat=2):
        name=p+"-"+q
        events=[]
        log=[]
        start=time.monotonic_ns()
        for v,action,pair in (("P","parent",p),("C","child",q)):
            chunks=[]
            for site in pair:
                begin=time.monotonic_ns()-start
                result=call(sites[int(site)],"source23.py",["read","store",site,v])
                body,receipt=result.splitlines(keepends=True)
                chunks.append(body)
                events.append(["read"+site+v,begin,time.monotonic_ns()-start,len(body)])
                log.append(receipt)
            begin=time.monotonic_ns()-start
            payload=b"".join(chunks)
            pins=[ROOT,CID] if v=="P" else []
            result=call(receiver,"phase23.py",[action,name,*pins,*extra],payload)
            events.append([action,begin,time.monotonic_ns()-start,len(payload)])
            log.append(result)
        for action in ("read-p","read-c"):
            begin=time.monotonic_ns()-start
            result=call(receiver,"phase.py",[action,name,*extra])
            events.append([action,begin,time.monotonic_ns()-start,0])
            log.append(result)
        record=line(events)+b"".join(log)
        need(record.count(b"\n")==9,"jobs")
        (dest/(name+".jsonl")).write_bytes(record)
        print(mode,name,events[-1][2],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--offers",type=Path,default=HERE/"records/export")
    p.add_argument("--reader",type=Path)
    p.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    opts=p.parse_args()
    opts.out.mkdir()
    for mode in ("pack","split"):
        with TemporaryDirectory(dir=opts.temp) as folder:
            run(mode,opts,Path(folder))
