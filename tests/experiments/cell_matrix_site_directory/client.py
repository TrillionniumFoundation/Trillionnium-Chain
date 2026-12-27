"""Client process. Only named site roots and optional receiver checkpoint are supplied."""
import argparse
from hashlib import sha256
import json
import lzma
import os
from pathlib import Path
import struct
from time import process_time_ns,monotonic_ns
import zlib


def require(x,k):
    if not x:
        raise ValueError(k)


def restore(body):
    first,n,m=struct.unpack_from(">4sII",body)
    require(first==b"CKP1","resume state")
    cache,wait={},{}
    cursor=12
    for target,count,fmt in ((cache,n,">BIIIH"),(wait,m,">BIIB")):
        for _ in range(count):
            item=struct.unpack_from(fmt,body,cursor)
            cursor+=struct.calcsize(fmt)
            key=item if target is wait else item[:-1]
            size=item[2] if target is wait else item[-1]
            target[key]=body[cursor:cursor+size]
            cursor+=size
    require(cursor==len(body),"state length")
    return cache,wait


def save(path,cache,wait):
    raw=bytearray(struct.pack(">4sII",b"CKP1",len(cache),len(wait)))
    for key,block in cache.items():
        raw.extend(struct.pack(">BIIIH",*key,len(block)))
        raw.extend(block)
    for key,block in wait.items():
        raw.extend(struct.pack(">BIIB",*key))
        raw.extend(block)
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return [len(raw),path.stat().st_blocks*512]


def discover(root,g):
    """A complete scan over the three given locations for this selection."""
    offered={}
    control=None
    info=None
    directory=0
    for i in range(3):
        base=root/str(i)
        wire=(base/"inventory").read_bytes()
        directory+=len(wire)
        require(wire[:4]==b"DIR1" and wire[7]==i,"site")
        info=info or wire[4:7]
        require(wire[4:7]==info,"geometry")
        for v,l,size,end in struct.iter_unpack(">BBHI",wire[8:]):
            if v==g and control is None:
                control=(base/f"{g}.map").read_bytes()
                require(len(control)==size,"view")
            if l!=255:
                offered.setdefault(v,[]).append((i,l,end))
    width,k,flag=info
    buf=zlib.decompress(control)
    tag,gen,b,z,fmt,count=struct.unpack_from(">4sBBBBI",buf)
    require((tag,gen,b,z,fmt)==(b"MGS2",g,width,k,flag),"selected version")
    u=k*1024
    sizes=[131072*width+88]*3+[44,30]
    lengths=[min(u,n-j) for n in sizes for j in range(0,n,u)]
    cells=[]
    for run,v,a,n,c,t,d,r,start in struct.iter_unpack(">HB7I",buf[12:]):
        require((a,n)==(c,t)==(d,r),"equal lane positions")
        for _ in range(run):
            cells.append((v,a,n,start))
            start+=lengths[len(cells)-1]
    require(len(cells)==len(lengths)==count,"page list")
    raw={}
    at=0
    for m,length in enumerate(sizes):
        for pos in range(0,length,u):
            v,a,n,start=cells[at]
            at+=1
            for j in range(0,min(u,length-pos),1024):
                raw[m,pos+j]=((v,a,n,start+j),min(1024,length-pos-j))
    return directory,len(control),offered,raw


def ranges(root,needed,waiting,offered,merge):
    # One provider has one physical lane per origin. Keep an earlier lane if present.
    todo=[]
    for item in sorted(needed):
        v,offset,size=item
        got={i for i in (0,1,2) if (*item,i) in waiting}
        for s,l,end in offered[v]:
            if len(got)==2:
                break
            if l not in got:
                require(offset+size<=end,"bounds")
                got.add(l)
                todo.append((s,v,l,offset,size))
    calls=[]
    for s,v,l,j,n in sorted(todo):
        if merge and calls and calls[-1][:3]==[s,v,l] and calls[-1][4]==j:
            calls[-1][4]+=n
            calls[-1][-1].append(n)
        else:
            calls.append([s,v,l,j,j+n,[n]])
    bills=[0]*3
    roles=0
    for s,v,l,a,b,sizes in calls:
        with (root/str(s)/f"{v}.lane").open("rb") as f:
            data=os.pread(f.fileno(),b-a,a)
        require(len(data)==b-a,"file range")
        bills[s]+=b-a
        roles|=1<<(3*(v-2)+l)
        j=0
        for n in sizes:
            waiting[v,a+j,n,l]=data[j:j+n]
            j+=n
        require(j==b-a,"range fragments")
    return [*bills,len(todo),len(calls),roles]


def decode(wait,v,j,n):
    lanes={r:wait[v,j,n,r] for r in (0,1,2) if (v,j,n,r) in wait}
    if len(lanes)<2:
        return
    for r in lanes:
        del wait[v,j,n,r]
    if 2 in lanes:
        x,y=lanes.values()
        z=(int.from_bytes(x,"little")^int.from_bytes(y,"little")).to_bytes(n,"little")
        lanes[1 if 0 in lanes else 0]=z
    encoded=bytearray(2*n)
    encoded[::2],encoded[1::2]=lanes[0],lanes[1]
    return lzma.decompress(encoded)


def run(root,g,query,policy,cache,wait,merge=True,output_file=None):
    t,c=monotonic_ns(),process_time_ns()
    directory,ctrl,offer,table=discover(root,g)
    point=(0,8*16384)
    selected={"all":list(table),"one":[point],
              "matrix":[k for k in table if k[0] in (0,3,4)],
              "mixed":[point,(0,8*16384+2048),(1,8*16384),(2,8*16384),(3,0),(4,0)]}[query]
    wanted=dict(table[k] for k in selected)
    missing={k for k in wanted if k not in cache}
    requests={k[:3] for k in missing}
    payments=ranges(root,requests,wait,offer,merge)
    buffers={x:decode(wait,*x) for x in requests}
    decoded=sum(len(b) for b in buffers.values() if b is not None)
    for k in missing:
        raw=buffers[k[:3]]
        if raw is not None:
            piece=raw[k[3]:k[3]+wanted[k]]
            require(len(piece)==wanted[k],"page")
            cache[k]=piece
    pending=sum(k not in cache for k in wanted)
    result=None
    if not pending:
        output=b"".join(cache[table[k][0]] for k in selected)
        result=sha256(output).hexdigest()
        if output_file is not None:
            with output_file.open("xb") as f:
                f.write(output)
    if policy!="union":
        retain=set(wanted) if policy=="last" else {table[point][0]} if policy=="one" else set()
        for k in set(cache).difference(retain):
            del cache[k]
    return [g,query,directory,ctrl,*payments,decoded,len(wanted)-len(missing),pending,
            sum(map(len,cache.values())),sum(map(len,wait.values())),len(cache),len(wait),
            result,process_time_ns()-c,monotonic_ns()-t]


def main():
    q=argparse.ArgumentParser()
    q.add_argument("root",type=Path)
    q.add_argument("phase",choices=("bench","save","resume","fresh","get"))
    q.add_argument("--version",type=int,choices=range(2,8))
    q.add_argument("--part",choices=("mixed","one","matrix","all"))
    q.add_argument("--out",type=Path)
    q.add_argument("--state",type=Path)
    a=q.parse_args()
    t,c=monotonic_ns(),process_time_ns()
    out={}
    if a.phase=="get":
        require(a.version and a.part and a.out,"get needs --version --part --out")
        out["jobs"]=[run(a.root,a.version,a.part,"none",{},{},output_file=a.out)]
    elif a.phase=="bench":
        for policy in ("none","one","last","union"):
            cache,wait={},{}
            out[policy]=[run(a.root,g,"all",policy,cache,wait) for g in (2,3,4,5,6,7,5,2)]
        out["sub"]=[run(a.root,g,name,"none",{},{}) for g in (5,7)
                    for name in ("one","matrix","mixed")]
        out["calls"]=[run(a.root,g,"all","none",{},{},False) for g in (5,7)]
    else:
        cache,wait={},{}
        if a.phase=="resume":
            data=a.state.read_bytes()
            cache,wait=restore(data)
            out["read"]=len(data)
        schedule=(4,5,7,4) if a.phase=="resume" else (4,)
        out["jobs"]=[run(a.root,g,"all","union",cache,wait) for g in schedule]
        if a.phase=="save":
            out["write"]=save(a.state,cache,wait)
    out["time"]=[process_time_ns()-c,monotonic_ns()-t]
    print(json.dumps(out,separators=(",",":")))


if __name__=="__main__":
    main()
