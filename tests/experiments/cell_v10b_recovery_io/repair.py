"""Local file worker. Receives piece lengths and checksums only, never archive payloads."""
from functools import lru_cache
from hashlib import sha256
import json
import os
import resource
import sys
from time import monotonic_ns, process_time_ns
import tracemalloc


def check(condition, what):
    if not condition:
        raise ValueError(what)


# The fixed systematic rows and parity coefficients are the ones used by
# cell_v10b_passive_replica/check_replica.py, over the same byte field.
GEN = ((1,0,0,0), (0,1,0,0), (0,0,1,0), (0,0,0,1),
       (27,28,18,20), (28,27,20,18))


def mul(x,y):
    out = 0
    while y:
        if y & 1:
            out ^= x
        x = (x << 1) ^ (0x11d if x & 128 else 0)
        y >>= 1
    return out


@lru_cache(None)
def table(a):
    return bytes(mul(a,b) for b in range(256))


@lru_cache(None)
def decoder(slots):
    # Row-reduce the selected four systematic/parity equations.
    m = [list(GEN[s]+GEN[i]) for i,s in enumerate(slots)]
    for j in range(4):
        r = next(k for k in range(j,4) if m[k][j])
        m[j],m[r] = m[r],m[j]
        scale = next(k for k in range(1,256) if mul(k,m[j][j]) == 1)
        m[j] = [mul(scale,v) for v in m[j]]
        for i in range(4):
            if i != j:
                m[i] = [a ^ mul(m[i][j],b) for a,b in zip(m[i],m[j],strict=True)]
    return [row[4:] for row in m]


def combine(row, chunks):
    out = 0
    for a,b in zip(row,chunks,strict=True):
        if a:
            out ^= int.from_bytes(b if a == 1 else b.translate(table(a)), "little")
    return out.to_bytes(len(chunks[0]), "little")


def decode(slots, pieces, pins):
    for s,data in zip(slots,pieces,strict=True):
        check(sha256(data).hexdigest() == pins[s], "input extent")
    header = pieces[0][:76]
    n = int.from_bytes(header[40:44],"big")
    width = (n+3)//4
    chunks = [v[81:] for v in pieces]
    data = [combine(row,chunks) for row in decoder(slots)]
    raw = b"".join(data)
    check(not any(raw[n:]) and sha256(raw[:n]).digest() == header[44:76], "raw group")
    all_parts = data + [combine(row,data) for row in GEN[4:]]
    rebuilt = [header+bytes([i])+width.to_bytes(4,"big")+v for i,v in enumerate(all_parts)]
    check([sha256(v).hexdigest() for v in rebuilt] == pins, "all six originals")
    return rebuilt


def measure(arg):
    mode, missing, extra, widths, pins, trace = arg
    packed = mode in ("packed","full")
    jobs = tuple(range(len(widths)))
    deferred = tuple(i for i in jobs if i not in (0,1,2))
    other = tuple(i for i in jobs if i not in deferred)
    survivors = tuple(i for i in range(6) if i not in missing)
    staged = mode in ("rescan","hold","merge")
    offsets = [sum(widths[:i]) for i in jobs]

    def place(s,i,final=False):
        if final and s == extra:
            return f"new{s}_{i}", 0
        if packed:
            return f"stream{s}", offsets[i]
        return f"item{s}_{i}", 0

    def space(slots,final=False):
        paths = {place(s,i,final)[0] for s in slots for i in jobs}
        return sum(os.stat(p).st_blocks*512 for p in paths)

    def process():
        # Update in-memory accounting only after each syscall has succeeded.
        held = {}
        phases = []
        written = set()
        for step in range(1+int(staged)):
            new = []
            sent = gets = attempts = cost = output = confirmations = 0
            helper_mask = codec_cpu = 0
            writers = {}

            def save(s,i,body):
                nonlocal output,cost
                name,pos = place(s,i,True)
                if name not in writers:
                    writers[name] = os.open(name, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
                count = os.pwrite(writers[name],body,pos)
                check(count == widths[i] and (s,i) not in written, "unique write")
                written.add((s,i))
                new.append((s,i))
                output += count
                cost += count+35

            def restore(chosen,items,targets):
                nonlocal gets,sent,attempts,helper_mask,codec_cpu
                eligible = set(survivors) if not step else (set(survivors)-{extra})|{missing[0]}
                check(len(set(chosen)) == 4 and set(chosen) <= eligible, "four live helpers")
                mask = sum(1 << s for s in chosen)
                check(helper_mask in (0,mask),"fixed helpers within a phase")
                helper_mask = mask
                for i in items:
                    parts = []
                    for s in chosen:
                        path,pos = place(s,i)
                        fd = os.open(path,os.O_RDONLY)
                        try:
                            body = os.pread(fd,widths[i],pos)
                        finally:
                            os.close(fd)
                        check(len(body) == widths[i],"exact read")
                        sent += len(body)
                        gets += 1
                        parts.append(body)
                    start = process_time_ns()
                    result = decode(chosen,parts,pins[i])
                    codec_cpu += process_time_ns()-start
                    attempts += 1
                    for t in targets:
                        if staged and not step and t == missing[1] and i in deferred:
                            if mode == "hold":
                                held[i] = result[t]
                        else:
                            save(t,i,result[t])

            try:
                if step == 0:
                    if mode == "again":
                        for s in missing:
                            restore(survivors[:4],jobs,(s,))
                    else:
                        restore(survivors[:4],jobs,missing)
                else:
                    pending = missing[1]
                    chosen = (missing[0],)+tuple(s for s in survivors if s != extra)[:3]
                    if extra is not None and mode == "merge":
                        restore(chosen,other,(extra,))
                        restore(chosen,deferred,(extra,pending))
                    else:
                        if extra is not None:
                            restore(chosen,jobs,(extra,))
                        if mode == "hold":
                            for i in deferred:
                                save(pending,i,held.pop(i))
                        else:
                            restore(chosen,deferred,(pending,))
                for fd in writers.values():
                    os.fsync(fd)
            finally:
                for fd in writers.values():
                    os.close(fd)
            for s,i in new:
                name,pos = place(s,i,True)
                fd = os.open(name,os.O_RDONLY)
                try:
                    data = os.pread(fd,widths[i],pos)
                finally:
                    os.close(fd)
                check(sha256(data).hexdigest() == pins[i][s],"reopened output")
                confirmations += len(data)
            check(not staged or cost <= 34075, "two-round budget")
            phases.append([sent,gets,attempts,output,confirmations,len(new),
                           cost,sum(map(len,held.values())),len(writers),helper_mask,codec_cpu])
        check(not held,"completed")
        return phases

    allocated = space(survivors)
    if trace:
        tracemalloc.start()
    wall = monotonic_ns()
    cpu = process_time_ns()
    phases = process()
    cpu = process_time_ns()-cpu
    wall = monotonic_ns()-wall
    peak = tracemalloc.get_traced_memory()[1] if trace else 0
    if trace:
        tracemalloc.stop()
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return [phases,allocated,space(range(6),True),cpu,wall,peak,rss]


if __name__ == "__main__":
    print(json.dumps(measure(json.load(sys.stdin))))
