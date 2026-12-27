"""One controller with user-space pipes, three disposable sources and one directory."""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns
import zlib

from pipes import compact,hx,take,send,require,store

HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parent
if not (DEFAULT/"cell_v10b_passive_replica").is_dir():
    DEFAULT = HERE.parents[1]/"Chain/tests/experiments"
PIN = "9b5b994c370716273b6896aca1bfb61538f7eedd08ea77d776a88329601ccd03"
STEPS = [(10,"P"),(20,"P"),(21,"P"),(30,"P"),(31,"C"),(32,"C"),
         (799,"C"),(799,"P"),(800,"P"),(900,"C")]
ORDER = ("single","batch","wait","whole")


def prepare(base,root,distribution,mode):
    sys.path.insert(0,str(base/"cell_v10b_split_metadata"))
    import bundle
    data,offers = bundle.materialize(base/"cell_v10b_passive_replica")
    require(bundle.content_id(data)==PIN,"same owner content")
    public = (base/"cell_v10b_manifest_lifecycle/observed.json").read_bytes()
    require(hx(public)=="8971f0978f6f94165b5edbb22e6dbe56972b2cbbae3cb6bcfe2ecfb733d34b45","record")
    observations = [[v for record in tr for v,_ in record["views"]] for tr in json.loads(public)["trials"]]
    require(observations[0]==observations[1],"archived views")
    a,b,c = distribution
    access = {10:[],20:[],21:[a,b],30:[a],31:[a],32:[a,c] if mode=="rotate" else [a],
              799:[] if mode=="rotate" else [c if mode=="split" else a],800:[],900:[]}
    views = {v["at"]:[v,access[v["at"]]] for v in observations[0]}
    for site in range(4):
        d = root/f"role{site}"
        d.mkdir()
        store(d/"id",bytes.fromhex(PIN))
        if site==3:
            store(d/"views",compact(views))
            continue
        obj = offers[site]
        store(d/"lane",base64.b64decode(obj["share"]))
        slots = [zlib.decompress(base64.b64decode(x)) for x in obj["streams"].values()]
        for j in range(13):
            w = 81+int.from_bytes(slots[0][77:81],"big")
            store(d/f"job{j}",b"".join(x[:w] for x in slots))
            slots = [x[w:] for x in slots]
        require(not any(slots),"all 13 jobs")
    return access


def worker(script,folder,*args):
    return subprocess.Popen([sys.executable,"-I","-B",str(HERE/script),*map(str,args)],
                           cwd=folder,stdin=subprocess.PIPE,stdout=subprocess.PIPE)


def finish(p):
    p.stdin.close()
    require(p.wait(timeout=20)==0,"ordinary process exit")
    p.stdout.close()


def read(root,active,t,v,policy):
    start = monotonic_ns()
    p = worker("consumer.py",root,PIN,t,v,policy)
    calls = []
    try:
        while True:
            msg = take(p.stdout)
            require(msg,"consumer exit")
            if msg[:1]==b"X":
                report,cpu = json.loads(msg[1:])
                break
            site = msg[35]
            actor = active[site]
            send(actor.stdin,msg)
            reply = take(actor.stdout)
            send(p.stdin,reply)
            calls.append([chr(msg[0]),site,sum(1<<i for i in msg[36:]),4+len(msg),4+len(reply)])
    finally:
        finish(p)
    elapsed = monotonic_ns()-start
    files = [f for f in root.iterdir() if f.is_file()]
    return [t,v,report,calls,len(files),sum(f.stat().st_size for f in files),cpu,elapsed]


def case(folder,base,mode,distribution,policy):
    with TemporaryDirectory(dir=folder) as name:
        root = Path(name)
        access = prepare(base,root,distribution,mode)
        cache = root/"receiver"
        cache.mkdir()
        active = {}
        starts = []
        replies = []
        try:
            for t,v in STEPS:
                wanted = [3]+access[t]
                for s in list(active):
                    if s not in wanted:
                        finish(active.pop(s))
                for s in wanted:
                    if s not in active:
                        start = monotonic_ns()
                        active[s] = worker("pipes.py",root/f"role{s}",s)
                        require(active[s].stdout.read(1)==b"+","local ready")
                        starts.append([t,s,monotonic_ns()-start])
                replies.append(read(cache,active,t,v,policy))
        finally:
            for s in active.values():
                finish(s)
    return [policy,distribution,starts,replies]


def run(args):
    args.out.mkdir(exist_ok=False)
    for mode in ("rotate","split","steady"):
        rows = []
        for k in range(3):
            rotation = [(k+j)%3 for j in range(3)]
            for p in ORDER[k:]+ORDER[:k]:
                rows.append(case(args.temp,args.experiments,mode,rotation,p))
        obj = dict(mode=mode,python=sys.version.split()[0],id=PIN,
                   scripts={f:hx((HERE/f).read_bytes()) for f in ("exercise.py","pipes.py","consumer.py")},
                   rows=rows)
        buf = compact(obj)+b"\n"
        (args.out/f"{mode}.json").write_bytes(buf)
        print(mode,len(rows),len(buf),flush=True)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--experiments",type=Path,default=DEFAULT)
    p.add_argument("--temp",type=Path)
    run(p.parse_args())
