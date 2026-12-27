"""Read only the staged synthetic files in the worker's current directory."""
from collections import OrderedDict
from hashlib import sha256
import json
import mmap
import os
from pathlib import Path
import sys
from time import monotonic_ns,process_time_ns

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fixtures import (SIZES,LENGTHS,LABELS,DIR,HEAD,GROUP,U,digest,expect,requests,check_group)
from repair import decode,decoder,table

TRACE = requests()
MODES = ("pread","mapped","memo","all")


class Consumer:
    def __init__(self,mode,size):
        self.mode = mode
        self.size = size
        self.cache = OrderedDict()
        self.peak = self.used = 0
        self.descriptors = {}
        self.members = {}
        self.count = [0]*7
        self.pins = Path("pins").read_bytes()
        self.control = len(self.pins)
        for v in ("P","C"):
            data = Path(v).read_bytes()
            self.control += len(data)
            expect(HEAD.unpack_from(data)==(b"IX01",size),"index framing")
            p = HEAD.size
            for g,n in enumerate(LENGTHS):
                length,k,tag = GROUP.unpack_from(data,p)
                p += GROUP.size
                expect(length==n and k==(n+size-1)//size,"group length")
                ref = [U.unpack_from(data,p+i*4)[0] for i in range(k)]
                self.members[v,g] = (ref,tag)
                p += k*4
            expect(len(data)==p,"map end")
        self.fd = {k:os.open(k,os.O_RDONLY) for k in ["rows"]+[f"s{s}" for s in LABELS]}
        self.mapping = {}
        if mode=="mapped":
            self.mapping = {k:mmap.mmap(fd,0,access=mmap.ACCESS_READ) for k,fd in self.fd.items()}
        self.table = None
        if mode=="all":
            self.table = self.fetch("rows",0,len(self.pins)//32*DIR.size)
        self.admitted = False

    def fetch(self,name,p,n):
        if self.mode=="mapped":
            out = self.mapping[name][p:p+n]
        else:
            out = os.pread(self.fd[name],n,p)
        expect(len(out)==n,"full read")
        self.count[int(name!="rows")] += n
        self.count[2] += 1
        return out

    def read(self,j,limit):
        if j in self.cache:
            self.count[3] += 1
            self.cache.move_to_end(j)
            return self.cache[j]
        self.count[4] += 1
        a = DIR.size*j
        if self.table is not None:
            rec = self.table[a:a+DIR.size]
        elif j in self.descriptors:
            rec = self.descriptors[j]
        else:
            rec = self.fetch("rows",a,DIR.size)
            if self.mode=="memo":
                self.descriptors[j] = rec
        expect(digest(rec)==self.pins[32*j:32*j+32],"descriptor")
        pos,n,w,raw_id,tags = DIR.unpack(rec)
        pins = [tags[i:i+32].hex() for i in range(0,192,32)]
        wire = [self.fetch(f"s{s}",pos,w) for s in LABELS]
        expect(all(v[:4]==(b"CRS1" if self.size==16384 else b"LAB1") for v in wire),"layout")
        pieces = decode(LABELS,wire,pins)
        raw = b"".join(v[81:] for v in pieces[:4])[:n]
        expect(digest(raw)==raw_id,"complete block")
        self.count[5] += len(raw)
        if n<=limit:
            while self.used+n>limit:
                self.used -= len(self.cache.popitem(last=False)[1])
            self.cache[j] = raw
            self.used += n
            self.peak = max(self.peak,self.used)
        return raw

    def complete(self,v,g,limit):
        ref,tag = self.members[v,g]
        raw = b"".join(self.read(j,limit) for j in ref)
        expect(len(raw)==LENGTHS[g],"length")
        check_group(raw,tag)
        self.count[6] += len(raw)
        return raw

    def admit(self):
        # This gate retains the verified immutable directory correspondence
        # in this process. No decoded block survives the initial two scans.
        for v in ("P","C"):
            for g in range(7):
                self.complete(v,g,0)
        self.admitted = True

    def query(self,seq,limit,path):
        out = sha256()
        for v,g,p,n in seq:
            if path=="full":
                data = self.complete(v,g,limit)[p:p+n]
            else:
                expect(self.size<16384 and self.admitted,"full scans required")
                start = p//self.size
                ref = self.members[v,g][0][start:(p+n-1)//self.size+1]
                body = b"".join(self.read(j,limit) for j in ref)
                k = p%self.size
                data = body[k:k+n]
            expect(len(data)==n,"request")
            out.update(data)
        return out.hexdigest()

    def receipt(self,t):
        cpu = process_time_ns()-t[0]
        wall = monotonic_ns()-t[1]
        row = self.count+[self.peak,self.used,len(self.descriptors)*DIR.size+
                          (len(self.table) if self.table is not None else 0),cpu,wall]
        self.count = [0]*7
        return row

    def close(self):
        for m in self.mapping.values():
            m.close()
        for fd in self.fd.values():
            os.close(fd)


def clock():
    return process_time_ns(),monotonic_ns()


def once(size,policy,mode,name,limit):
    table.cache_clear()
    decoder.cache_clear()
    t = clock()
    c = Consumer(mode,size)
    if policy=="admit":
        c.admit()
    opening = c.receipt(t)
    phases = []
    for _ in range(2):
        t = clock()
        out = c.query(TRACE[name],limit,policy)
        phases.append((c.receipt(t),out))
    c.close()
    expect(phases[0][1]==phases[1][1],"same result on replay")
    return [policy,mode,name,limit,c.control,opening,phases[0][0],phases[1][0],phases[0][1]]


if __name__=="__main__":
    size = int(sys.argv[1])
    jobs = [(size,p,m,n,c) for p in (["full"] if size==16384 else ["full","admit"])
            for m in MODES for n in TRACE for c in (0,16384,69752)]
    if sys.argv[2]=="reverse":
        jobs.reverse()
    print(json.dumps([once(*a) for a in jobs]))
