"""Preserve each complete attempted pair and verify its exact readback rejection."""
import argparse
import json
from pathlib import Path

from verify_tmpfs import vp,check,compact,HERE,ORDER

STEP=32*1024


def pack(src,dst):
    dst.mkdir(exist_ok=False)
    medium=(src/"medium.json").read_bytes()
    (dst/"medium.json").write_bytes(medium)
    for name in ORDER:
        incoming=src/name
        if not (incoming/"receipt.json").is_file():
            continue
        raw=(incoming/"job-0.json").read_bytes()
        meta=(incoming/"receipt.json").read_bytes()
        check(b'"/' not in raw+meta,"no absolute paths in the structured output")
        (dst/f"{name}.json").write_bytes(meta)
        for offset in range(0,len(raw),STEP):
            body=vp.v.prior.encode(raw[offset:offset+STEP])
            check(len(body)<50000,"small receipt pieces")
            (dst/f"{name}-{offset//STEP:02d}.z64").write_bytes(body)
        check(restore(dst,name)==raw,"original result")


def restore(folder,name):
    files=sorted(folder.glob(name+"-*.z64"))
    check([f.name for f in files]==[f"{name}-{j:02d}.z64" for j in range(len(files))],"ordered pieces")
    return b"".join(vp.v.prior.decode(f.read_bytes()) for f in files)


def verify(folder):
    trace=vp.v.prior.packed(folder/"medium.json")
    check(trace["filesystem"]=="tmpfs" and trace["status"]=="running" and trace["order"]==list(ORDER),
          "last incomplete launcher snapshot")
    measured=[]
    rejected=[]
    for name in ORDER:
        path=folder/(name+".json")
        if not path.exists():
            continue
        meta=vp.v.prior.packed(path)
        raw=restore(folder,name)
        check(vp.digest(raw)==meta["runs"][0]["stdout"] and meta["runs"][0]["exit"]==0,
              "original successful process preserved")
        t=json.loads(raw)["joining"]["tail"]
        excess=[[r[0],meter[2]] for r,meter in zip(t["trace"],t["meters"],strict=True)
                if meter[2]>t["peak"]]
        try:
            vp.case(name,raw,meta)
        except ValueError as error:
            check(str(error)=="sampled RSS" and len(excess)>0,"observed reason for rejection")
            rejected.append(name)
        else:
            check(not excess,"accepted arm")
        measured.append(dict(name=name,final_kib=t["peak"],excess=excess,stdout=vp.digest(raw)))
    check(rejected and [w["name"] for w in measured]==[j["stage"] for j in trace["runs"]],
          "whole attempt excluded")
    return measured


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pack",type=Path)
    p.add_argument("--folder",type=Path,default=HERE/"rejected_a")
    args=p.parse_args()
    if args.pack:
        pack(args.pack,args.folder)
    print(json.dumps(verify(args.folder),indent=2))
