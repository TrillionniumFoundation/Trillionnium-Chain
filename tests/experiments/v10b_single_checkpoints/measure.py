"""Fresh subprocess per restart slice, paired schedule, serialized database use."""
from pathlib import Path
import argparse
import json
import os
import sys
import tempfile
import time

from checkpoint import HERE,ORDER,PERIODS,STEPS,check,compact,digest,pins
from reference import oracle


def process(repo,fixture,folder,plan,arm,index,target):
    args=[sys.executable,"-B",str(HERE/"checkpoint.py"),str(repo),str(fixture),
          str(folder),plan,arm,str(index)]
    options=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_ALLOW_PROTOCOL="",GIT_OPTIONAL_LOCKS="0")
    with target.open("wb") as handle:
        t=time.perf_counter_ns()
        pid=os.posix_spawn(sys.executable,args,options,
                           file_actions=[(os.POSIX_SPAWN_DUP2,handle.fileno(),1)])
        done,code,usage=os.wait4(pid,0)
        wall=time.perf_counter_ns()-t
    check(pid==done and os.waitstatus_to_exitcode(code)==0,"worker exit")
    info=json.loads(target.read_bytes())
    info.update(elapsed=wall,rss_kib=usage.ru_maxrss,
                cpu_ns=round((usage.ru_utime+usage.ru_stime)*1e9))
    return info


def run(repo,fixture,work):
    pins()
    check(sys.platform=="linux","Linux wait4")
    raw=fixture.read_bytes()
    check(digest(raw)=="b664b9e49179b8b0edafae2595bb01889469f66452a2fd9e2dd47481cb94ec09","source")
    data=json.loads(raw)
    expected={k:oracle(data,k) for k in PERIODS}
    samples=[]
    versions=set()
    for order in (ORDER,ORDER[::-1]):
        with tempfile.TemporaryDirectory(dir=work,prefix="cuts-") as tmp:
            root=Path(tmp)
            paths={pair:root/"-".join(pair) for pair in order}
            for folder in paths.values():
                folder.mkdir()
            for step in range(len(STEPS)-1):
                for plan,arm in order:
                    trial=process(repo,fixture,paths[plan,arm],plan,arm,step,root/"result")
                    versions.add((tuple(trial.pop("python")),trial.pop("sqlite")))
                    r=trial.pop("receipt")
                    check(r==expected[plan]["outputs"][step],"all task identities, generations and answers")
                    samples.append(trial)
                print("verified",len(samples),"workers",file=sys.stderr,flush=True)
    check(len(versions)==1,"environment consistency")
    return dict(design=digest((HERE/"DESIGN.md").read_bytes()),
                worker=digest((HERE/"checkpoint.py").read_bytes()),fixture=digest(raw),
                versions=list(versions)[0],reference=expected,samples=samples)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--fixture",type=Path,required=True)
    p.add_argument("--work",type=Path,required=True)
    a=p.parse_args()
    sys.stdout.buffer.write(compact(run(a.repo.resolve(),a.fixture.resolve(),a.work.resolve())))
