"""Isolated process exits at native and local generation boundaries, no live service."""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from capacity_v3_owner_experiment import NativeRefusal
from checkpoint_transport import ImmutableObjects
from public_generation import Generations, EXITS
from public_step import Consumer, require
import public_step_run as control


@contextmanager
def app(binary, base, phase="normal", rank=None):
    client = Generations(binary,base,control.FIXED.scope,phase,rank)
    with closing(ImmutableObjects(base/"objects")) as store:
        yield Consumer(control.FIXED,client,store)


@contextmanager
def fresh(binary, prefix):
    with TemporaryDirectory(prefix="generation-audit-") as s:
        base = Path(s)
        Generations(binary,base,control.FIXED.scope).register()
        for i in range(prefix):
            with app(binary,base) as client:
                require(client.apply(control.proposal(i))==("applied",i+1),"prefix commit")
        yield base


def spawn(binary, base, phase, i, rank="-", salt=0):
    return subprocess.Popen([sys.executable,"-B",__file__,"worker",binary,base,phase,str(i),rank,str(salt)],
                            stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)


def worker(binary, base, phase, i, rank, salt):
    with app(binary,Path(base),phase,None if rank=="-" else rank) as client:
        value = client.apply(control.proposal(int(i),int(salt)))
        if phase=="no-reply":
            os._exit(EXITS[phase])
        print(json.dumps(value))


def sizes(base):
    def tree(name):
        files = [x.stat().st_size for x in (base/name).rglob("*") if x.is_file()]
        return {"files":len(files),"bytes":sum(files)}
    return {k:tree(k) for k in ("published","work","objects")}


def check(binary,base,expected):
    with app(binary,base) as client:
        r = client.status()
        require(client.client.count()==r["steps"]==expected,"cold position")
        require(r["model"]==[control.FIXED.parent,control.FIXED.candidate][expected%2],"cold model")
        require(not any(r[k] for k in ("activation","reward","consensus","execution_authenticated",
                                       "disclosure","independent_benefit")),"scope leak")


def crash(binary,i,phase):
    with fresh(binary,i) as base:
        control.wait(spawn(binary,base,phase,i),EXITS[phase])
        changed = phase in ("after-rename","no-reply")
        check(binary,base,i+changed)
        first = sizes(base)
        retries = []
        for j in range(2):
            value = control.wait(spawn(binary,base,"normal",i))
            require(value==["duplicate" if j or changed else "applied",i+1],"wrong retry")
            check(binary,base,i+1)
            retries.append(value)
        end = sizes(base)
        require(first["work"]==end["work"],"staging was reused")
        require(end["published"]["files"]==(i+2)*4,"published file count")
        return dict(before=i+changed,after=i+1,retries=retries,initial=first,final=end)


def comparison(binary,i):
    with control.start(binary,i) as base:
        control.wait(control.spawn(binary,base,"exit-before-export",i),81)
        try:
            with control.connect(binary,base) as client:
                client.status()
        except NativeRefusal:
            return "unknown"
        raise ValueError("expected original refusal")


def race(binary,i,same):
    with fresh(binary,i) as base:
        jobs = [spawn(binary,base,"normal",i,str(j),0 if same else j) for j in range(2)]
        replies = sorted(control.wait(job) for job in jobs)
        require(replies==[["applied",i+1],["duplicate",i+1] if same else ["stale",None]],
                "race output")
        check(binary,base,i+1)
        return replies


def negative(binary):
    results = []
    for target in ("gap","missing","earlier","inconsistent"):
        with fresh(binary,2) as base:
            p = base/"published"
            if target=="gap":
                os.rename(p/"1",base/"work"/"hidden")
            elif target=="missing":
                os.rename(p/"2"/"snapshot",base/"work"/"hidden")
            elif target=="earlier":
                (p/"2"/"snapshot").write_bytes((p/"1"/"snapshot").read_bytes())
            else:
                (p/"2"/"journal").write_bytes((p/"1"/"journal").read_bytes())
            try:
                with app(binary,base) as client:
                    client.status()
            except (ValueError,NativeRefusal):
                results.append(target)
                continue
            raise ValueError("incomplete published version accepted")
    return results


def study(binary):
    return dict(schema="local-generation-qualification-v1",authority=False,settlement=False,
                original=[comparison(binary,i) for i in range(2)],
                exits=[{phase:crash(binary,i,phase) for phase in EXITS} for i in range(2)],
                races=[dict(same=race(binary,i,True),different=race(binary,i,False)) for i in range(2)],
                refused=negative(binary))


if __name__=="__main__":
    if sys.argv[1]=="worker":
        worker(*sys.argv[2:])
    else:
        print(json.dumps(study(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
