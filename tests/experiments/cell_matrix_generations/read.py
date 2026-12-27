"""Request-local reconstruction from earlier origin files, with a measured page cache."""
from collections import OrderedDict
from hashlib import sha256
from pathlib import Path
from time import monotonic_ns,process_time_ns
import argparse
import json
import os
import struct
import zlib
from matrix import (GENERATIONS,CONFIGS,HEADER,ROW,SIZES,UNITS,LAYOUTS,FORMATS,PAIRS,
                    VERSION_BYTES,request,lengths,decode,need,name)


def parse(data,config,g,sizes):
    unit,mode,fmt=config
    raw=zlib.decompress(data)
    tags=HEADER.unpack_from(raw)
    need(tags==(b"MGS1",g,UNITS.index(unit),LAYOUTS.index(mode),FORMATS.index(fmt),len(sizes)),"view")
    rows=[]
    i=HEADER.size
    while i<len(raw):
        count=1
        if fmt=="ranges":
            count=int.from_bytes(raw[i:i+2],"big")
            i+=2
        desc=ROW.unpack_from(raw,i)
        i+=ROW.size
        pos=desc[-1]
        for _ in range(count):
            rows.append((*desc[:-1],pos))
            pos+=sizes[len(rows)-1]
    need(len(rows)==len(sizes) and i==len(raw),"map length")
    return rows


class Session:
    def __init__(self,root,config,capacity):
        self.path=Path(root)/name(config)
        self.config=config
        self.capacity=capacity
        self.cache=OrderedDict()
        self.used=0
        self.sizes=lengths(config[0])
        self.views={}
        self.seen=set()

    def load(self,g,kind,partial=0,hold=False,outage=None):
        start,cpu=monotonic_ns(),process_time_ns()
        control=0
        if g not in self.views:
            wire=(self.path/f"{g}.map").read_bytes()
            self.views[g]=parse(wire,self.config,g,self.sizes)
            control=len(wire)
        view=self.views[g]
        if kind=="keep":
            picks=[(i,0,self.sizes[i]) for i,r in enumerate(view) if r[0]==4][:partial]
        else:
            picks=request(self.config[0],kind)
        distinct=list(dict.fromkeys(i for i,_,_ in picks))
        pending={}
        active={}
        for i in distinct:
            entry=view[i]
            if entry in self.cache:
                active[i]=self.cache[entry]
            else:
                pending.setdefault(entry[:-1],[]).append(i)
        need(len(distinct)>0,"nonempty")
        absent=[i for k,indices in pending.items() if k[0]==outage for i in indices]
        stats=dict(g=g,control=control,refs=len(distinct),hits=len(active),
                   short=[len(absent),sum(self.sizes[i] for i in absent)],
                   data=0,repeated=0,calls=0,decoded=0,peak=self.used)
        if not absent:
            for desc,indices in pending.items():
                source=desc[0]
                lanes={}
                for site in PAIRS[(source-2)%3]:
                    off,n=desc[1+2*site:3+2*site]
                    with (self.path/f"{source}.{site}").open("rb") as f:
                        part=os.pread(f.fileno(),n,off)
                    need(len(part)==n,"actual range")
                    lanes[site]=part
                    stats["data"]+=n
                    stats["calls"]+=1
                    stats["repeated"]+=n*int(desc in self.seen)
                self.seen.add(desc)
                raw=decode(lanes,self.config[1])
                stats["decoded"]+=len(raw)
                for i in indices:
                    pos=view[i][-1]
                    value=raw[pos:pos+self.sizes[i]]
                    need(len(value)==self.sizes[i],"decoded span")
                    active[i]=value
            # Admissions are deferred until the complete request has been collected.
            if not hold:
                for i in distinct:
                    k=view[i]
                    b=active[i]
                    if k in self.cache:
                        self.cache.move_to_end(k)
                    elif len(b)<=self.capacity:
                        while self.used+len(b)>self.capacity:
                            self.used-=len(self.cache.popitem(last=False)[1])
                        self.cache[k]=b
                        self.used+=len(b)
                    stats["peak"]=max(stats["peak"],self.used)
            output=b"".join(active[i][p:p+n] for i,p,n in picks)
            stats["output"]=[len(output),sha256(output).hexdigest()]
            if kind=="full":
                need(len(output)==VERSION_BYTES,"full size")
                totals=[]
                for m in range(3):
                    base=m*SIZES[0]
                    header=json.loads(output[base+8:base+88])
                    need(header["weight"]["shape"]==[128,1024] and header["weight"]["dtype"]=="F32",
                         "tensor schema")
                    sums=sum(struct.unpack_from("<131072f",output,base+88))
                    totals.append(int(sums*32))
                need(json.loads(output[-30:])==dict(generation=g,dtype="F32"),"runtime")
                need(json.loads(output[-74:-30])==dict(profile="three-matrices",files=[0,1,2]),"rules")
                stats["numeric"]=totals
            if kind=="scatter":
                stats["numeric"]=[int(x*32) for x in struct.unpack("<16f",output)]
        stats.update(used=self.used,cpu=process_time_ns()-cpu,elapsed=monotonic_ns()-start)
        return stats


def run(root,config):
    pub=json.loads((Path(root)/"publication.json").read_bytes())[name(config)]
    total=sum(v["raw"] for v in pub)
    out={}
    for k in ("full","scatter"):
        for limit in (0,131072,VERSION_BYTES,total):
            session=Session(root,config,limit)
            out[k+"-"+str(limit)]=[session.load(g,k) for _ in range(2) for g in GENERATIONS]
    for limit in (0,4,8,9):
        session=Session(root,config,total)
        rows=[session.load(4,"keep",partial=limit)] if limit else []
        rows.extend(session.load(g,"full",hold=True,outage=4) for g in GENERATIONS)
        out["partial-"+str(limit)]=rows
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("config",choices=[name(c) for c in CONFIGS])
    p.add_argument("out",type=Path)
    a=p.parse_args()
    c=next(c for c in CONFIGS if name(c)==a.config)
    with a.out.open("x") as f:
        f.write(json.dumps(run(a.root,c),separators=(",",":"))+"\n")
