"""Local public matrix byte streams and six application views."""
import base64
from itertools import product
import json
import lzma
from pathlib import Path
import struct

HERE=Path(__file__).resolve().parent
ORIGINAL=HERE.parent/"cell_matrix_two_of_three/records/export"
GENERATIONS=range(2,8)
UNITS=(16384,1024)
LAYOUTS=("pack","split")
FORMATS=("bundle","indexed","ranges")
SIZES=(524376,524376,524376,44,30)
VERSION_BYTES=sum(SIZES)
CONFIGS=tuple(product(UNITS,LAYOUTS,FORMATS))
PAIRS=((0,1),(0,2),(1,2))
HEADER=struct.Struct(">4sBBBBI")
ROW=struct.Struct(">BIHIHIHI")


def need(ok,why):
    if not ok:
        raise ValueError(why)


def name(config):
    return "-".join(map(str,config))


def encode(raw,mode):
    content=lzma.compress(raw,preset=1) if mode=="pack" else raw
    need(len(content)%2==0,"even lane split")
    a,b=content[::2],content[1::2]
    lanes=(a,b,bytes(x^y for x,y in zip(a,b)))
    return lanes if mode=="pack" else tuple(lzma.compress(p,preset=1) for p in lanes)


def decode(data,mode):
    lanes={i:(lane if mode=="pack" else lzma.decompress(lane)) for i,lane in data.items()}
    need(len(lanes)==2 and len(set(map(len,lanes.values())))==1,"matched pair")
    if 2 in lanes:
        missing=1 if 0 in lanes else 0
        lanes[missing]=bytes(a^b for a,b in zip(lanes[2],lanes[1-missing]))
    content=bytearray(2*len(lanes[0]))
    content[::2],content[1::2]=lanes[0],lanes[1]
    return lzma.decompress(content) if mode=="pack" else bytes(content)


def originals():
    pieces={}
    results=[]
    for phase in "PC":
        packet=None
        for mode in LAYOUTS:
            rows=[json.loads((ORIGINAL/mode/f"{i}{phase}.json").read_bytes()) for i in range(3)]
            for a,b in PAIRS:
                raw=decode({i:base64.b64decode(rows[i]["b"]) for i in (a,b)},mode)
                if packet is None:
                    packet=raw
                need(raw==packet,"all public source pairs")
        pos=4+int.from_bytes(packet[:4],"big")
        while pos<len(packet):
            f,j=packet[pos:pos+2]
            z=int.from_bytes(packet[pos+2:pos+4],"big")
            pieces[f,j]=packet[pos+4:pos+4+z]
            pos+=4+z
        need(len(pieces)==101 and pos==len(packet),"public packet shape")
        results.append(tuple(b"".join(pieces[i,j] for j in range(33 if i<3 else 1))
                             for i in range(5)))
    return results


def views(parent,child):
    base=bytearray(parent[0])
    def edit(at,shift):
        for i in range(8,16):
            start=i*16384+at
            for j in range(32):
                k=start+j*4
                f,=struct.unpack_from("<f",base,k)
                struct.pack_into("<f",base,k,f+shift)
        return bytes(base)

    def mixed(a,b,begin,end):
        return a[:begin*16384]+b[begin*16384:end*16384]+a[end*16384:]

    def make(n,left,mid,right):
        runtime=json.dumps(dict(generation=n,dtype="F32"),separators=(",",":")).encode()
        return left,mid,right,parent[3],runtime

    fourth=edit(0,0.5)
    fifth=edit(2048,0.25)
    versions={2:parent,3:child,
              4:make(4,fourth,child[1],mixed(child[2],parent[2],8,16)),
              5:make(5,fifth,child[1],child[2]),
              6:make(6,*parent[:3]),
              7:make(7,mixed(parent[0],fifth,8,12),mixed(parent[1],child[1],8,16),parent[2])}
    need(all(tuple(map(len,x))==SIZES for x in versions.values()),"geometry")
    return versions


def pages(version,unit):
    return [f[p:p+unit] for f in version for p in range(0,len(f),unit)]


def scatter():
    # First expose both edits on the same page, then a deterministic scatter.
    positions=[(0,8*16384+shift) for shift in (0,2048)]
    positions+=[(0,15*16384+shift) for shift in (0,2048)]
    positions+=[(1,8*16384),(2,8*16384),(1,20*16384),(2,20*16384)]
    x=31
    for _ in range(8):
        x=(1664525*x+1013904223)%2**32
        positions.append((x%3,88+4*((x>>8)%131072)))
    need(len(set(positions))==16,"distinct element positions")
    return positions


def request(unit,kind):
    if kind=="full":
        return [(i,0,min(unit,n-p)) for i,(n,p) in enumerate(
            (n,p) for n in SIZES for p in range(0,n,unit))]
    per=(SIZES[0]+unit-1)//unit
    return [(f*per+pos//unit,pos%unit,4) for f,pos in scatter()]


def lengths(u):
    return [min(u,n-p) for n in SIZES for p in range(0,n,u)]
