"""Local separate-process test of the file job interface."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns
from device import line

HERE=Path(__file__).resolve().parent


def replay(a):
    a.out.mkdir()
    logs={}
    def call(tag,folder,cmd,raw=b""):
        b=monotonic_ns()-start
        result=subprocess.check_output([sys.executable,"-I","-B",*cmd],input=raw,cwd=folder,timeout=60)
        logs[tag]=[b,monotonic_ns()-start,len(raw),len(result)]
        return result
    with TemporaryDirectory(dir=a.temp) as d:
        w=Path(d)
        for i in range(3):
            (w/str(i)).mkdir()
            shutil.copyfile(HERE/"device.py",w/str(i)/"device.py")
        receiver=w/"tasks"
        receiver.mkdir()
        for f in ("device.py","matrix.py","read.py","receive.py"):
            shutil.copyfile(HERE/f,receiver/f)
        shutil.copyfile(a.offers/"owner.json",receiver/"owner.json")
        start=monotonic_ns()
        receipts=[]
        for i in range(3):
            receipts.append(call(f"install{i}",w/str(i),["device.py","install","data",str(i)],
                                 (a.offers/f"{i}.json").read_bytes()))
        for k,actors in (("initial",(0,1,2)),("add",(2,))):
            packets=[]
            for i in actors:
                cmd=["device.py","read","data",str(i)]
                if k=="add":
                    cmd+=["--four"]
                buf=call(k+str(i),w/str(i),cmd)
                packet,receipt=buf.splitlines(keepends=True)
                packets.append(packet)
                receipts.append(receipt)
            argv=["receive.py","state","--add" if k=="add" else "owner.json"]
            result=call(k,receiver,argv,b"".join(packets))
            (a.out/(k+".json")).write_bytes(result)
        (a.out/"sites.jsonl").write_bytes(b"".join(receipts))
        (a.out/"clock.json").write_bytes(line(logs))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--offers",type=Path,default=HERE/"records/offers")
    p.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    replay(p.parse_args())
