"""Public synthetic qualification of HGM1 as an isolated arithmetic component."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
import json
import random
import struct
import subprocess
import sys
import tempfile
import hia_residual_probe as compiler

ROOT=Path(__file__).resolve().parent
WORDS=49*50//2+49*10
SIZE=8*WORDS
Q=4096


def require(ok):
    if not ok:
        raise ValueError("HGM1 mismatch")


def digest(x):
    return sha256(x).hexdigest()


def wire(rows):
    require(1<=len(rows)<=16384)
    dst=bytearray(struct.pack("<4sI",b"HGM1",len(rows)))
    for x,y in rows:
        require(len(x)==49 and max(map(abs,x))<=Q and x[-1]==Q and 0<=y<10)
        dst.extend(struct.pack("<50H",*(i+Q for i in x),y))
    return bytes(dst)


def reference(rows,repeat=1):
    g=[[0]*49 for _ in range(49)]
    c=[[0]*10 for _ in range(49)]
    for x,y in rows:
        for i,a in enumerate(x):
            for j,b in enumerate(x):
                g[i][j]+=a*b
            c[i][y]+=a
    out=[repeat*t for i in range(49) for t in g[i][i:]+c[i]]
    return struct.pack(f"<{WORDS}q",*out)


def panel():
    rows=[([Q,-Q]*24+[Q],9),([-Q,Q]*24+[Q],9)]
    rng=random.Random(567402)
    jobs=[]
    def add(k,r,repeat=1,pad=0):
        jobs.append((k,wire(r*repeat),SIZE+pad,0,reference(r,repeat)))
    add("one",rows[:1])
    add("pair",rows,1,9)
    add("maximum",rows[:1],16384)
    add("cancellation",rows,8192,7)
    for n in (1,2,3,7,31,63,128,257):
        add("random"+str(n),[([rng.randint(-Q,Q) for _ in range(48)]+[Q],i%10)
                             for i in range(n)],1,n%11)
    x=wire(rows)
    jobs.append(("small-output",x,SIZE-1,102,b""))
    for name,data,status in [
            ("empty",b"",102),("partial",x[:7],102),("missing",x[:-1],102),
            ("more",x+b"x",102),("bad-magic",b"FAIL"+x[4:],100),
            ("empty-count",b"HGM1"+bytes(4),100),("excess",b"HGM1"+struct.pack("<I",16385),100),
            ("biased-class",x[:-2]+struct.pack("<H",Q),101),
            ("class10",x[:-2]+struct.pack("<H",10),101),
            ("intercept",x[:-4]+struct.pack("<H",8191)+x[-2:],101),
            ("feature",x[:-6]+struct.pack("<H",8193)+x[-4:],101),
            ("first",x[:8]+b"\xff\xff"+x[10:],101)]:
        jobs.append((name,data,SIZE+11,status,b""))
    return jobs


def build(repo,hepta,binary,dest):
    _,executable,info=compiler.pinned_source(repo.resolve(),hepta.resolve(),binary)
    source=(ROOT/"hgm.hepta").read_bytes()
    lib,meta=compiler.build_kernel(source,executable,dest)
    return lib,dict(provenance=info,build=meta,source=digest(source))


def worker(lib,meta,items):
    payload=dict(library=str(lib),artifact_sha256=meta["build"]["artifact_sha256"],cases=[
        dict(name=n,wire_hex=x.hex(),output_capacity=size,scratch_capacity=13,coordinate_count=0)
        for n,x,size in items])
    start=perf_counter_ns()
    cmd=[sys.executable,"-B","-c","from hia_full_residual_probe import native_worker; native_worker()"]
    raw=subprocess.run(cmd,cwd=ROOT,input=json.dumps(payload).encode(),stdout=subprocess.PIPE,
                       check=True,timeout=60)
    value=json.loads(raw.stdout)
    require(value["artifact_sha256"]==payload["artifact_sha256"] and not value["hepta_modules_loaded"])
    answers=[]
    for v,(name,x,size) in zip(value["cases"],items,strict=True):
        require(v["name"]==name and v["abi_status"]==0 and v["input_and_guards_unchanged"]
                and v["scratch_suffix_unchanged"] and v["scratch_sha256"]==digest(b"\x5a"*13))
        out=bytes.fromhex(v["output_hex"])
        require(len(out)==size)
        answers.append((v["status"],out,v["native_call_wall_ns"]))
    return answers,perf_counter_ns()-start


def run(repo,hepta,binary):
    jobs=panel()
    with tempfile.TemporaryDirectory() as dest:
        start=perf_counter_ns()
        lib,meta=build(repo,hepta,binary,Path(dest))
        t=dict(build=perf_counter_ns()-start)
        results,t["worker"]=worker(lib,meta,[i[:3] for i in jobs])
        t["calls"]={}
        report={}
        for (key,x,size,expected,body),(status,out,wall) in zip(jobs,results,strict=True):
            require(status==expected and out==body+b"\xa5"*(size-len(body)))
            report[key]=dict(input_bytes=len(x),status=status,body=digest(body),buffer=digest(out))
            t["calls"][key]=wall
        return dict(meta=meta,cases=report,production=False,payment=False),t


if __name__=="__main__":
    r,t=run(*map(Path,sys.argv[1:4]))
    Path(sys.argv[4]).write_text(json.dumps(t,indent=2,sort_keys=True)+"\n")
    print(json.dumps(r,indent=2,sort_keys=True))
