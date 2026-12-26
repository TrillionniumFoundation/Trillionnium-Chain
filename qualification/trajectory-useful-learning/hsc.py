"""HSC1 sparse binary counts. Validate synthetic fixtures without loading private data."""
from array import array
from pathlib import Path
import json
import random
import struct
import sys
import tempfile
from time import perf_counter_ns
import hgm

D,K = 655,10
SIZE = D*(D+1+2*K)
ROOT = Path(__file__).resolve().parent


def encode(rows):
    out = bytearray(struct.pack("<4sI",b"HSC1",len(rows)))
    for cols,y in rows:
        out.extend(struct.pack(f"<{2+len(cols)}H",len(cols),y,*cols))
    return bytes(out)


def counts(rows,repeat=1):
    a = [array("H",[0])*(D-r) for r in range(D)]
    b = [array("H",[0])*K for _ in range(D)]
    for cols,y in rows:
        for i in cols:
            b[i][y] += repeat
            for j in cols:
                if i<=j:
                    a[i][j-i] += repeat
    out = bytearray()
    for line in a+b:
        if sys.byteorder=="big":
            line.byteswap()
        out.extend(line.tobytes())
    hgm.require(len(out)==SIZE)
    return bytes(out)


def cases():
    result = []
    def ok(name,rows,repeat=1):
        result.append((name,encode(rows*repeat),SIZE+len(name)%9,0,counts(rows,repeat)))
    one = [([D-1],0)]
    two = [([0,1,D-1],0),([0,D-2,D-1],9)]
    ok("constant",one)
    ok("ends",two)
    ok("dense",[(list(range(D)),7)])
    ok("capacity",two,8192)
    rng = random.Random(35092)
    for n in (9,255,256,1023):
        ok("sparse"+str(n),[(sorted(rng.sample(range(D-1),rng.randrange(28)))+[D-1],i%K)
                            for i in range(n)])
    raw = encode(two)
    result.append(("short_output",raw,SIZE-1,102,b""))
    for name,x,status in [
        ("short",raw[:7],102),("empty",b"",102),("truncated",raw[:-1],102),
        ("trailer",raw+b"X",102),("missing",raw[:8],102),("magic",b"HSC2"+raw[4:],100),
        ("no_rows",encode([]),100),("too_many",b"HSC1"+struct.pack("<I",16385),100),
        ("no_features",encode([([],0)]),101),("no_constant",encode([([0],2)]),101),
        ("duplicate",encode(one+[([3,3,654],2)]),101),("target",encode(one+[([654],10)]),101),
        ("reversed",encode([([2,0,654],2)]),101),("high",encode([([655],2)]),101),
        ("width",encode([(list(range(656)),0)]),101)]:
        result.append((name,x,SIZE+7,status,b""))
    return result


def build(repo,hepta,binary,dest):
    _,exe,info = hgm.compiler.pinned_source(repo.resolve(),hepta.resolve(),binary)
    source = (ROOT/"hsc.hepta").read_bytes()
    lib,meta = hgm.compiler.build_kernel(source,exe,dest)
    return lib,dict(provenance=info,build=meta,source=hgm.digest(source))


def run(repo,hepta,binary):
    suite = cases()
    with tempfile.TemporaryDirectory() as folder:
        start = perf_counter_ns()
        lib,meta = build(repo,hepta,binary,Path(folder))
        time = dict(build=perf_counter_ns()-start,calls={})
        observed,time["worker"] = hgm.worker(lib,meta,[r[:3] for r in suite])
        records = {}
        for (key,x,size,status,expected),(code,out,dt) in zip(suite,observed,strict=True):
            if status!=code or out!=expected+bytes([165])*(size-len(expected)):
                raise ValueError((key,code,status,hgm.digest(out),hgm.digest(expected)))
            records[key] = dict(status=code,input_bytes=len(x),buffer=hgm.digest(out),body=hgm.digest(expected))
            time["calls"][key] = dt
        return dict(cases=records,meta=meta,production=False,payment=False),time


if __name__=="__main__":
    a,b = run(*map(Path,sys.argv[1:4]))
    Path(sys.argv[4]).write_text(json.dumps(b,sort_keys=True,indent=2)+"\n")
    print(json.dumps(a,sort_keys=True,indent=2))
