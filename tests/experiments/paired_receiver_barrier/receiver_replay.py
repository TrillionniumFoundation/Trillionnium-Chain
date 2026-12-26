"""Standalone Linux replay with the earlier exact public fixture and default library."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/"receiver_costs"
ROOT = HERE.parents[2]
PRIOR = HERE.parent/"history_prefetch/trace-256.json"
PARTS = [HERE/f"trace-{i}.json" for i in range(1,5)]
ORDER = ((0,1,3,2), (1,2,0,3), (2,3,1,0), (3,0,2,1),
         (1,2,0,3), (3,0,2,1), (0,1,3,2), (2,3,1,0))


def check(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return sha256(data).hexdigest()


def originals():
    check(digest((BASE/"reproduce.py").read_bytes()) ==
          "9a1923afc2a1ff28901d8d8e3108a791e8bb66feffe7182900d672f331be4697", "shared inputs")
    sys.path.insert(0,str(BASE))
    import reproduce
    native, previous = reproduce.inputs()
    return native, previous, reproduce.cpu()


def validate(obj, part):
    earlier = json.loads(PRIOR.read_bytes())
    check(obj["ids"] == earlier["ids"] and obj["sizes"] == earlier["sizes"], "fixed packets")
    check(part in range(1,5) and obj["part"]==part and len(obj["trials"])==8, "part")
    for i, (arm,rows,commits,count) in enumerate(obj["trials"]):
        check(arm==ORDER[2*(part-1)+i//4][i%4] and count==2560, "balance or output")
        check(len(rows)==16 and len(commits)==2, "heights")
        for wall,cpu_ns,a,b in rows:
            check(all(type(t) is int and t>=0 for t in (wall,cpu_ns,*a,*b)), "clock")
            check(min(wall,cpu_ns)>0, "positive durations")
            for owner in (a,b):
                check(len(owner)==6 and owner==sorted(owner) and owner[0]<owner[-1]<=wall,
                      "ordered stages")
            if arm%2==0:
                check(a[-1]<=b[0] if arm==0 else b[-1]<=a[0], "serial arm overlap")
        for (n,admit,m,activate),span in zip(commits,(rows[:7],rows[7:])):
            check(n==m==len(span), "both durable authenticated commits")
            check(0<admit<=sum(b[2]-b[1] for _,_,_,b in span), "nested admit")
            check(0<activate<=sum(b[3]-b[2] for _,_,_,b in span), "nested activate")


def fresh(deps, out):
    check(sys.platform=="linux","Linux reference")
    subprocess.run(["bash","scripts/project-preflight.sh"],cwd=ROOT,check=True)
    native, previous, cpu = originals()
    with tempfile.TemporaryDirectory(prefix="paired-owner-") as folder:
        work = Path(folder)
        (work/"observer.rs").write_bytes((HERE/"observer.rs").read_bytes())
        (work/"transfers.rs").write_bytes(native.tx_source())
        (work/"cpu.rs").write_bytes(cpu)
        if deps:
            exe = native.cached(work,deps.resolve(),previous)
        else:
            sys.path.insert(0,str(native.PRIOR))
            import run
            run.LIBS = (*run.LIBS, "rustix")
            os.environ["CARGO_TARGET_DIR"] = str(work/"target")
            exe, _ = run.build(ROOT,HERE,work)
        result = subprocess.run([exe],cwd=work,env={**os.environ,"TMPDIR":folder},
                                check=True,capture_output=True)
        lines = result.stdout.splitlines()
        check(not result.stderr and len(lines)==4, "output")
        for i,row in enumerate(lines,1):
            validate(json.loads(row),i)
        if out:
            with out.open("xb") as f:
                f.write(result.stdout)
    print("Both backends reproduced all native checks and restart epochs.")


if __name__=="__main__":
    import argparse
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cached-deps", type=Path)
    cli.add_argument("--out", type=Path, help="optional new file for four native lines")
    args = cli.parse_args()
    fresh(args.cached_deps,args.out)
