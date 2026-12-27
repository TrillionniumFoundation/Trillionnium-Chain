"""Build disposable local layouts from the public retained representation."""
from hashlib import sha256, sha512
from pathlib import Path
import os
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"cell_v10b_dynamic_reads"))
from run import corpus,SIBLINGS,expect
from repair import GEN,combine

SIZES = (16384,4096,1024,256)
LABELS = (0,2,4,5)
NAMES = {"P":(7,1,2,3,6,5,4),"C":(0,1,2,3,6,5,4)}
LENGTHS = (16384,16384,16384,16384,59,27,34)
DIR = struct.Struct(">III32s192s")
HEAD = struct.Struct(">4sI")
GROUP = struct.Struct(">II64s")
U = struct.Struct(">I")


def requests():
    # Fixed reproducible 16-byte positions, including the edited span.
    where = [("P",0,4504,16),("C",0,4504,16)]
    state = 20261226
    for _ in range(30):
        state = (1664525*state+1013904223) % (1<<32)
        where.append(("PC"[(state>>29)&1],(state>>26)&3,16*((state>>10)&1023),16))
    return {
        "edit":[(v,0,4504,16) for v in "PCCPCP"],
        "scatter":where,
        "switch":[(v,i,0,n) for v in "PCP" for i,n in enumerate(LENGTHS)]
    }


def digest(data):
    return sha256(data).digest()


def check_group(data,tag):
    got = sha512(b"TRNM/Cell/ChunkContent/v2\0"+U.pack(len(data))+data).digest()
    expect(got==tag,"TCV2 full group")


def coded(data):
    # LAB1 is an experiment-only content block. It uses the public systematic
    # and parity rows and the 81-byte extent geometry. It has no CRS1 identity.
    n = len(data)
    w = (n+3)//4
    h = b"LAB1"+digest(b"local block"+data)+U.pack(0)+U.pack(n)+digest(data)
    chunks = [data[i*w:(i+1)*w].ljust(w,b"\0") for i in range(4)]
    out = chunks+[combine(row,chunks) for row in GEN[4:]]
    return [h+bytes([s])+U.pack(w)+v for s,v in enumerate(out)]


def prepare(root,d,size):
    extents,raw,tags = corpus(root)
    expected = {}
    for name,jobs in requests().items():
        expected[name] = digest(b"".join(raw[NAMES[v][g]][p:p+n] for v,g,p,n in jobs)).hex()
    d.mkdir()
    registry = {}
    offset = 0
    result = []
    for v in ("P","C"):
        data = {f"s{i}":bytearray() for i in range(6)}
        data.update(rows=bytearray(),pins=bytearray())
        meta = bytearray(HEAD.pack(b"IX01",size))
        before = len(registry)
        for g in NAMES[v]:
            block = raw[g]
            tag = bytes.fromhex(tags[v][g])
            check_group(block,tag)
            parts = [block[i:i+size] for i in range(0,len(block),size)]
            meta.extend(GROUP.pack(len(block),len(parts),tag))
            for item in parts:
                if item not in registry:
                    streams = extents[g] if size==16384 else coded(item)
                    w = (len(item)+3)//4+81
                    expect(all(len(s)==w and s[44:76]==digest(item) for s in streams),"piece")
                    registry[item] = len(registry)
                    row = DIR.pack(offset,len(item),w,digest(item),b"".join(map(digest,streams)))
                    data["rows"].extend(row)
                    data["pins"].extend(digest(row))
                    for i,s in enumerate(streams):
                        data[f"s{i}"].extend(s)
                    offset += w
                meta.extend(U.pack(registry[item]))
        data[v] = meta
        for name,out in data.items():
            with (d/name).open("ab",buffering=0) as fd:
                expect(fd.write(out)==len(out),"append")
                os.fsync(fd.fileno())
        result.append([len(registry)-before,len(data["s0"])*6,len(data["rows"]),
                       len(data["pins"]),len(meta),sum(p.stat().st_size for p in d.iterdir()),
                       sum(p.stat().st_blocks*512 for p in d.iterdir())])
    return expected,result
