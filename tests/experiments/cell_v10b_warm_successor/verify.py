"""Independent public record audit for the bounded parent-first receiver."""
import argparse
import base64
from collections import defaultdict
import hashlib
from itertools import combinations,permutations
import json
from pathlib import Path
from statistics import median
import sys
import zlib

from warm import HERE,SRC,REV,LIBS,PINS,sources,require,sha


def intbe(b):
    return int.from_bytes(b,"big")


def digest(kind,data):
    return hashlib.sha512(b"TRNM/Cell/"+kind+b"\0"+data).digest()


def original(rebuild):
    raw=(SRC/"owner.json").read_bytes()
    require(sha(raw)==PINS,"independent owner")
    pin=json.loads(raw)
    obj={"owner.json":raw}
    for k,row in pin["inventory"].items():
        body=(SRC/"objects"/(k+".txt")).read_bytes()
        packed=base64.b64decode(body,validate=True)
        data=zlib.decompress(packed)
        require([len(data),sha(data),len(packed),sha(packed),len(body),sha(body)]==row,"published control or slot")
        obj[k]=data
    control={n:[len(d),sha(d)] for n,d in obj.items() if not n.startswith("s")}
    require(sum(n for n,h in control.values())==158074 and
            sha(b"trnm.cell-retained-shard-plan.v1\0"+obj["plan-7.crp1"])==pin["plan"],"public roster")
    # Recover the original public input from systematic data. Native tests
    # select their own four slots, including parity, from the same six streams.
    slot={}
    trailing=[obj[f"s{s}"] for s in range(6)]
    jobs=[]
    raw_chunks={}
    for j in range(13):
        header=trailing[0][:76]
        n=intbe(header[40:44])
        w=(n+3)//4
        require(header[:4]==b"CRS1","header")
        for s in range(6):
            piece,trailing[s]=trailing[s][:81+w],trailing[s][81+w:]
            require(piece[:76]==header and piece[76]==s and intbe(piece[77:81])==w,"extent")
            slot[j,s]=piece
        data=b"".join(slot[j,s][81:] for s in range(4))
        require(not any(data[n:]) and sha(data[:n])==header[44:76].hex(),"systematic payload")
        key=(header[4:36],intbe(header[36:40]))
        raw_chunks[key]=data[:n]
        jobs.append((*key,data[:n]))
    require(not any(trailing) and jobs==sorted(jobs) and len(raw_chunks)==13,"job coverage")
    if rebuild:
        sys.path.insert(0,str(SRC))
        from check_replica import cases,slots
        catalog=cases()
        require(jobs==sorted(set(j for x in catalog.values() for j in x["jobs"])),"same public corpus")
        for j,job in enumerate(jobs):
            require(slots(job)==[slot[j,s] for s in range(6)],"all six original pieces")

    def parse(name,field):
        v=obj[name]
        stop=8+intbe(v[4:8])
        require(v[:4]==b"TCV2" and v[8:12]==b"TCV1" and intbe(v[stop:stop+2])==4 and
                digest(b"CompleteVersionContent/v2",v).hex()==pin[field]["tcv2"] and
                digest(b"CompleteVersion/v1",v[8:stop]).hex()==pin[field]["version"],"complete metadata pins")
        remaining=v[stop+2:]
        members=[]
        for _ in range(4):
            m,whole,count=remaining[:32],remaining[32:96],intbe(remaining[96:100])
            remaining=remaining[100:]
            body=b""
            require(count in (1,4),"chunk count")
            for k in range(count):
                chunk=raw_chunks[m,k]
                require(digest(b"ChunkContent/v2",len(chunk).to_bytes(4,"big")+chunk)==remaining[:64],"chunk")
                remaining=remaining[64:]
                body+=chunk
                members.append(jobs.index((m,k,chunk)))
            require(digest(b"PayloadContent/v2",len(body).to_bytes(8,"big")+body)==whole,"member")
        require(not remaining and len(members)==7 and sum(len(jobs[j][2]) for j in members)==65656,"complete version")
        return members
    parent=parse("parent","parent")
    child=parse("packed","child")
    need=[j for j in child if j not in parent]
    existing={jobs[j][2] for j in parent}
    hit=[j for j in child if jobs[j][2] in existing]
    missing=[j for j in child if j not in hit]
    require(len(set(parent+child))==13 and len(need)==6 and len(existing)==7 and
            len(hit)==6 and missing==[9],"warm contents")
    return pin,control,jobs,slot,parent,need,hit,missing


def model_usage(jobs,chosen):
    chunks=set(jobs[j][2] for j in chosen)
    mids=set(jobs[j][0] for j in chosen)
    # Each manifest has a 239-byte header and 36 bytes per listed chunk.
    logical=sum(len(d)+32 for d in chunks)+len(mids)*(239+32)+36*len(chosen)
    return [logical,len(chunks),len(mids)]


def run(a):
    pin,control,jobs,slot,seed,extra,reuse,missing=original(a.rebuild)
    tree=sorted(a.records.glob("part-*.txt"))
    require(tree and [p.name for p in tree]==[f"part-{i:02d}.txt" for i in range(len(tree))],"record parts")
    packet=b"".join(p.read_bytes() for p in tree)
    m=json.loads(zlib.decompress(base64.b64decode(packet.strip(),validate=True)))
    info=m["build"]
    require(not m["pilot"] and info["revision"]==REV and info["rust"].startswith("rustc 1.95.0 ") and
            m["script"]==sha((HERE/"warm.py").read_bytes()) and
            info["drivers"]=={n:sha(d) for n,d in sources().items()} and set(info["libs"])==set(LIBS)
            and m["control"]==control and "model.sqlite" in m["copy"],"frozen public inputs")
    if a.candidate:
        for name,fp in info["tracked"].items():
            require(sha((a.candidate/"trillionnium/crates/trnm-data-availability/src/cell"/name).read_bytes())==fp,
                    "candidate "+name)
    if a.deps:
        for name,fp in info["libs"].values():
            require(Path(name).name==name and sha((a.deps/name).read_bytes())==fp,"library")
    if a.work:
        require(info==json.loads((a.work/"build.json").read_bytes()) and
                sha((a.work/"observer").read_bytes())==info["binary"],"observer")
    outputs=m["stdout"]
    rows=m["rows"]
    seen=set()
    named=set()
    totals=defaultdict(list)
    counts=defaultdict(int)
    warm=model_usage(jobs,seed)
    all_jobs=list(range(13))
    final=model_usage(jobs,all_jobs)
    fallback=[pin["parent"]["tcv2"],1,7,65656]
    joint=[final,4,20,pin["retained"],pin["lineage"],2,14,131312]
    expected=[warm,fallback,[[j,len(jobs[j][2])] for j in reuse],missing[0]]

    def payload(pairs):
        return b"".join(bytes.fromhex(pin["plan"])+j.to_bytes(2,"big")+bytes([s])+slot[j,s] for j,s in pairs)
    def held(pairs):
        return [sum(len(slot[p])+339 for p in pairs),len(pairs),len(pairs)]
    def ingest(old,new):
        return [held(old),[[j,s,len(slot[j,s])] for j,s in new],held(old+new)]

    def case(mode,digits,work,cap):
        name="seed" if mode=="seed" else mode+"".join(map(str,digits))
        items=iter(rows[name])
        named.add(name)
        timings=[0,0,0,0,0]
        def accept(op,result,pairs=()):
            i,wall,cpu,n,dig=next(items)
            require(isinstance(i,int) and 0<=i<len(outputs),"output id")
            fp,raw=outputs[i]
            sent=payload(pairs)
            require((n,dig)==(len(sent),sha(sent) if sent else None),"exact lab envelope")
            require(sha(raw.encode())==fp and json.loads(raw)==[pin["plan"],op,result],"native "+name+":"+op)
            require(min(wall,cpu)>0,"measured time")
            seen.add(i)
            counts[op]+=1
            for k,value in enumerate([1,wall,cpu,n,len(raw.encode())]):
                timings[k]+=value
        slots=sorted(digits)
        pairs=[(j,s) for j in work for s in slots]
        cold=mode in ("full","seed")
        if mode=="one":
            accept("select",expected+[None,[],[0,0,0],False])
            prior=[]
            for n,s in enumerate(digits):
                if n==3:
                    accept("check",expected+[None,sorted(digits[:3]),held(prior),False])
                    charge=35+len(slot[missing[0],s])
                    require(timings[3]+charge==cap and
                            next(items)==["scheduled-credit",cap-1,timings[3],charge,cap],"unchanged hard cap")
                next_one=[(missing[0],s)]
                transition=ingest(prior,next_one)
                prior+=next_one
                accept("step",expected+[transition,sorted(digits[:n+1]),held(prior),n==3],next_one)
        else:
            if mode=="bindings":
                accept("read",[warm,fallback])
            if mode=="group":
                accept("select",expected+[None,[],[0,0,0],False])
            accept("put",ingest([],pairs),pairs)
        raw=sum(len(jobs[j][2]) for j in work)
        wire=sum(len(slot[j,s]) for j,s in pairs)
        repair=[len(work),wire,raw+6*wire//4,2*raw]
        decoded=[[j,slots,len(jobs[j][2]),2] for j in work]
        after=warm if mode=="seed" else final
        accept("one" if mode=="group" else mode,[[0,0,0] if cold else warm,held(pairs),decoded,repair,after])
        if mode!="seed":
            accept("both",joint)
        accept("read",[after,fallback])
        require(next(items,None) is None and timings[3]==wire+35*len(pairs)==cap,"full charged path")
        totals[mode].append(timings)

    case("seed",[0,2,4,5],seed,68908)
    for digits in combinations(range(6),4):
        case("full",digits,all_jobs,137316)
        case("bindings",digits,extra,68408)
        case("group",digits,missing,16848)
    for digits in permutations(range(6),4):
        case("one",digits,missing,16848)
    require(named==set(rows) and seen==set(range(len(outputs))),"all native observations")
    print("PASS",len(rows),"cases",sum(r[0] for group in totals.values() for r in group),"native subprocesses")
    print("parent",seed,"child-only bindings",extra,"child hits",reuse,"missing",missing)
    for name,group in totals.items():
        print(name,"per-case median",list(map(median,zip(*group))),"wall p95",sorted(r[1] for r in group)[(len(group)*95-1)//100])
    deltas=[b[1]-g[1] for b,g in zip(totals["bindings"],totals["group"],strict=True)]
    print("matched pairs faster",sum(x>0 for x in deltas),"/",len(deltas),"median saving us",median(deltas))
    print("total child-process counts, wall us, CPU us, stdin bytes, stdout bytes",
          list(map(sum,zip(*(r for group in totals.values() for r in group)))))
    singles=sum(counts[op] for op in ("read","select","step","check"))
    views=singles+2*counts["both"]
    probes=sum(counts[op] for op in ("select","step","check","one"))
    hot=sum(len(jobs[j][2]) for j in reuse)
    require((singles,counts["both"],probes,hot)==(2596,405,2550,49272),"scope totals")
    print("complete version reservations",views,views*65656,"additional successful raw-hit reads",probes*hot)
    controls=sum(x[0] for x in control.values())
    fixed={k:group[0][3] for k,group in totals.items()}
    require(fixed["seed"]+fixed["bindings"]==fixed["full"],"all physical extents")
    print("cold total",controls+fixed["full"],"staged total",controls+fixed["seed"]+fixed["group"])
    print("cold copy",sum(r[0] for r in m["copy"].values()),"record bytes",len(packet),sha(packet))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records",type=Path,default=HERE/"records")
    for n in ("candidate","deps","work"):
        p.add_argument("--"+n,type=Path)
    p.add_argument("--rebuild",action="store_true")
    run(p.parse_args())
