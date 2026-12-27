"""Isolated fresh clients. No matrix generator or site path is passed to the reader."""
from hashlib import sha256
from pathlib import Path
from time import monotonic_ns as now,process_time_ns
import json
import struct
import sys
import zlib

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.path.insert(1,str(HERE.parent/"cell_matrix_site_directory"))
from wire import require,request
from client import decode,restore,save


def discover(mode,seed,tag,g,ledger):
    endpoints={}
    inventories={}
    clock=None
    if mode=="static":
        endpoints={int(s):int(port) for s,port in seed}
    else:
        opcode=b"V" if mode=="cached" else b"L"
        info=request(seed,tag,opcode,bytes([g]),ledger)
        at,count=struct.unpack_from(">QB",info)
        stride=66 if mode=="cached" else 11
        require(len(info)==9+count*stride,"listing bytes")
        deadlines=[]
        for off in range(9,len(info),stride):
            port,until=struct.unpack_from(">HQ",info,off)
            item=info[off+10:off+stride]
            sid=item[7] if mode=="cached" else item[0]
            endpoints[sid]=port
            if mode=="cached":
                inventories[sid]=item
            deadlines.append(until)
        require(deadlines and at<min(deadlines),"live catalog")
        clock=[at,min(deadlines)]
    for sid,port in endpoints.items():
        if sid not in inventories:
            inventories[sid]=request(port,tag,b"I",b"",ledger)
    sources={}
    geometry=None
    for i,wire in sorted(inventories.items()):
        require(len(wire)==56 and wire[:4]==b"DIR1" and wire[7]==i,"inventory")
        geometry=geometry or wire[4:7]
        require(geometry==wire[4:7],"common generation geometry")
        for v,role,sz,end in struct.iter_unpack(">BBHI",wire[8:]):
            if role<3:
                sources.setdefault(v,[]).append((i,role,end))
            if v==g:
                length=sz
    compressed=request(endpoints[min(endpoints)],tag,b"M",bytes([g]),ledger)
    require(len(compressed)==length,"selected map")
    width,unit,style=geometry
    buf=zlib.decompress(compressed)
    magic,v,b,u,k,parts=struct.unpack_from(">4sBBBBI",buf)
    require((magic,v,b,u,k)==(b"MGS2",g,width,unit,style),"selection")
    size=unit*1024
    spans=[min(size,total-s) for total in (131072*width+88,)*3+(44,30) for s in range(0,total,size)]
    sequence=[]
    position=0
    for run,origin,a,n,c,t,d,r,raw in struct.iter_unpack(">HB7I",buf[12:]):
        require((a,n)==(c,t)==(d,r),"stripes")
        for _ in range(run):
            length=spans[position]
            position+=1
            for q in range(0,length,1024):
                sequence.append(((origin,a,n,raw+q),min(1024,length-q)))
            raw+=length
    require(position==parts==len(spans),"coverage")
    return endpoints,sources,sequence,clock


def collect(tag,ports,sources,missing,partial,ledger):
    jobs={}
    for k in {x[:3] for x in missing}:
        v,pos,n=k
        got={i for i in range(3) if (*k,i) in partial}
        for site,lane,limit in sources.get(v,()):
            if len(got)==2:
                break
            if lane not in got:
                require(pos+n<=limit,"within offer")
                jobs.setdefault((v,site,lane),[]).append((pos,n))
                got.add(lane)
    sizes=[0]*3
    mask=0
    for (v,s,lane),pieces in sorted(jobs.items()):
        spans=[]
        for pos,n in sorted(pieces):
            if not spans or spans[-1][1]!=pos:
                spans.append([pos,pos,[]])
            spans[-1][1]+=n
            spans[-1][2].append(n)
        for start,end,chunks in spans:
            reply=request(ports[s],tag,b"D",struct.pack(">BII",v,start,end-start),ledger)
            require(len(reply)==end-start,"exact reply")
            sizes[s]+=len(reply)
            mask|=1<<((v-2)*3+lane)
            off=0
            for n in chunks:
                partial[v,start+off,n,lane]=reply[off:off+n]
                off+=n
    return sizes,mask


def one(mode,seed,tag,g,cache,partial):
    t,c=now(),process_time_ns()
    ledger={}
    ports,sources,order,clock=discover(mode,seed,tag,g,ledger)
    bound=now()
    table=dict(order)
    missing=set(table)-set(cache)
    hits=len(table)-len(missing)
    sizes,mask=collect(tag,ports,sources,missing,partial,ledger)
    collected=now()
    unpacked={x:decode(partial,*x) for x in {k[:3] for k in missing}}
    for k in missing:
        b=unpacked[k[:3]]
        if b is not None:
            chunk=b[k[3]:k[3]+table[k]]
            require(len(chunk)==table[k],"page")
            cache[k]=chunk
    pending=len(set(table)-set(cache))
    output=None
    if not pending:
        output=sha256(b"".join(cache[k] for k,n in order)).hexdigest()
    if clock is not None:
        require(collected<clock[1],"live through final transfer")
        clock.append(collected)
    return dict(g=g,sites=sum(1<<i for i in ports),lease=clock,ledger=ledger,lanes=sizes,
                roles=mask,hits=hits,missing=pending,out=output,
                kept=[sum(map(len,cache.values())),sum(map(len,partial.values())),len(cache),len(partial)],
                ns=[bound-t,collected-bound,process_time_ns()-c,now()-t])


def main():
    info=json.load(sys.stdin)
    start=now()
    phase=info["phase"]
    cache,partial={},{}
    receipt={}
    state=Path("current.bin")
    if phase in ("gap","stale","resume"):
        wire=state.read_bytes()
        cache,partial=restore(wire)
        receipt["reopened"]=len(wire)
    goals={"cold":(2,),"resume":(4,5,7,4)}.get(phase,(4,))
    receipt["rows"]=[one(info["mode"],info["seed"],info["tag"].encode(),g,cache,partial)
                     for g in goals]
    if phase=="save":
        receipt["persisted"]=save(state,cache,partial)
    receipt["inner"]=now()-start
    print(json.dumps(receipt,separators=(",",":")))


if __name__=="__main__":
    main()
