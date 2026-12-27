"""Run isolated 4 to 3 to 2 member schedules with a fixed surviving reader entry."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns as now
import argparse
import json
import struct
import subprocess
import sys
import zlib

HERE=Path(__file__).resolve().parent
PREV=HERE.parent/"cell_matrix_site_directory"
SINGLE=HERE.parent/"cell_directory_discovery"
sys.path.insert(0,str(SINGLE))
sys.path.insert(1,str(PREV))
from placement import Planner,Profile,sites,KINDS
from wire import request,require
from experiment import Job

CASES=("adjacent","repair","opposite","targeted")
VERSIONS=range(2,8)
TTL=4_000_000_000


class Node:
    def __init__(self,stack,base,slot,tag):
        self.worker=subprocess.Popen([sys.executable,"-B","-I",str(HERE/"directory.py"),str(slot),tag],
                                     stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,cwd=base)
        stack.callback(self.stop)
        self.port=int(self.worker.stdout.readline())
        self.log=None

    def stop(self):
        if self.log is None and self.worker.poll() is None:
            self.worker.stdin.write("exit\n")
            self.worker.stdin.flush()
            self.log=json.loads(self.worker.stdout.readline())
            require(self.worker.wait(timeout=10)==0,"normal exit")
        return self.log


def query(base,port,tag,warm=(),prior="",save="",cold=False,probe=True):
    info=dict(port=port,tag=tag.decode(),warm=warm,previous=prior,save=save,cold=cold,locate=probe)
    out=subprocess.check_output([sys.executable,"-I","-B",str(HERE/"visitor.py")],cwd=base,
                                input=json.dumps(info),text=True)
    return json.loads(out)


def schedule(archive,path,kind,case):
    tag={"normal32":b"F321","normal16":b"F161","fixture":b"REF1"}[kind]
    start=now()
    path.mkdir()
    with ExitStack() as stack:
        index=Job(stack,path,tag.decode(),start)
        providers=[Job(stack,path,tag.decode(),start,archive/str(i),index.port) for i in range(3)]
        members={i:Node(stack,path,i,tag.decode()) for i in range(4)}
        entries=[p.renew() for p in providers]
        single=query(path,index.port,tag,[4,5,7,4],cold=True)
        require(now()<min(entries),"single lease")
        single_service=index.stop()
        accounting={}
        def send(i,op,data):
            return request(members[i].port,tag,op,data,accounting)
        def configure(epoch):
            keys=sorted(members)
            mask=sum(1<<i for i in keys)
            for i,nxt in zip(keys,keys[1:]+keys[:1]):
                data=struct.pack(">BBH",epoch,mask,members[nxt].port)
                require(send(i,b"C",data)==b"K","new membership")
        def visit(epoch):
            warm,prior,save=([4],"","step1") if epoch==1 else (
                             ([5],"step1","step2") if epoch==2 else ([7,4],"step2",""))
            reports={}
            for i,node in members.items():
                if i==3:
                    job=query(path,node.port,tag,warm,prior,save,epoch==3)
                else:
                    job=query(path,node.port,tag)
                reports[str(i)]=job
            return reports

        configure(1)
        inventories=[request(p.port,tag,b"I",b"",accounting) for p in providers]
        mask_list=[]
        published=now()
        for v in VERSIONS:
            encoded=request(providers[0].port,tag,b"M",bytes([v]),accounting)
            body=zlib.decompress(encoded)
            require(body[:5]==b"MGS2"+bytes([v]),"manifest target")
            origins={row[1] for row in struct.iter_unpack(">HB7I",body[12:])}
            mask=sum(1<<(g-2) for g in origins)
            mask_list.append(mask)
            shard=bytes([1,v,mask])+inventories[0][4:7]+struct.pack(">Q",published+TTL)
            pos=8+8*(v-2)
            for p,data in zip(providers,inventories):
                shard+=struct.pack(">H",p.port)+data[pos:pos+8]
            require(send((v-2)%4,b"P",shard)==bytes([v]),"publish primary and successor")
        rounds=[visit(1)]
        logs={"0":members.pop(0).stop()}
        configure(2)
        rounds.append(visit(2))
        if case in ("repair","targeted"):
            handoffs=((1,2),(1,6),(3,5)) if case=="repair" else ((1,2),(1,6))
            for source,version in handoffs:
                require(send(source,b"H",bytes([2,version]))==bytes([version]),"active copy")
        leaving=2 if case=="opposite" else 1
        logs[str(leaving)]=members.pop(leaving).stop()
        configure(3)
        rounds.append(visit(3))
        age=now()-published
        require(age<TTL,"directory snapshots remained live throughout")
        for i,d in members.items():
            logs[str(i)]=d.stop()
        served=[p.stop() for p in providers]
    return dict(kind=kind,case=case,single=single,single_service=single_service,control=accounting,
                masks=mask_list,phases=rounds,members=logs,services=served,age=age,wall=now()-start)


def run(kind,dest,tmp,cases):
    p=Profile(kind)
    selected=json.loads((PREV/"calibration"/f"{kind}.json").read_bytes())["selected"]
    _,layout=Planner(p).plan(selected)
    with TemporaryDirectory(dir=tmp) as parent:
        root=Path(parent)
        physical=sites(root,layout,p.width)
        for case in cases:
            receipt=schedule(root,root/case,kind,case)
            receipt.update(layout=selected,physical=physical)
            file=dest/f"{kind}-{case}.json"
            with file.open("x") as f:
                json.dump(receipt,f,separators=(",",":"))
                f.write("\n")
            print(file.name,file.stat().st_size,"B",receipt["age"],"ns",receipt["control"],flush=True)


if __name__=="__main__":
    q=argparse.ArgumentParser()
    q.add_argument("output",type=Path)
    q.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    q.add_argument("--kind",choices=KINDS)
    q.add_argument("--case",choices=CASES)
    a=q.parse_args()
    a.output.mkdir()
    for kind in ((a.kind,) if a.kind else KINDS):
        run(kind,a.output,a.temp,(a.case,) if a.case else CASES)
