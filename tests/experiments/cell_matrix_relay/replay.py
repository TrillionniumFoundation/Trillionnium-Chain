"""Through a single coordinator clock on this machine, replay the public files."""
import argparse
from pathlib import Path
import json
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from source_site import line,require,digest

HERE = Path(__file__).resolve().parent


def replay(args):
    args.out.mkdir()
    steps = []
    def act(key,wd,cmd,stdin=b""):
        start = time.monotonic_ns()-t
        data = subprocess.check_output(cmd,input=stdin,cwd=wd,timeout=180)
        steps.append([key,start,time.monotonic_ns()-t,len(stdin),len(data)])
        return data
    with TemporaryDirectory(dir=args.temp) as tmp:
        base = Path(tmp)
        sites = []
        for i in range(3):
            d = base/str(i)
            d.mkdir()
            shutil.copyfile(HERE/"source_site.py",d/"source_site.py")
            sites.append(d)
        receive = base/"receiver"
        receive.mkdir()
        shutil.copyfile(HERE/"restore.py",receive/"restore.py")
        inbox = receive/"inbox"
        inbox.mkdir()
        pub = base/"generated"
        site_args = [sys.executable,"-I","-B","source_site.py"]
        utc,t = time.time_ns(),time.monotonic_ns()
        raw = act("generate",base,[sys.executable,"-B",HERE/"export.py",pub])
        note = json.loads(raw)
        root = note["root"]
        reports = []
        for i,path in enumerate(sites):
            body = b"".join((pub/f"{i}{v}.json").read_bytes() for v in "PC")
            reports.append(act(f"install-{i}",path,[*site_args,"install","new",str(i)],body))
        for v in "PC":
            for i,path in enumerate(sites):
                name = f"{i}{v}.json"
                buf = act(f"read-{i}{v}",path,[*site_args,"read","new",str(i),v])
                row,receipt = buf.splitlines(keepends=True)
                require(digest(row)==note["files"][name]["sha"],"returned")
                (inbox/name).write_bytes(row)
                reports.append(receipt)
        cmd = [sys.executable,"-I","-B","restore.py","inbox",root,"reply.json","--temp",args.temp]
        if args.reader:
            cmd += ["--reader",args.reader.resolve()]
        answer = act("restore",receive,cmd)
        timer = dict(elapsed_ns=time.monotonic_ns()-t,utc_ns=[utc,time.time_ns()],steps=steps)
        require(answer==(receive/"reply.json").read_bytes(),"reported receipt")
        for name,data in [("generation.json",raw),("sites.jsonl",b"".join(reports)),
                          ("restore.json",answer),("clock.json",line(timer))]:
            (args.out/name).write_bytes(data)
        print("local",timer["elapsed_ns"],"ns",root)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    p.add_argument("--reader",type=Path)
    replay(p.parse_args())
