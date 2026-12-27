"""Fresh phase process, fresh receiver directory, separate requests across phases."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

HERE = Path(__file__).resolve().parent
RELAY = HERE.parent/"cell_matrix_relay"
ROOT = "fb9f4db8d6422e6c720dfe8bf2dd8eb2dd23bcf204f3327067a73b4e9dab6b46"
CID = "620265514963d4bf92b30611301b5ca28ec75b8454343b0c45c29e1d77197280"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    p.add_argument("--reader",type=Path)
    args = p.parse_args()
    args.out.mkdir()
    with TemporaryDirectory(dir=args.temp) as folder:
        home = Path(folder)
        shutil.copyfile(HERE/"phase.py",home/"phase.py")
        shutil.copyfile(RELAY/"restore.py",home/"restore.py")
        t = time.monotonic_ns()
        log = []
        for i,op in enumerate(("parent","read-p","child","read-p","read-c")):
            cmd = [sys.executable,"-I","-B","phase.py",op,"state"]
            start = time.monotonic_ns()-t
            body = b""
            if op in ("parent","child"):
                v,order = ("P",[1,2,0]) if i==0 else ("C",[2,0,1])
                for lane in order:
                    body+=(RELAY/f"records/export/{lane}{v}.json").read_bytes()
            if i==0:
                cmd.extend([ROOT,CID])
            if args.reader:
                cmd.extend(["--reader",args.reader.resolve()])
            at = time.monotonic_ns()-t
            output = subprocess.check_output(cmd,cwd=home,input=body,timeout=90)
            stop = time.monotonic_ns()-t
            name = f"{i}-{op}.json"
            log.append([name,start,at,stop,len(body),len(output)])
            (args.out/name).write_bytes(output)
        (args.out/"steps.json").write_text(json.dumps(log,separators=(",",":"))+"\n")
        print("processes",len(log),"elapsed ns",stop)


if __name__=="__main__":
    main()
