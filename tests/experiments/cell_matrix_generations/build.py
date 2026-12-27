"""Emit per-origin two-of-three data and separately addressed full version maps."""
import argparse
import json
import os
from pathlib import Path
from time import monotonic_ns,process_time_ns
import zlib
from matrix import (GENERATIONS,HEADER,ROW,UNITS,LAYOUTS,FORMATS,CONFIGS,VERSION_BYTES,
                    encode,originals,views,pages,name,need)


def save(path,body):
    with path.open("xb") as f:
        need(f.write(body)==len(body),"complete output")
        f.flush()
        os.fsync(f.fileno())
    return path.stat().st_blocks*512


def stage(folder,versions,config):
    u,mode,fmt=config
    folder.mkdir()
    seen={}
    rows=[]
    for g in GENERATIONS:
        t,c=monotonic_ns(),process_time_ns()
        release=pages(versions[g],u)
        new=list(dict.fromkeys(q for q in release if q not in seen))
        files=[bytearray() for _ in range(3)]
        groups=[[p] for p in new] if fmt=="indexed" else [new]
        for group in groups:
            data=b"".join(group)
            lanes=encode(data,mode)
            record=[g]
            for i,lane in enumerate(lanes):
                record.extend((len(files[i]),len(lane)))
                files[i].extend(lane)
            raw_offset=0
            for page in group:
                seen[page]=(*record,raw_offset)
                raw_offset+=len(page)
        head=HEADER.pack(b"MGS1",g,UNITS.index(u),LAYOUTS.index(mode),FORMATS.index(fmt),len(release))
        if fmt=="ranges":
            out=bytearray()
            i=0
            while i<len(release):
                k=seen[release[i]]
                j=i+1
                expected=k[-1]+len(release[i])
                while j<len(release) and seen[release[j]]==(*k[:-1],expected):
                    expected+=len(release[j])
                    j+=1
                out.extend((j-i).to_bytes(2,"big")+ROW.pack(*k))
                i=j
            raw=head+out
        else:
            raw=head+b"".join(ROW.pack(*seen[p]) for p in release)
        view=zlib.compress(raw,9)
        alloc=save(folder/f"{g}.map",view)
        for i,data in enumerate(files):
            alloc+=save(folder/f"{g}.{i}",data)
        need(sum(map(len,release))==VERSION_BYTES,"complete content")
        rows.append(dict(g=g,refs=len(release),new=len(new),raw=sum(map(len,new)),groups=len(groups),
                         data=list(map(len,files)),view=[len(raw),len(view)],allocation=alloc,
                         deps=sorted(set(seen[p][0] for p in release)),cpu=process_time_ns()-c,
                         elapsed=monotonic_ns()-t))
    return rows


def build(root,configs):
    versions=views(*originals())
    root.mkdir()
    observations={name(c):stage(root/name(c),versions,c) for c in configs}
    (root/"publication.json").write_text(json.dumps(observations,separators=(",",":"))+"\n")
    return observations


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--only",choices=[name(c) for c in CONFIGS])
    a=p.parse_args()
    rows=build(a.out,[c for c in CONFIGS if not a.only or name(c)==a.only])
    for k,v in rows.items():
        print(k,[r["raw"] for r in v],[r["deps"] for r in v],
              sum(sum(r["data"])+r["view"][1] for r in v))
