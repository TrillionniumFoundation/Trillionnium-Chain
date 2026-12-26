"""Seven processes with individual bootstrap data. Anonymous pipes, CPU accounting in replies."""
from collections import Counter
from contextlib import contextmanager
import multiprocessing as mp
import struct
from time import process_time_ns
import zlib

import numpy as np
from public_native_fit import require
import public_fit_withdraw as w


def encode(files):
    raw = bytearray()
    for k,d,x,y in files:
        require(w.L//d==len(x),"length")
        raw.extend((k,len(x),int(y.argmax())))
        raw.extend(x.astype("i1").tobytes())
    return bytes(raw)


def decode(data):
    i = 0
    files = []
    while i<len(data):
        k,n,label = data[i:i+3]
        i += 3
        require(k<w.F and label<3 and 0<n<=156 and w.L%n==0,"initialized file")
        x = np.frombuffer(data,dtype="i1",count=n*w.N,offset=i).reshape(n,w.N).astype(np.int64)
        require(np.max(np.abs(x))<=8,"observation")
        files.append((k,w.L//n,x,3*np.eye(3,dtype=np.int64)[label]-1))
        i += n*w.N
    require(files and encode(files)==data,"bootstrap")
    return files


def worker(source,sink):
    files = None
    try:
        while True:
            request = source.recv_bytes()
            if request==b"X":
                return
            start = process_time_ns()
            kind,payload = request[:1],request[1:]
            if kind==b"B":
                require(files is None,"already initialized")
                files = decode(payload)
                raw = b""
            elif kind==b"G":
                require(not payload and files,"uninitialized")
                raw = w.packet(w.first(files))
            else:
                require(kind==b"R" and files,"expected second round")
                experts = np.frombuffer(payload,dtype="<i2").astype(np.int64).reshape(w.F,3,3,w.N)
                raw = w.packet(w.targets(files,experts))
            sink.send_bytes(struct.pack("<Q",process_time_ns()-start)+raw)
    finally:
        source.close()
        sink.close()


class Cells:
    def __init__(self):
        self.links = []
        self.procs = []

    def start(self):
        ctx = mp.get_context("spawn")
        for _ in range(w.CELLS):
            receiver,up = ctx.Pipe(duplex=False)
            down,sender = ctx.Pipe(duplex=False)
            proc = ctx.Process(target=worker,args=(receiver,sender))
            proc.start()
            receiver.close()
            sender.close()
            self.procs.append(proc)
            self.links.append((up,down))

    def round(self,mode,payloads,shape=None):
        budget = Counter()
        for j,data in payloads.items():
            self.links[j][0].send_bytes(mode+data)
            budget.update(command=len(mode),request=len(data),reply_clock=8,pipe_headers=8)
        response = {}
        cpu = 0
        for j in payloads:
            stream = self.links[j][1]
            require(stream.poll(90),"incomplete local cell")
            raw = stream.recv_bytes()
            cpu += struct.unpack("<Q",raw[:8])[0]
            budget.update(response=len(raw)-8)
            if shape is not None:
                response[j] = w.unpack(raw[8:],shape)
            else:
                require(len(raw)==8,"unexpected acknowledgment")
        budget["bytes"] = sum(budget.values())
        return response,dict(budget),cpu

    def boot(self,shards):
        messages = {i:encode(w.group(s)) for i,s in enumerate(shards)}
        _,receipt,cpu = self.round(b"B",messages)
        raw = [len(m) for m in messages.values()]
        comp = [len(zlib.compress(m,level=3)) for m in messages.values()]
        return dict(raw_by_cell=raw,zlib_by_cell=comp,init=receipt),cpu

    def moments(self):
        return self.round(b"G",{i:b"" for i in range(w.CELLS)},(w.F,w.WIDTH))

    def update(self,participants,heads):
        body = heads.astype("<i2").tobytes()
        require(np.array_equal(np.frombuffer(body,dtype="<i2").reshape(heads.shape),heads),"fold bytes")
        return self.round(b"R",{j:body for j in participants},(w.N,3))

    def close(self):
        for up,down in self.links:
            try:
                up.send_bytes(b"X")
            except BrokenPipeError:
                pass
            up.close()
            down.close()
        for proc in self.procs:
            proc.join(10)
            if proc.is_alive():
                proc.terminate()
                proc.join()
            require(proc.exitcode==0,"nonzero exit")


@contextmanager
def running():
    cells = Cells()
    try:
        cells.start()
        yield cells
    finally:
        cells.close()
