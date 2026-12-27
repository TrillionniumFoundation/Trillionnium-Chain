"""Enumerate measurements on a fixed six-version archive before client dispatch."""
from dataclasses import dataclass
from itertools import product
from pathlib import Path
import lzma
import struct
import sys
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"cell_matrix_weight_profiles"))
from samples import Profile,EPOCHS,KINDS,need,sha

STATIC=("16B","16P","1B","1P")
KEYS=STATIC+tuple("".join(x)+"BB" for x in product("BPT",repeat=4))
ENTRY=struct.Struct(">HB7I")
HEADER=struct.Struct(">4sBBBBI")
LISTING=8+8*6


@dataclass
class Origin:
    lane: bytes
    addresses: dict


def build(known,files,u,version,mode):
    """Group only pages unique to this release. Repeated pages use their first address."""
    first={}
    for m,raw in enumerate(files):
        for at in range(0,len(raw),u):
            part=raw[at:at+u]
            if part not in known and part not in first:
                first[part]=(m,at//16384)
    groups={}
    for part,tile in first.items():
        key=0 if mode=="B" else tile if mode=="T" else part
        groups.setdefault(key,[]).append(part)
    out=bytearray()
    info={}
    for members in groups.values():
        packed=lzma.compress(b"".join(members),preset=1)
        n=len(packed)//2
        need(2*n==len(packed),"XZ stripe")
        loc=version,len(out)//2,n
        pos=0
        for part in members:
            info[part]=(*loc,pos)
            pos+=len(part)
        out.extend(packed)
    return Origin(bytes(out),info)


def encode(g,unit,width,flag,parts,where):
    runs=[]
    for part in parts:
        origin,pos,n,start=where[part]
        group=(origin,pos,n)
        if runs and runs[-1][1]==group and runs[-1][3]==start:
            runs[-1][0]+=1
            runs[-1][3]+=len(part)
        else:
            runs.append([1,group,start,start+len(part)])
    wire=HEADER.pack(b"MGS2",g,width,unit//1024,flag,len(parts))
    wire+=b"".join(ENTRY.pack(count,v,pos,n,pos,n,pos,n,start)
                   for count,(v,pos,n),start,_ in runs)
    return zlib.compress(wire,9)


class Planner:
    def __init__(self,p):
        self.p=p
        self.bank={}
        self.slices={}
        self.den=3*128*p.width
        for u in (16384,1024):
            seen=set()
            for g,files in p.gens.items():
                self.slices[u,g]=[f[k:k+u] for f in files for k in range(0,len(f),u)]
                modes="BPT" if u==1024 else "BP"
                for mode in modes:
                    # The final two releases each introduce only their 30 B runtime.
                    if g>=6 and mode!="B":
                        self.bank[u,g,mode]=self.bank[u,g,"B"]
                    else:
                        self.bank[u,g,mode]=build(seen,files,u,g,mode)
                seen.update(self.slices[u,g])

    def plan(self,name):
        unit=16384 if name.startswith("16") else 1024
        static=name in STATIC
        modes=name[-1]*6 if static else name
        flag=int(name[-1]=="P") if static else 2
        where={}
        views={}
        data={}
        full=one=0
        for g,mode in zip(EPOCHS,modes,strict=True):
            snapshot=self.bank[unit,g,mode]
            where.update(snapshot.addresses)
            data[g]=snapshot.lane
            parts=self.slices[unit,g]
            views[g]=encode(g,unit,self.p.width,flag,parts,where)
            complete={where[p][:3] for p in parts}
            full+=sum(2*n for _,_,n in complete)
            one+=sum(2*where[p][2]*(unit//1024) for p in parts if len(p)==unit)
        map_bytes=sum(map(len,views.values()))
        placed=3*(sum(map(len,data.values()))//2+map_bytes+LISTING)
        per_case=map_bytes+6*3*LISTING
        return [placed,per_case+full,self.den*per_case+one],(unit,flag,views,data)

    def calibrate(self):
        scores={name:self.plan(name)[0] for name in KEYS}
        def score(k):
            stored,full,one=scores[k]
            return (stored+full)*self.den+one
        best=min(KEYS,key=score)
        return best,scores


def xor(a,b):
    return (int.from_bytes(a,"little")^int.from_bytes(b,"little")).to_bytes(len(a),"little")


def sites(base,option,width,phase="-"):
    """Write the files actually offered. Each site has <= 1 role per origin."""
    unit,flag,views,data=option
    logical=physical=0
    for i in range(3):
        site=base/str(i)
        site.mkdir()
        items={}
        head=bytearray(b"DIR1"+bytes([width,unit//1024,flag,i]))
        for g in EPOCHS:
            blob=data[g]
            role=(i+g)%3
            available=phase=="-" or (i-g)%3 in (0,1)
            if phase!="-" and g==4:
                available=(i-g)%3==int(phase)
            items[f"{g}.map"]=views[g]
            if available:
                body=blob[role::2] if role!=2 else xor(blob[::2],blob[1::2])
                items[f"{g}.lane"]=body
            head.extend(struct.pack(">BBHI",g,role if available else 255,len(views[g]),
                                    len(blob)//2 if available else 0))
        need(len(head)==LISTING,"catalog")
        items["inventory"]=head
        for name,content in items.items():
            path=site/name
            logical+=path.write_bytes(content)
            physical+=path.stat().st_blocks*512
    return [logical,physical]
