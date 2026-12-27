"""Independently replay full releases and page/word boundaries without CUDA."""
from pathlib import Path
from statistics import median
import json
import sys
import struct
from math import isfinite

HERE=Path(__file__).resolve().parent
SAMPLES=HERE.parent/"cell_matrix_weight_profiles"
sys.path.insert(0,str(SAMPLES))
from samples import Profile,need,sha

PAIRS=((2,3),(3,4),(4,5),(5,6),(6,7),(2,7))
COLUMNS=(0,5,21,32,63,101,132,205,256,345,491,512,767,868,919,1023)
PINS={"handoff.json":"903642d8d496302037bfb533e6b4d15425d7aa60aa8a5177afcd5f554ac0a523",
      "staging.json":"c2bbee4b307b3cb17a3dc034cbb89f2231bcdc2d0e7b7395df23bcaa09a8fcec",
      "handoff.py":"8667ed705cb7337a2275b66e82d1369f927dcd222848d7d5f093985136638520",
      "staging.py":"792aba2d284b1ea8bf19bc02cc68e6efeea7a9df2bdef2551aad49ca51cd8750"}


def charge(prev,cur,stride,n):
    need(len(cur)==len(prev)==393216*n and len(cur)%(stride*n)==0,"shape")
    page=stride*n
    pos=[i for i in range(0,len(cur),page) if prev[i:i+page]!=cur[i:i+page]]
    output=bytearray(prev)
    for i in pos:
        output[i:i+page]=cur[i:i+page]
    need(bytes(output)==cur,"full materialization")
    return [len(pos)*stride,len(pos)*(page+8)]


def probe(target,n):
    fmt="<"+("e" if n==2 else "f")
    values=[struct.unpack_from(fmt,target,n*(r*1024+c))[0]for c in COLUMNS for r in range(384)]
    need(all(map(isfinite,values)) and len(values)==6144,"one-hot outputs")
    return sha(b"".join(struct.pack(fmt,v) for v in values))


def stats(wall,tries,width):
    need(len(wall)==width and all(len(w)==tries and all(type(t)==int and t>0 for t in w)for w in wall),"wall ns")
    mid=[median(w) for w in wall]
    return dict(median_ns=mid,saved_ns=[mid[0]-t for t in mid[1:]],
                paired_saved_ns=[median(a-b for a,b in zip(wall[0],w))for w in wall[1:]],
                faster=[sum(a>b for a,b in zip(wall[0],w))for w in wall[1:]])


def report():
    for name,pin in PINS.items():
        data=(HERE/name).read_bytes()
        need(sha(data)==pin,name)
        if name.endswith(".py"):
            need(data.startswith((SAMPLES/"samples.py").read_bytes()),"identical generator")
    jobs=[json.loads((HERE/file).read_bytes())for file in ("handoff.json","staging.json")]
    for j in jobs:
        need((j["engine"],j["gpu"],j["torch"])==("cuda","Tesla T4","2.14.1+cu130"),"device claim")
        need(j["elapsed"]>sum(sum(w) for q in j["results"].values()for row in q["pairs"]for w in row[-1]),"elapsed")
    rows=[]
    for kind in ("normal32","normal16"):
        p=Profile(kind)
        generation=[sha(b"".join(f))for f in p.gens.values()]
        a,b=[j["results"][kind] for j in jobs]
        need(a["releases"]==generation==b["releases"],"release")
        mats={g:b"".join(w[88:]for w in f[:3]) for g,f in p.gens.items()}
        for (src,dst),one,two in zip(PAIRS,a["pairs"],b["pairs"],strict=True):
            need(one[:2]==two[:2]==[src,dst],"version")
            old,cur=mats[src],mats[dst]
            n=p.width
            bounds=[[393216,393216*n]]+[charge(old,cur,size,n)for size in (1024,32)]
            need(bounds==one[2] and two[2]*32==bounds[-1][0],"byte accounting")
            staged=stats(two[3],21,4)
            ready=stats(one[3],23,3)
            # If the same offset plan can serve k identical independent copies,
            # charge the on-demand measurement once, then use the known plan.
            gain,first=staged["saved_ns"][:2]
            k=max(1,(-first)//gain+2) if gain>0 else None
            if k is not None:
                need(first+(k-1)*gain>0 and (k==1 or first+(k-2)*gain<=0),"integer crossover")
            rows.append(dict(kind=kind,versions=[src,dst],probe=probe(cur,n),
                             groups_32=two[2],inputs_bytes=[w[1] for w in bounds],ready=ready,
                             staged=staged,conditional_identical_reuses_including_first=k))
    return dict(versions=12,timed_calls=len(rows)*(3*23+4*21),results=rows,qualification=False)


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,indent=2))
