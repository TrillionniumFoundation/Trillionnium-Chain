"""Deterministic public reference and fixed near-normal synthetic weight profiles."""
from hashlib import sha256
import json
import struct

KINDS=("fixture","normal32","normal16")
EPOCHS=range(2,8)
REF=(
 "505fdb1671a8287b60c1f85b10cb0fd131e21b02caec854edfcdd07a74d24a02",
 "2a75fe51e9c961c5250bbc1ac105ff18f9edc3a31222031d3a64f345eaf6716b",
 "c06baac80c2b43b20ff411492ae8eb52646e090464b716bff8909d81b9d9f021",
 "56105ec3fa149f905a06b9bacbe51dc80638725370e7aa77adb599ba38225d11",
 "acc3b2392a7034b94bd74d9e56e4f4830f5e431840cc5dd07ccd211524559ce2",
 "52a4746e1c00cc013b839ffa8a292822168105beb1e7890d51a10157714d4c88",
)


def need(test,key):
    if not test:
        raise ValueError(key)


def compact(obj):
    return json.dumps(obj,separators=(",",":")).encode("ascii")


def sha(data):
    return sha256(data).hexdigest()


def normal(n,seed):
    for _ in range(n):
        x=-6*((1<<24)-1)
        for _ in range(12):
            seed=48271*seed%2147483647
            x+=seed>>7
        yield x/(1<<30)


def offset_order(width):
    ids=list(range(3*128*width))
    x=284
    for t in range(len(ids)-1,0,-1):
        x=48271*x%2147483647
        i=x%(t+1)
        ids[i],ids[t]=ids[t],ids[i]
    return [(k//(128*width),1024*(k%(128*width))+128) for k in ids]


def fixture_values(i,other):
    for k in range(128*1024):
        page,lane=divmod(k+22,4096)
        inc=500 if i!=0 and 8<=page<24 else 0.5 if i==0 else 0
        yield 100*(i+1)+page+inc*other+(lane%17)/32


def matrix(kind,i,other):
    body=normal(131072,16427+59323*i+700001*other) if kind!="fixture" else fixture_values(i,other)
    fmt="e" if kind=="normal16" else "f"
    raw=struct.pack("<131072"+fmt,*body)
    dtype="F16" if fmt=="e" else "F32"
    h=compact(dict(weight=dict(dtype=dtype,shape=[128,1024],data_offsets=[0,len(raw)])))
    return struct.pack("<Q",80)+h.ljust(80,b" ")+raw


def mix(base,new,start,end):
    lo,hi=start*16384,end*16384
    return base[:lo]+new[lo:hi]+base[hi:]


class Profile:
    def __init__(self,kind):
        self.kind=kind
        self.width=2 if kind=="normal16" else 4
        self.dtype="F16" if self.width==2 else "F32"
        self.old=[matrix(kind,i,0) for i in range(3)]
        self.new=[matrix(kind,i,1) for i in range(3)]
        self.order=offset_order(self.width)
        self.gens=self.six()
        if kind=="fixture":
            need([sha(b"".join(f)) for f in self.gens.values()]==list(REF),"historical file identities")

    def release(self,g,a,b,c):
        config=b'{"profile":"three-matrices","files":[0,1,2]}'
        env=compact(dict(generation=g,dtype=self.dtype))
        return a,b,c,config,env

    def change(self,base,offsets,second=False):
        edit=bytearray(base)
        for page in range(8,16):
            for off in offsets:
                start=page*16384+off
                stop=start+32*self.width
                if self.kind=="fixture" and second:
                    vals=struct.unpack_from("<32f",base,start)
                    struct.pack_into("<32f",edit,start,*(x+0.25 for x in vals))
                else:
                    edit[start:stop]=self.new[0][start:stop]
        return bytes(edit)

    def six(self):
        a,b,c=self.old
        p=2*self.width
        mid=mix(b,self.new[1],p,3*p)
        right=mix(c,self.new[2],p,3*p)
        fourth=self.change(a,[0])
        fifth=self.change(fourth,[2048],second=True)
        return {2:self.release(2,a,b,c),3:self.release(3,a,mid,right),
                4:self.release(4,fourth,mid,mix(right,c,p,2*p)),
                5:self.release(5,fifth,mid,right),6:self.release(6,a,b,c),
                7:self.release(7,mix(a,fifth,8,12),mix(b,mid,p,2*p),c)}

    def variant(self,k):
        return self.release(3,self.change(self.old[0],range(0,1024*k,1024)),*self.old[1:])


from time import perf_counter_ns
import torch
from pathlib import Path
import lzma
import os
import struct
from tempfile import TemporaryDirectory
from time import process_time_ns,monotonic_ns
import zlib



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


PAIRS=((2,3),(3,4),(4,5),(5,6),(6,7),(2,7))
N=7

def bench(kind):
    p=Profile(kind)
    dtype=torch.float16 if p.width==2 else torch.float32
    select=torch.tensor([0,5,21,32,63,101,132,205,256,345,491,512,767,868,919,1023])
    x=torch.eye(1024,dtype=dtype).index_select(0,select).cuda()
    rows=[]
    for u,mode in CONFIGS:
        with TemporaryDirectory() as loc:
            root=Path(loc)
            known={}
            for g,files in p.gens.items():
                publish(root,p,g,files,u,mode,known)
            view=Reader(root,p,u,mode)
            pages=len(view.sizes)-2
            stride=pages//3*u
            need(pages%3==0,"padded")
            for a,b in PAIRS:
                base=view.directory(a)
                raw=p.gens[a]
                old=[w[q:q+u]for w in raw for q in range(0,len(w),u)]
                before=bytearray(b"".join(w.ljust(stride,b"\0") for w in raw[:3]))
                parent=torch.frombuffer(before,dtype=torch.uint8).view(pages,u).cuda()
                out=torch.empty_like(parent)
                ref=b"".join(p.gens[b])
                target=torch.frombuffer(bytearray(b"".join(w[88:]for w in p.gens[b][:3])),dtype=dtype)
                expected=target.view(384,1024).index_select(1,select).T.contiguous()
                def step(i):
                    r=Reader(root,p,u,mode)
                    table=r.directory(b)
                    ids=[j for j in range(pages) if i==0 or table[j]!=base[j]]
                    def piece(j):
                        return r.fetch(table[j],0,r.sizes[j])
                    meta=b"".join(old[j]if i and base[j]==table[j]else piece(j)for j in (pages,pages+1))
                    if i==2:
                        pos=torch.tensor(ids,dtype=torch.long,pin_memory=True)
                        data=bytearray(b"".join(piece(j).ljust(u,b"\0")for j in ids))
                        host=torch.frombuffer(data,dtype=torch.uint8).view(-1,u).pin_memory()
                        out.copy_(parent)
                        out.index_copy_(0,pos.cuda(non_blocking=True),host.cuda(non_blocking=True))
                    else:
                        data=bytearray(b"".join((old[j] if i and base[j]==table[j] else piece(j)).ljust(u,b"\0")
                                               for j in range(pages)))
                        host=torch.frombuffer(data,dtype=torch.uint8).view(-1,u).pin_memory()
                        out.copy_(host,non_blocking=True)
                    mat=out.view(3,stride)[:,88:88+131072*p.width].contiguous().view(dtype).view(384,1024)
                    y=x @ mat.T
                    torch.cuda.synchronize()
                    return y,meta,[*r.counts,len(ids),len(data)+8*len(ids)*(i==2)]
                def validate():
                    metrics=[]
                    for i in range(3):
                        answer,extra,charges=step(i)
                        full=b"".join(bytes(t[:88+p.width*131072])for t in out.view(3,stride).cpu().tolist())+extra
                        need(full==ref and torch.equal(answer.cpu(),expected),"materialization")
                        need(torch.equal(parent.cpu().flatten(),torch.frombuffer(before,dtype=torch.uint8)),"parent unchanged")
                        metrics.append(charges)
                    return metrics
                metrics=validate()
                wall=[[]for i in range(3)]
                for j in range(N):
                    for z in range(3):
                        i=(j+z)%3
                        start=perf_counter_ns()
                        result=step(i)
                        wall[i].append(perf_counter_ns()-start)
                        need(result[-1]==metrics[i],"same bytes")
                need(validate()==metrics,"stable")
                rows.append([a,b,u,mode,metrics,wall])
    return rows

if __name__=="__main__":
    need(torch.cuda.is_available(),"CUDA required")
    torch.set_num_threads(1)
    torch.backends.cuda.matmul.allow_tf32=False
    begin=perf_counter_ns()
    report=dict(engine="cuda",gpu=torch.cuda.get_device_name(0),torch=str(torch.__version__),
                results={p:bench(p) for p in ("normal32","normal16")},elapsed=perf_counter_ns()-begin)
    raw=compact(report)
    need(len(raw)<33000,"result size")
    with open("mapped.json","wb")as f:f.write(raw+b"\n")
    print("ok",len(raw))
