"""Recover only the verified completed prefix after a local runner lost its final receipt."""
import argparse
import base64
import json
from pathlib import Path
import resource
import subprocess
import time
import zlib

from finish_active import (HERE,base,sha,require,short,delta,measure,PRE,OBS,PRODUCE,
                           ROSTERS,copy_stopped,DUP,encode)


def resume(a):
    work=a.work
    original=base.prior(a.candidate.resolve())
    proof=json.loads((work/"ordered-progress.json").read_bytes())
    rows={k:json.loads((work/(k+".out")).read_bytes()) for k in proof["trace"]}
    require(set(rows)==set(PRODUCE+OBS+("direct-recover","direct-advance-closed","pin-root"))
            and all(sha(short(row).encode())==proof["trace"][k][3] for k,row in rows.items()),
            "known prefix through the confirmed first-root exit")
    require(not any(a.out.iterdir()) and sha((work/"checkpoint/test").read_bytes())==proof["checkpoint"]["binary"],
            "no completed archive and same executable")
    root=work/"saved"
    branch=copy_stopped(work/"staged",root)
    require((root/"catalog-8.pin").read_bytes().hex()==rows["pin-root"]["after"][1]
            and not any((root/k).exists() for k in ROSTERS),"exact last confirmed catalog anchor")
    (root/"scratch").mkdir(mode=0o700)
    proof["continuation"]=dict(script=sha(Path(__file__).read_bytes()),source=branch,
                               boundary="pin-root",missing_terminal_receipt=True)
    for stage in ("inventory","verify"):
        name="staged-"+stage
        before=resource.getrusage(resource.RUSAGE_CHILDREN)
        start=time.monotonic_ns()
        p=subprocess.run([(work/"checkpoint/test").resolve(),stage],cwd=root,
                         stdout=subprocess.PIPE,check=True)
        elapsed=(time.monotonic_ns()-start)//1000
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu=[round((getattr(after,k)-getattr(before,k))*1e6) for k in ("ru_utime","ru_stime")]
        r=json.loads(p.stdout)
        rows[name]=r
        (work/(name+".out")).write_text(short(r)+"\n")
        proof["trace"][name]=[elapsed,cpu,p.returncode,sha(short(r).encode()),measure(root)]
        (work/"resume-progress.json").write_text(short(proof)+"\n")
        print(name,elapsed,r.get("money"),r.get("after",{}).get("sequence"),flush=True)
    patches={}
    last=None
    for name in PRODUCE+OBS:
        ref=original.get(name) if name in PRE else last if name in OBS and name!="advance-closed" else None
        patches[name]=delta(ref,rows[name])
        if name in OBS and name!="advance-closed":
            last=rows[name]
    for name,tag in DUP.items():
        patches[name]=delta(rows[tag],rows[name])
    patches["pin-root"]=delta(None,rows["pin-root"])
    data=encode(patches,original)
    proof["parts"]=[]
    while data:
        n=len(data)
        while len(zlib.compress(data[:n],9))>39000:
            n=n*3//4
        part=base64.b64encode(zlib.compress(data[:n],9))+b"\n"
        data=data[n:]
        with (a.out/("part%02d.txt"%len(proof["parts"]))).open("xb") as f:
            f.write(part)
        proof["parts"].append([len(part),sha(part)])
    with (a.out/"metadata.json").open("xb") as f:
        f.write((short(proof)+"\n").encode())


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("candidate","work","out"):
        p.add_argument("--"+n,type=Path,required=n!="cargo")
    a=p.parse_args()
    resume(a)
