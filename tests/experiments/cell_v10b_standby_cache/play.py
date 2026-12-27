"""Sequential local reader using the original public erasure pieces."""
from hashlib import sha256
import itertools
import json
import os
from pathlib import Path
import sys
from time import monotonic_ns,process_time_ns

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"cell_v10b_pipe_handoff"))
from consumer import controls,members,verify,cell,sh
from repair import combine,GEN,decoder
from pipes import require

N = 4
POLICIES = ("keep2","idle2","next2","spread3","raw")
KEY = "9b5b994c370716273b6896aca1bfb61538f7eedd08ea77d776a88329601ccd03"
PRIVATE = {"P":4,"C":9}
ALT = {"P":"C","C":"P"}


def histories():
    for digits in itertools.product(range(4),repeat=N):
        station = 0
        requests = []
        for digit in digits:
            station = sorted({0,1,2}-{station})[digit//2]
            requests.append((station,bool(digit%2)))
        yield requests


def mask(ids):
    return sum(1<<j for j in ids)


def labels(site):
    return (2*site,2*site+1)


def protect(policy,site,future):
    if policy=="spread3":
        return (0,2,4)
    if policy=="next2":
        needed = next((s for s,flip in future if flip),None)
        site = 0 if needed!=0 else 1
    return labels(site)


def project(policy,site,requests):
    # Online policies are handed no suffix. Their only calendar information
    # is whether another contact remains.
    return protect(policy,site,requests if policy=="next2" else ())


class Reader:
    def __init__(self):
        owner,files,self.jobs = controls(bytes.fromhex(KEY))
        self.views = {v:members(v,owner,files,self.jobs) for v in "PC"}
        self.width = [81+(int.from_bytes(r[40:44],"big")+3)//4 for r in self.jobs]
        self.offset = [sum(self.width[:i]) for i in range(13)]
        self.fd = [os.open(f"slot{i}",os.O_RDONLY) for i in range(6)]
        self.count = 0

    def close(self):
        for f in self.fd:
            os.close(f)

    def transfer(self,job,indices):
        out = {}
        for i in indices:
            piece = os.pread(self.fd[i],self.width[job],self.offset[job])
            require(len(piece)==self.width[job],"exact range")
            self.count += len(piece)
            verify(piece,self.jobs[job],i)
            out[i] = piece
        return out

    def recreate(self,job,raw,desired):
        # Materialize the actual labeled pieces and check their six original
        # public IDs. Only the chosen subset survives the call.
        code = self.jobs[job]
        w = self.width[job]-81
        require(sh(raw)==code[44:76],"expected original chunk")
        parts = [raw[s*w:(s+1)*w].ljust(w,b"\0") for s in range(4)]
        result = {}
        for i,part in enumerate(parts+[combine(row,parts) for row in GEN[4:]]):
            wire = b"CRS1"+code[4:76]+bytes([i])+w.to_bytes(4,"big")+part
            verify(wire,code,i)
            if i in desired:
                result[i] = wire
        require(len(result)==len(desired),"selected slots")
        return result

    def recover(self,job,pieces):
        require(len(pieces)==4,"exactly four pieces")
        ids = tuple(sorted(pieces))
        for i in ids:
            verify(pieces[i],self.jobs[job],i)
        bodies = [pieces[i][81:] for i in ids]
        data = b"".join(combine(row,bodies) for row in decoder(ids))
        n = int.from_bytes(self.jobs[job][40:44],"big")
        require(not any(data[n:]),"padding")
        raw = data[:n]
        self.recreate(job,raw,())
        return raw

    def full(self,v,cache):
        assembled = {}
        for expected,mapping in self.views[v]:
            payload = b""
            for j,tag in mapping:
                raw = cache[self.jobs[j][44:76]]
                require(cell(b"ChunkContent/v2",len(raw).to_bytes(4,"big")+raw)==tag,"chunk tag")
                payload += raw
            require(cell(b"PayloadContent/v2",len(payload).to_bytes(8,"big")+payload)==expected,"member")
            assembled[len(payload)] = payload
        require(sorted(assembled)==[27,34,59,65536],"model and environment")
        return sh(b"".join(assembled[n] for n in sorted(assembled)))

    def prepare(self,policy,trace):
        cache = {}
        for j in (4,5,6,7,1,8,3,9):
            cache[self.jobs[j][44:76]] = self.recover(j,self.transfer(j,(0,2,4,5)))
        proof = self.full("P",cache)+self.full("C",cache)
        if policy=="raw":
            return cache,{},proof
        previous = cache.pop(self.jobs[9][44:76])
        standby = self.recreate(9,previous,project(policy,0,trace))
        return cache,standby,proof

    def step(self,policy,calendar,cache,standby,active,site,flip,last):
        want = ALT[active] if flip else active
        available = labels(site)
        if policy=="raw":
            return want,{},0
        if flip:
            need = 4-len(standby)
            allowed = tuple(i for i in available if i not in standby)[:need]
            if len(allowed)<need:
                return None,standby,0
            job = PRIVATE[want]
            raw = self.recover(job,standby|self.transfer(job,allowed))
            current = cache.pop(self.jobs[PRIVATE[active]][44:76])
            cache[self.jobs[job][44:76]] = raw
            # A terminal request has no later reserve obligation.
            after = {} if last else self.recreate(PRIVATE[active],current,project(policy,site,calendar))
            return want,after,mask(allowed)
        if policy=="keep2" and not last:
            standby = self.transfer(PRIVATE[ALT[active]],available)
            return active,standby,mask(available)
        return active,standby,0

    def play(self,policy,trace,transcript):
        self.count = 0
        start = monotonic_ns()
        cache,held,initial = self.prepare(policy,trace)
        require(self.count==84636,"warm seed cost")
        transcript.update(initial)
        seed_ns = monotonic_ns()-start
        wall = monotonic_ns()
        cpu = process_time_ns()
        active = "P"
        log = bytearray([mask(held)])
        peak = sum(map(len,cache.values()))+sum(map(len,held.values()))
        loads = 0
        for i,(site,flip) in enumerate(trace):
            future = trace[i+1:] if policy=="next2" else ()
            active,held,read = self.step(policy,future,cache,held,active,site,flip,i+1==len(trace))
            log.extend([read,mask(held)])
            if active is None:
                break
            transcript.update(self.full(active,cache))
            loads += 1
            live = sum(map(len,cache.values()))+sum(map(len,held.values()))
            peak = max(peak,live)
        return [log.hex(),loads,self.count-84636,peak,seed_ns,monotonic_ns()-wall,process_time_ns()-cpu]


if __name__=="__main__":
    r = Reader()
    try:
        answer = {}
        for policy in POLICIES:
            h = sha256()
            rows = [r.play(policy,t,h) for t in histories()]
            answer[policy] = dict(transcript=h.hexdigest(),rows=rows)
        print(json.dumps(answer,separators=(",",":")))
    finally:
        r.close()
