"""Pair the three reader policies with one sequence of local service lifetimes."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns as now,sleep
import argparse
import json
import subprocess
import sys

HERE=Path(__file__).resolve().parent
PREV=HERE.parent/"cell_matrix_site_directory"
sys.path.insert(0,str(PREV))
from placement import KINDS,Planner,Profile,sites,need

MODES=("static","locate","cached")


class Job:
    def __init__(self,ctx,cwd,tag,base,*args):
        self.base=base
        t=now()
        self.proc=subprocess.Popen([sys.executable,"-I","-B",str(HERE/"service.py"),tag,*map(str,args)],
                                   stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=cwd,text=True)
        ctx.callback(self.stop)
        self.port=json.loads(self.proc.stdout.readline())["port"]
        self.started=now()-t
        self.stopped=None

    def signal(self,text):
        self.proc.stdin.write(text+"\n")
        self.proc.stdin.flush()
        return json.loads(self.proc.stdout.readline())

    def stop(self):
        if self.proc.poll() is None:
            data=self.signal("exit")
            need(self.proc.wait(timeout=10)==0,"normal service exit")
            data.update(startup=self.started,exit=data["exit"]-self.base)
            for event in data["events"]:
                event[1]-=self.base
                if event[0] in ("R","W"):
                    event[3]-=self.base
            self.stopped=data
        return self.stopped

    def renew(self):
        return self.signal("renew")["until"]


def pause(deadline):
    while True:
        left=deadline-now()
        if left<=0:
            return
        sleep(left/1e9)


def measure(path,root,tag,rotation,withdraw):
    zero=now()
    schedule=[]
    receipts={}
    services={}
    with ExitStack() as ctx:
        directory=Job(ctx,path,tag,zero)
        env={}
        def add(i,phase):
            provider=Job(ctx,path,tag,zero,root/phase/str(i),directory.port)
            env[i]=provider
            return provider.renew()
        def read(mode,phase):
            if mode=="static":
                allowed=[0] if phase=="stale" else sorted(env)
                seed=[[s,env[s].port] for s in allowed]
            else:
                seed=directory.port
            request=dict(mode=mode,seed=seed,tag=tag,phase=phase)
            a=now()
            line=subprocess.check_output([sys.executable,"-I","-B",str(HERE/"reader.py")],
                                         cwd=path/mode,input=json.dumps(request),text=True)
            b=now()
            obj=json.loads(line)
            for step in obj["rows"]:
                if step["lease"]:
                    step["lease"]=[t-zero for t in step["lease"]]
            obj["window"]=[a-zero,b-zero]
            receipts[mode][phase]=obj
            schedule.append([mode,phase])
        def all_read(phase):
            for n in range(3):
                read(MODES[(n+rotation)%3],phase)
        for mode in MODES:
            (path/mode).mkdir()
            receipts[mode]={}
        stop_times=[add(i,"A") for i in range(3)]
        all_read("cold")
        all_read("save")
        retired={}
        for i in (1,2):
            proc=env.pop(i)
            retired[i]=proc.port
            if withdraw:
                proc.signal("leave")
            services[f"A{i}"]=proc.stop()
        # The survivor renews before the former leases expire. Nothing dials a retired port.
        if not withdraw:
            pause(min(stop_times)-750_000_000)
        until=env[0].renew()
        need(until>max(stop_times),"renewal extension")
        if not withdraw:
            pause(max(stop_times)+30_000_000)
        all_read("gap")
        for i in (1,2):
            add(i,"B")
            need(env[i].port not in retired.values(),"fresh listener address")
        read("static","stale")
        all_read("fresh")
        all_read("resume")
        for i,svc in env.items():
            services["A0" if not i else f"B{i}"]=svc.stop()
        index=directory.stop()
    return dict(schedule=schedule,readers=receipts,services=services,index=index,
                new_endpoints=2,duration=now()-zero)


def run(folder,kind,turns,tmp,withdraw=False):
    card=json.loads((PREV/"calibration"/f"{kind}.json").read_bytes())
    pick=card["selected"]
    p=Profile(kind)
    _,scheme=Planner(p).plan(pick)
    tag={"fixture":"REF1","normal32":"F321","normal16":"F161"}[kind]
    with TemporaryDirectory(dir=tmp) as tmpdir:
        root=Path(tmpdir)
        sizes=[]
        for letter,mask in (("A","0"),("B","1")):
            (root/letter).mkdir()
            sizes.append(sites(root/letter,scheme,p.width,mask))
        need((root/"A/0/inventory").read_bytes()==(root/"B/0/inventory").read_bytes(),"stable offer")
        for turn in range(turns):
            path=root/str(turn)
            path.mkdir()
            capture=measure(path,root,tag,turn,withdraw)
            capture.update(kind=kind,layout=pick,turn=turn,sizes=sizes)
            target=folder/f"{kind}-{turn}.json"
            with target.open("x") as f:
                json.dump(capture,f,separators=(",",":"))
                f.write("\n")
            print(target.name,target.stat().st_size,capture["duration"],capture["index"]["calls"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    p.add_argument("--turns",type=int,choices=(1,3),default=3)
    p.add_argument("--kind",choices=KINDS)
    p.add_argument("--withdraw",action="store_true")
    a=p.parse_args()
    a.out.mkdir()
    for kind in ([a.kind] if a.kind else KINDS):
        run(a.out,kind,a.turns,a.temp,a.withdraw)
