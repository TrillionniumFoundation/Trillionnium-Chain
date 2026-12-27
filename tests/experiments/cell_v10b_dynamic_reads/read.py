"""Read public groups and return ordered slices. Stage and consumer run separately."""
from hashlib import sha256, sha512
import json
import os
from pathlib import Path
import sys
from time import process_time_ns, monotonic_ns
import tracemalloc

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent/"cell_v10b_recovery_io")]
from repair import check,decode,decoder,table
from schedule import RAW,WIRE,PARENT,MODES,TRACES,SLOTS

OFF = [sum(WIRE[:i]) for i in range(9)]


class Reader:
    def __init__(self,mode):
        self.mode = mode
        self.bytes = self.calls = self.opens = self.peak = self.repeated = 0
        self.touched = set()
        self.files = {}
        self.buffer = {}

    def pull(self,first,stop):
        packed = self.mode != "single"
        result = []
        for s in SLOTS:
            name = f"stream{s}" if packed else f"item{s}.{first}"
            if name not in self.files:
                self.files[name] = os.open(name,os.O_RDONLY)
                self.opens += 1
            n = OFF[stop]-OFF[first]
            wire = os.pread(self.files[name],n,OFF[first] if packed else 0)
            check(len(wire)==n,"full range")
            self.calls += 1
            self.bytes += n
            for j in range(first,stop):
                if (s,j) in self.touched:
                    self.repeated += WIRE[j]
                self.touched.add((s,j))
            result.append(wire)
        return result

    def begin(self,missing):
        if not missing or self.mode in ("range","single"):
            return
        ids = sorted(missing) if self.mode=="adjacent" else list(range(8))
        live = 0
        while ids:
            i = ids.pop(0)
            stop = i+1
            while ids and ids[0]==stop:
                stop = ids.pop(0)+1
            data = self.pull(i,stop)
            live += sum(map(len,data))
            for j in range(i,stop):
                self.buffer[j] = (data,OFF[j]-OFF[i])
        self.peak = max(live,self.peak)

    def get(self,j):
        if self.mode in ("range","single"):
            self.peak = max(self.peak,4*WIRE[j])
            return self.pull(j,j+1)
        data,k = self.buffer[j]
        return [v[k:k+WIRE[j]] for v in data]

    def end(self):
        for fd in self.files.values():
            os.close(fd)
        self.files.clear()
        self.buffer.clear()


def body(name,limit,policy,route,mode):
    pins = json.loads(Path("control").read_bytes())
    reader = Reader(mode)
    cache = {}
    at = hits = drop = skipped = mask = peak = parent = service = useful = decoded = 0
    output = sha256()
    for t,(version,batch) in enumerate(TRACES[name]):
        # A short request contains no repeated group. Determine what the
        # current request's admitted schedule will need before coalescing.
        missing = set()
        test = mask
        for k,(j,_,_) in enumerate(batch):
            if not test>>j&1:
                missing.add(j)
            test = route[at+k]
        reader.begin(missing)
        try:
            for j,pos,n in batch:
                new = route[at]
                check(not new & ~(mask | 1<<j),"no speculative admissions")
                if j in cache:
                    raw = cache[j]
                    hits |= 1<<at
                else:
                    x = decode(SLOTS,reader.get(j),pins["pieces"][j])
                    raw = b"".join(v[81:] for v in x[:4])[:RAW[j]]
                    del x
                    decoded += len(raw)
                    skipped += not (new>>j & 1)
                tag = sha512(b"TRNM/Cell/ChunkContent/v2\0"+len(raw).to_bytes(4,"big")+raw)
                check(tag.hexdigest()==pins["versions"][version][str(j)],"requested version")
                part = memoryview(raw)[pos:pos+n]
                check(len(part)==n,"requested range")
                output.update(part)
                useful += len(part)
                del part
                service += len(raw)
                for g in list(cache):
                    if not (new>>g&1):
                        del cache[g]
                        drop += 1
                if new>>j&1:
                    cache[j] = raw
                del raw
                mask = sum(1<<i for i in cache)
                consumed = sum(map(len,cache.values()))
                check(consumed<=limit and mask==new,"raw capacity")
                peak = max(peak,consumed)
                at += 1
        finally:
            reader.end()
        if (mask&PARENT)==PARENT:
            parent |= 1<<t
    check(at==len(route),"complete")
    return [name,limit,policy,mode,hits,drop,skipped,peak,mask,parent,
            reader.bytes,reader.repeated,reader.calls,reader.opens,reader.peak,
            useful,service,decoded,output.hexdigest()]


def run(token,work):
    jobs = [(job,mode) for job in work for mode in MODES]
    if token=="reverse":
        jobs.reverse()
    rows = []
    for job,mode in jobs:
        decoder.cache_clear()
        table.cache_clear()
        if token=="memory":
            tracemalloc.start()
        tic = monotonic_ns()
        cpu = process_time_ns()
        receipt = body(*job,mode)
        cpu = process_time_ns()-cpu
        wall = monotonic_ns()-tic
        mem = 0
        if token=="memory":
            mem = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
        rows.append(receipt[:-1]+[cpu,wall,mem,receipt[-1]])
    alloc = [sum(f.stat().st_blocks*512 for f in Path(".").glob(glob))
             for glob in ("item*","stream*")]
    return dict(run=token,python=sys.version.split()[0],allocated=alloc,
                control=Path("control").stat().st_size,records=rows,
                plans=[[n,b,k,bytes(route).hex()] for n,b,k,route in work])


if __name__=="__main__":
    print(json.dumps(run(*json.load(sys.stdin))))
