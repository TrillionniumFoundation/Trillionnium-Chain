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


"""Compare immutable-parent CUDA handoffs using the synthetic profile generator."""
from time import perf_counter_ns
from statistics import median
import torch

PAIRS=((2,3),(3,4),(4,5),(5,6),(6,7),(2,7))
WIDTHS=(0,1024,32)
N=23


def charge(parent,next_,width):
    if not width:
        return None,next_.pin_memory()
    old=parent.view(-1,width)
    new=next_.view(-1,width)
    where=(old.view(torch.uint8)!=new.view(torch.uint8)).any(dim=1).nonzero().flatten()
    return where.pin_memory(),new.index_select(0,where).pin_memory()


def bench(profile):
    p=Profile(profile)
    dtype=torch.float16 if p.width==2 else torch.float32
    # Strip the individual 88-byte file headers only after identifying the full release.
    mats={i:torch.frombuffer(bytearray(b"".join(w[88:]for w in z[:3])),dtype=dtype)
          for i,z in p.gens.items()}
    select=torch.tensor([0,5,21,32,63,101,132,205,256,345,491,512,767,868,919,1023])
    x=torch.eye(1024,dtype=dtype).index_select(0,select).cuda()
    summaries=[]
    for a,b in PAIRS:
        before=mats[a]
        target=mats[b]
        parent=before.cuda()
        outputs=torch.empty_like(parent)
        spec={w:charge(before,target,w)for w in WIDTHS}
        expected=target.view(384,1024).index_select(1,select).T.contiguous()
        tasks={}
        rows=[]
        for width,(ind,payload)in spec.items():
            n=payload.numel()
            positions=(torch.empty_like(ind,device="cuda")if width else None)
            temp=(torch.empty_like(payload,device="cuda")if width else None)
            inputs=n*p.width+(ind.numel()*8 if width else 0)
            rows.append([n,inputs])
            def compute(width=width,payload=payload,index=ind,ids=positions,buf=temp):
                if width:
                    outputs.copy_(parent)
                    ids.copy_(index,non_blocking=True)
                    buf.copy_(payload,non_blocking=True)
                    outputs.view(-1,width).index_copy_(0,ids,buf)
                else:
                    outputs.copy_(payload,non_blocking=True)
                return x @ outputs.view(384,1024).T
            tasks[width]=compute
        def validate(y):
            need(torch.equal(outputs.view(torch.uint8).cpu(),target.view(torch.uint8)),"all bytes")
            need(torch.equal(y.cpu(),expected),"probe coordinates")
            need(torch.equal(parent.view(torch.uint8).cpu(),before.view(torch.uint8)),"immutable parent")
        for f in tasks.values():
            validate(f())
        for _ in range(4):
            for f in tasks.values():f()
        torch.cuda.synchronize()
        wall=[[] for w in WIDTHS]
        for j in range(N):
            for k in range(3):
                i=(j+k)%3
                begin=perf_counter_ns()
                y=tasks[WIDTHS[i]]()
                torch.cuda.synchronize()
                wall[i].append(perf_counter_ns()-begin)
        for f in tasks.values():
            validate(f())
        # Retain exact wall measurements in integer ns. Compare within each rotation.
        summaries.append([a,b,rows,wall])
    return dict(releases=[sha(b"".join(f))for f in p.gens.values()],pairs=summaries)


if __name__=="__main__":
    need(torch.cuda.is_available(),"CUDA required")
    torch.set_num_threads(1)
    torch.backends.cuda.matmul.allow_tf32=False
    begin=perf_counter_ns()
    report=dict(engine="cuda",gpu=torch.cuda.get_device_name(0),torch=str(torch.__version__),
                results={p:bench(p) for p in ("normal32","normal16")},elapsed=perf_counter_ns()-begin)
    raw=compact(report)
    need(len(raw)<14000,"result size")
    with open("handoff.json","wb")as f:f.write(raw+b"\n")
    print("ok",len(raw))
