"""One-machine synthetic, file-backed publication, reads and density sweeps."""
import argparse
from pathlib import Path
import lzma
import os
import struct
from tempfile import TemporaryDirectory
from time import process_time_ns,monotonic_ns
import zlib

from samples import Profile,KINDS,EPOCHS,compact,sha,need

CONFIGS=((16384,"bundle"),(16384,"page"),(1024,"page"),(1024,"bundle"))
ROW=struct.Struct(">B7I")
HEAD=struct.Struct(">4sBBBBI")


def parity(a,b):
    return (int.from_bytes(a,"little")^int.from_bytes(b,"little")).to_bytes(len(a),"little")


def write(path,buf):
    with path.open("xb") as f:
        need(f.write(buf)==len(buf),"write")
        f.flush()
        os.fsync(f.fileno())
    return path.stat().st_blocks*512


def map_bytes(files,g,u,mode,entries,width):
    head=HEAD.pack(b"MGS2",g,width,u//1024,int(mode=="page"),len(entries))
    out=bytearray(head)
    at=0
    while at<len(entries):
        n=1
        raw,d=entries[at]
        off=d[-1]+len(raw)
        while at+n<len(entries):
            piece,k=entries[at+n]
            if k!=(*d[:-1],off):
                break
            off+=len(piece)
            n+=1
        out.extend(n.to_bytes(2,"big")+ROW.pack(*d))
        at+=n
    return bytes(out)


def publish(folder,p,g,files,u,mode,known):
    start,cpu=monotonic_ns(),process_time_ns()
    seq=[f[q:q+u] for f in files for q in range(0,len(f),u)]
    new=list(dict.fromkeys(piece for piece in seq if piece not in known))
    groups=[new] if mode=="bundle" else ([k] for k in new)
    sources=[bytearray() for _ in range(3)]
    count=big=0
    for group in groups:
        count+=1
        compressed=lzma.compress(b"".join(group),preset=1)
        a,b=compressed[::2],compressed[1::2]
        need(len(a)==len(b),"even XZ")
        big+=int(len(a)>65535)
        fields=[g]
        for stream,lane in zip(sources,(a,b,parity(a,b))):
            fields.extend([len(stream),len(lane)])
            stream.extend(lane)
        seen=0
        for item in group:
            known[item]=(*fields,seen)
            seen+=len(item)
    uncompressed=map_bytes(files,g,u,mode,[(x,known[x]) for x in seq],p.width)
    body=zlib.compress(uncompressed,9)
    blocks=write(folder/f"{g}.map",body)
    for i,s in enumerate(sources):
        blocks+=write(folder/f"{g}.{i}",s)
    return dict(raw=sum(map(len,new)),refs=len(seq),pages=len(new),groups=count,
                wide=big,lane=len(sources[0]),view=[len(uncompressed),len(body)],
                blocks=blocks,cpu=process_time_ns()-cpu,elapsed=monotonic_ns()-start)


class Reader:
    def __init__(self,folder,p,u,mode):
        self.root=folder
        self.p=p
        self.u=u
        self.mode=mode
        self.views={}
        self.extents={}
        self.counts=[0]*4
        self.sizes=[min(u,len(f)-j) for f in p.gens[2] for j in range(0,len(f),u)]

    def directory(self,g):
        if g in self.views:
            return self.views[g]
        wire=(self.root/f"{g}.map").read_bytes()
        self.counts[0]+=len(wire)
        buf=zlib.decompress(wire)
        need(HEAD.unpack_from(buf)==(b"MGS2",g,self.p.width,self.u//1024,
                                   int(self.mode=="page"),len(self.sizes)),"map")
        i=HEAD.size
        entries=[]
        while i<len(buf):
            run=int.from_bytes(buf[i:i+2],"big")
            fields=ROW.unpack_from(buf,i+2)
            i+=2+ROW.size
            offset=fields[-1]
            for _ in range(run):
                entries.append((*fields[:-1],offset))
                offset+=self.sizes[len(entries)-1]
        need(i==len(buf) and len(entries)==len(self.sizes),"map entries")
        self.views[g]=entries
        return entries

    def fetch(self,r,k,n):
        key=r[:-1]
        if key not in self.extents:
            parts=[]
            for i in (0,2):
                off,size=r[1+2*i:3+2*i]
                with (self.root/f"{r[0]}.{i}").open("rb") as f:
                    raw=os.pread(f.fileno(),size,off)
                need(len(raw)==size,"range")
                self.counts[1]+=len(raw)
                self.counts[2]+=1
                parts.append(raw)
            even,x=parts
            buf=bytearray(2*len(even))
            buf[::2]=even
            buf[1::2]=parity(even,x)
            data=lzma.decompress(buf)
            self.counts[3]+=len(data)
            self.extents[key]=data
        pos=r[-1]+k
        return self.extents[key][pos:pos+n]

    def full(self,g,target):
        t,c=monotonic_ns(),process_time_ns()
        before=self.counts[:]
        result=b"".join(self.fetch(row,0,n) for row,n in zip(self.directory(g),self.sizes,strict=True))
        need(result==target,"exact version")
        return [*[x-y for x,y in zip(self.counts,before)],process_time_ns()-c,monotonic_ns()-t]

    def scalar(self,threshold):
        t,c=monotonic_ns(),process_time_ns()
        before=self.counts[:]
        table=self.directory(2)
        per=(len(self.p.old[0])+self.u-1)//self.u
        def used():
            return [x-y for x,y in zip(self.counts,before)]
        count=len(self.p.order)
        marks={0:used()}
        prior=sum(marks[0][:2])
        cross=[0,prior,prior] if threshold is not None and prior>=threshold else None
        for j,(f,k) in enumerate(self.p.order,1):
            piece,at=divmod(k,self.u)
            data=self.fetch(table[f*per+piece],at,self.p.width)
            need(data==self.p.old[f][k:k+self.p.width],"scalar read")
            current=self.counts[0]+self.counts[1]-before[0]-before[1]
            if threshold is not None and cross is None and current>=threshold:
                cross=[j,prior,current]
            prior=current
            if j in (1,16,64,count//2,count):
                marks[j]=used()
        return dict(marks=marks,cross=cross,cpu=process_time_ns()-c,elapsed=monotonic_ns()-t)


def experiment(folder,p,u,mode):
    pub=[]
    independent=[]
    variants=[]
    fresh={}
    for g in EPOCHS:
        files=p.gens[g]
        pub.append(publish(folder,p,g,files,u,mode,fresh))
        independent.append(Reader(folder,p,u,mode).full(g,b"".join(files)))
        if g==2:
            origin=fresh.copy()
    keep=Reader(folder,p,u,mode)
    continual=[keep.full(g,b"".join(p.gens[g])) for g in list(EPOCHS)*2]
    run=Reader(folder,p,u,mode)
    threshold=None if mode=="bundle" else experiment.bound
    scalar=run.scalar(threshold)
    repeat=run.scalar(None)
    if mode=="bundle" and u==16384:
        experiment.bound=sum(scalar["marks"][1][:2])
    for k in range(1,17):
        with TemporaryDirectory(dir=folder) as dest:
            variant=p.variant(k)
            base=Path(dest)
            entry=publish(base,p,3,variant,u,mode,origin.copy())
            # Reuse only parent map and extent cache from an actual full parent read.
            keep=Reader(folder,p,u,mode)
            keep.full(2,b"".join(p.gens[2]))
            keep.root=base
            measured=keep.full(3,b"".join(variant))
            need(measured[0]+measured[1]==entry["view"][1]+2*entry["lane"],"actual increment")
            variants.append([entry["raw"],entry["pages"],entry["lane"],entry["view"][1],
                             entry["cpu"],entry["elapsed"],measured[4],measured[5]])
    return dict(pub=pub,cold=independent,retained=continual,scatter=scalar,repeat=repeat,variants=variants)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    a=parser.parse_args()
    a.out.mkdir()
    for kind in KINDS:
        p=Profile(kind)
        print(kind,[sha(b"".join(p.gens[g]))[:8] for g in EPOCHS],flush=True)
        for u,mode in CONFIGS:
            with TemporaryDirectory(dir=a.temp) as d:
                rows=experiment(Path(d),p,u,mode)
            rows.update(kind=kind,width=p.width,unit=u,mode=mode,versions=[sha(b"".join(f))
                        for f in p.gens.values()],zlib=zlib.ZLIB_RUNTIME_VERSION)
            record=compact(rows)+b"\n"
            fn=f"{kind}-{u}-{mode}.json"
            (a.out/fn).write_bytes(record)
            print(fn,len(record),rows["scatter"]["cross"],flush=True)


if __name__=="__main__":
    main()
