"""Create a new on-disk directory per measured process. No service data leave the process tree."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

from service import ARMS,check,compact,digest

HERE=Path(__file__).resolve().parent


def one(repo,fixture,parent,arm):
    with tempfile.TemporaryDirectory(prefix="single-",dir=parent) as root:
        path=Path(root)
        cmd=[sys.executable,"-B",str(HERE/"service.py"),str(repo),str(fixture),root,arm]
        result=path/"result"
        with result.open("xb") as handle:
            pid=os.posix_spawn(sys.executable,cmd,dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_ALLOW_PROTOCOL="",
                                                       GIT_OPTIONAL_LOCKS="0"),
                               file_actions=[(os.POSIX_SPAWN_DUP2,handle.fileno(),1)])
            done,status,usage=os.wait4(pid,0)
        check(pid==done and os.waitstatus_to_exitcode(status)==0,"measured process")
        data=json.loads(result.read_bytes())
        check(data["arm"]==arm and data["platform"]=="linux","worker identity")
        data["peak_process_kib"]=usage.ru_maxrss
        return data


def run(repo,fixture,parent):
    check(sys.platform=="linux" and hasattr(os,"wait4"),"Linux worker accounting required")
    outcomes=json.loads((HERE/"outcomes.json").read_bytes())
    check(digest(fixture.read_bytes())==outcomes["inputs"],"source binding")
    trials=[]
    for index,order in enumerate((ARMS,ARMS[::-1])):
        for arm in order:
            data=one(repo,fixture,parent,arm)
            check(data["receipt"]==outcomes["outcomes"][ARMS.index(arm)],"exact readback")
            trials.append(data)
            print(index,arm,data["counts"]["accepted"],file=sys.stderr,flush=True)
    return dict(worker=digest((HERE/"service.py").read_bytes()),
                source=outcomes["inputs"],trials=trials)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--fixture",type=Path,required=True)
    p.add_argument("--work",type=Path,required=True)
    args=p.parse_args()
    sys.stdout.buffer.write(compact(run(args.repo.resolve(),args.fixture.resolve(),args.work.resolve())))
