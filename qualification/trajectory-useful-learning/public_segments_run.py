"""Two-step consumer and local crashes on a fresh segmented native journal."""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from capacity_v3_owner_experiment import NativeRefusal
from checkpoint_transport import ImmutableObjects
from public_generation import EXITS
from public_generation_run import sizes
from public_segments import Segments
from public_step import Consumer, require
from public_step_run import FIXED, proposal, wait


@contextmanager
def session(binary,base,stage="normal",rank=None):
    with closing(ImmutableObjects(base/"objects")) as store:
        yield Consumer(FIXED,Segments(binary,base,FIXED.scope,stage,rank),store)


@contextmanager
def fresh(binary,n):
    with TemporaryDirectory(prefix="segment-application-") as path:
        base = Path(path)
        Segments(binary,base,FIXED.scope).register()
        for i in range(n):
            with session(binary,base) as app:
                require(app.apply(proposal(i))==("applied",i+1),"initial position")
        yield base


def worker(binary,base,stage,step,rank,salt):
    with session(binary,Path(base),stage,None if rank=="-" else rank) as app:
        response = app.apply(proposal(int(step),int(salt)))
        if stage=="no-reply":
            os._exit(EXITS[stage])
        print(json.dumps(response))


def spawn(binary,base,stage,i,rank="-",salt=0):
    return subprocess.Popen([sys.executable,"-B",__file__,"worker",binary,base,stage,str(i),rank,str(salt)],
                            stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)


def read(binary,base,n):
    with session(binary,base) as app:
        rows = app.history()
        require(len(rows)==n,"step count")
        for i,(record,cp) in enumerate(rows):
            require(record["index"]==cp.generation==i,"event ordinal")
        require(not list((base/"work").iterdir()),"scratch retained after read")
        info = sizes(base)
        require(info["published"]==dict(files=3*(n+1),bytes=168+1629*n),"published bytes")
        return rows


def interrupted(binary,i,phase):
    with fresh(binary,i) as base:
        advanced = phase in ("after-rename","no-reply")
        work = []
        for _ in range(1 if advanced else 3):
            wait(spawn(binary,base,phase,i),EXITS[phase])
            work.append(sizes(base)["work"])
        require(all(r==work[0] for r in work),"unbounded staging growth")
        read(binary,base,i+advanced)
        replies = []
        for k in range(2):
            outcome = wait(spawn(binary,base,"normal",i))
            require(outcome==["duplicate" if k or advanced else "applied",i+1],"cold retry")
            replies.append(outcome)
        rows = read(binary,base,i+1)
        require([record for record,_ in rows]==[proposal(j) for j in range(i+1)],"request changed")
        if i:
            require(wait(spawn(binary,base,"normal",0))==["duplicate",1],"earlier replay")
            read(binary,base,2)
        return dict(before=i+advanced,work=work,replies=replies,after=i+1)


def competing(binary,i,same):
    with fresh(binary,i) as base:
        children = [spawn(binary,base,"normal",i,str(j),0 if same else j) for j in range(2)]
        result = sorted(wait(child) for child in children)
        require(result==[["applied",i+1],["duplicate",i+1] if same else ["stale",None]],"writers")
        read(binary,base,i+1)
        return result


def controls(binary):
    refused = []
    for case in ("missing-middle","earlier","missing-suffix","unknown-work","partial-suffix"):
        with fresh(binary,2) as base:
            path = base/"published"
            if case=="missing-middle":
                os.rename(path/"1",base/"outside")
            elif case=="earlier":
                (path/"2"/"snapshot").write_bytes((path/"1"/"snapshot").read_bytes())
            elif case=="missing-suffix":
                os.rename(path/"2"/"suffix",base/"outside")
            elif case=="partial-suffix":
                new = path/"2"/"suffix"
                new.write_bytes(new.read_bytes()[:-1])
            else:
                (base/"work"/"unknown").write_bytes(b"leave alone")
            try:
                with session(binary,base) as app:
                    app.history()
            except (NativeRefusal,ValueError):
                if case=="unknown-work":
                    require((base/"work"/"unknown").read_bytes()==b"leave alone","unrecognized file")
                refused.append(case)
                continue
            raise ValueError("unexpected read success")
    return refused


def run(binary):
    return dict(exits=[{name:interrupted(binary,i,name) for name in EXITS} for i in (0,1)],
                races=[dict(same=competing(binary,i,True),different=competing(binary,i,False))
                       for i in (0,1)],refused=controls(binary),real_consumer=False,settlement=False)


if __name__=="__main__":
    if sys.argv[1]=="worker":
        worker(*sys.argv[2:])
    else:
        print(json.dumps(run(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
