"""Independent numeric fixture, storage geometry and capacity argument."""
from collections import Counter
from hashlib import sha256
import itertools
import json
import lzma
from pathlib import Path
import struct
import zlib

HERE=Path(__file__).resolve().parent
GENS=tuple(range(2,8))
U=(16384,1024)
MODES=("pack","split")
TYPES=("bundle","indexed","ranges")
POINTS=((0,131072),(0,133120),(0,245760),(0,247808),(1,131072),(2,131072),(1,327680),
        (2,327680),(0,395664),(0,298460),(2,431440),(0,192972),(2,367096),(0,266464),
        (2,184564),(1,115172))


def need(test,msg):
    if not test:
        raise ValueError(msg)


def identity(body):
    return [len(body),sha256(body).hexdigest()]


def numeric(g):
    header=b'{"weight":{"dtype":"F32","shape":[128,1024],"data_offsets":[0,524288]}}'
    files=[]
    sums=[]
    for matrix in range(3):
        buf=bytearray(struct.pack("<Q",80)+header.ljust(80,b" "))
        total=0
        for j in range(33):
            first=22 if j==0 else 0
            end=22 if j==32 else 4096
            large=(matrix==1 and (g in (3,4,5) or (g==7 and j<16))) or (
                   matrix==2 and (g in (3,5) or (g==4 and j>=16)))
            base=(100*(matrix+1)+j+500*int(large and 8<=j<24))*32
            values=[base+(k%17) for k in range(first,end)]
            if matrix==0 and 8<=j<16 and (g in (4,5) or (g==7 and j<12)):
                for k in range(32):
                    values[k]+=16
                    if g!=4:
                        values[k+512]+=8
            total+=sum(values)
            buf.extend(struct.pack("<%df"%len(values),*(v/32 for v in values)))
        files.append(bytes(buf))
        sums.append(total)
    files.extend((b'{"profile":"three-matrices","files":[0,1,2]}',
                  b'{"generation":'+str(g).encode()+b',"dtype":"F32"}'))
    selected=b"".join(files[f][p:p+4] for f,p in POINTS)
    return files,{"full":(identity(b"".join(files)),sums),
                  "scatter":(identity(selected),[int(v*32) for v in struct.unpack("<16f",selected)])}


def graph(versions,unit):
    identifiers={}
    objects=[]
    owner={}
    releases={}
    found={}
    for g in GENS:
        page_ids=[]
        fresh=[]
        for data in versions[g][0]:
            for i in range(0,len(data),unit):
                b=data[i:i+unit]
                if b not in identifiers:
                    key=len(objects)
                    objects.append(b)
                    identifiers[b]=key
                    owner[key]=g
                    fresh.append(key)
                page_ids.append(identifiers[b])
        releases[g]=page_ids
        found[g]=fresh
    pts=[len(range(0,524376,unit))*f+(pos//unit) for f,pos in POINTS]
    return dict(objects=objects,owner=owner,all=releases,fresh=found,points=pts)


def capacities(gr):
    objects,owner=gr["objects"],gr["owner"]
    req=[set(gr["all"][g]) for g in GENS]
    needed=[{owner[i]-2 for i in r} for r in req]
    masks=Counter()
    for ok in range(64):
        available={i for i in range(6) if (ok>>i)&1}
        readable=tuple(g for g,r in zip(GENS,needed) if r<=available)
        masks[readable]+=4**6
    direct=Counter()
    for state in itertools.product(range(8),repeat=6):
        direct[tuple(g for g,r in zip(GENS,needed) if all(state[i] in (3,5,6,7) for i in r))]+=1
    need(direct==masks and sum(masks.values())==262144,"six-origin lane enumeration")
    # Equivalent minimum via unions and disjoint classes grouped by exact requesting subset.
    classes=Counter()
    for i,obj in enumerate(objects):
        bits=sum(1<<j for j,r in enumerate(req) if i in r)
        classes[bits,owner[i]-2]+=len(obj)
    totals={}
    for selected in range(1,64):
        subset=[g for i,g in enumerate(GENS) if selected>>i&1]
        target=set().union(*(req[g-2] for g in subset))
        gaps=[]
        by_origin=[sum(len(objects[i]) for i in target if owner[i]==g) for g in GENS]
        for ready in range(64):
            explicit=sum(n for i,n in enumerate(by_origin) if not ready>>i&1)
            derived=sum(w for (mask,i),w in classes.items() if selected&mask and not ready>>i&1)
            need(explicit==derived,"minimum retained payload")
            gaps.append(derived)
        totals[tuple(subset)]=gaps[0]
    return totals,masks


def geometry(gr,unit,mode,indexed):
    rows={}
    extents={}
    charges={}
    sizes={}
    for g in GENS:
        entries=gr["fresh"][g]
        groups=([key] for key in entries) if indexed else [entries]
        pos=[0,0,0]
        for k,keys in enumerate(groups):
            b=b"".join(gr["objects"][i] for i in keys)
            if mode=="pack":
                length=len(lzma.compress(b,preset=1))//2
                lanes=[length]*3
            else:
                a,d=b[0::2],b[1::2]
                z=(int.from_bytes(a,"little")^int.from_bytes(d,"little")).to_bytes(len(a),"little")
                lanes=[len(lzma.compress(piece,preset=1)) for piece in (a,d,z)]
            desc=tuple([g]+[i for pair in zip(pos,lanes) for i in pair])
            extent=(g,k)
            skip=(2,1,0)[(g-2)%3]
            charges[extent]=(sum(lanes)-lanes[skip],len(b))
            offset=0
            for i in keys:
                extents[i]=extent
                rows[i]=(*desc,offset)
                offset+=len(gr["objects"][i])
            pos=[n+x for n,x in zip(pos,lanes)]
        sizes[g]=pos
    return rows,extents,charges,sizes


def map_bytes(gr,rows,unit,mode,fmt,g):
    selected=gr["all"][g]
    header=struct.pack(">4sBBBBI",b"MGS1",g,U.index(unit),MODES.index(mode),TYPES.index(fmt),len(selected))
    groups=[]
    for key in selected:
        r=rows[key]
        if fmt=="ranges" and groups and groups[-1][1][:-1]==r[:-1] and groups[-1][2]==r[-1]:
            groups[-1][0]+=1
            groups[-1][2]+=len(gr["objects"][key])
        else:
            groups.append([1,r,r[-1]+len(gr["objects"][key])])
    parts=[header]
    for n,r,_ in groups:
        if fmt=="ranges":
            parts.append(n.to_bytes(2,"big"))
        parts.append(struct.pack(">BIHIHIHI",*r))
    raw=b"".join(parts)
    return raw,zlib.compress(raw,9)
