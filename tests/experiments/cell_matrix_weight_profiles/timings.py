"""Short prefix timings around measured byte crossovers for the parent snapshots."""
import argparse
from copy import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from samples import Profile,KINDS,compact,need
from measure import publish,Reader

OPTIONS=((16384,"bundle"),(16384,"page"),(1024,"page"))


def profiles(base,records,kind):
    p=Profile(kind)
    paths=[]
    points={1,16,64,len(p.order)}
    for u,mode in OPTIONS:
        d=base/f"{u}-{mode}"
        d.mkdir()
        paths.append(d)
        publish(d,p,2,p.gens[2],u,mode,{})
        case=json.loads((records/f"{kind}-{u}-{mode}.json").read_bytes())
        cross=case["scatter"]["cross"]
        if cross and cross[0]>1:
            points.update([cross[0]-1,cross[0]])
    results=[]
    for n in sorted(points):
        selected=copy(p)
        selected.order=p.order[:n]
        for turn in range(3):
            for j in range(3):
                slot=(j+turn)%3
                u,mode=OPTIONS[slot]
                reader=Reader(paths[slot],selected,u,mode)
                first=reader.scalar(None)
                second=reader.scalar(None)
                need(second["marks"][n]==[0,0,0,0],"warm application cache")
                results.append([n,turn,slot,*first["marks"][n],first["cpu"],first["elapsed"],
                                second["cpu"],second["elapsed"]])
    return results


if __name__=="__main__":
    q=argparse.ArgumentParser()
    q.add_argument("records",type=Path)
    q.add_argument("out",type=Path)
    q.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    a=q.parse_args()
    results={}
    for kind in KINDS:
        with TemporaryDirectory(dir=a.temp) as root:
            results[kind]=profiles(Path(root),a.records,kind)
            print(kind,len(results[kind]),flush=True)
    with a.out.open("xb") as out:
        out.write(compact(results)+b"\n")
