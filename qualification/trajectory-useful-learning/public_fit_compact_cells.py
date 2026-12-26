"""Seven local processes. Account for both ends of every frame on private anonymous pipes."""
from collections import Counter
from contextlib import contextmanager
import multiprocessing as mp
import os
import select
import struct
from time import process_time_ns
import zlib

import numpy as np

import public_fit_compact as compact
import public_fit_withdraw as w
import public_fit_withdraw_cells as reference
from public_native_fit import require


def send(link,payload):
    raw = memoryview(struct.pack("<I",len(payload))+payload)
    n = 0
    while raw:
        accepted = os.write(link.fileno(),raw)
        require(accepted>0,"unwritten frame")
        raw = raw[accepted:]
        n += accepted
    return n


def receive(link):
    def read(size):
        result = bytearray()
        while len(result)<size:
            require(select.select([link.fileno()],[],[],120)[0],"incomplete packet")
            raw = os.read(link.fileno(),size-len(result))
            require(raw,"pipe closed")
            result.extend(raw)
        return bytes(result)
    head = read(4)
    body = read(struct.unpack("<I",head)[0])
    return body,len(head)+len(body)


def dispatch(files,command,body):
    if command==b"B":
        require(files is None,"duplicate boot")
        return reference.decode(body),b""
    require(files is not None,"inactive")
    if command==b"E":
        return None,b""
    if command==b"U":
        return files,zlib.compress(reference.encode(files),level=3)
    if command==b"G":
        return files,w.packet(w.first(files))
    if command==b"M":
        return files,w.packet(compact.file_moments(files))
    if command==b"D":
        return files,w.packet(compact.exact(files))
    if command==b"R":
        heads = np.frombuffer(body,dtype="<i2").astype(np.int64).reshape(w.F,3,3,w.N)
        return files,w.packet(w.targets(files,heads))
    require(command==b"C","unknown request")
    return files,w.packet(compact.targets(files,compact.expanded_heads(body)))


def worker(source,sink):
    files = None
    incoming = outgoing = 0
    try:
        while True:
            request,received = receive(source)
            if request==b"X":
                require(files is None,"uncleared worker")
                return
            start = process_time_ns()
            if request==b"T":
                raw = struct.pack("<QQ",incoming,outgoing)
            else:
                files,raw = dispatch(files,request[:1],request[1:])
            duration = process_time_ns()-start
            incoming += received
            outgoing += send(sink,struct.pack("<Q",duration)+raw)
            del raw,request
    finally:
        source.close()
        sink.close()


class Pool:
    def __init__(self):
        self.ports = {}
        self.procs = []
        self.tx,self.rx = Counter(),Counter()
        self.reset()

    def reset(self):
        self.current = Counter()
        self.cpu = 0

    def start(self):
        ctx = mp.get_context("spawn")
        for i in range(w.CELLS):
            source,up = ctx.Pipe(duplex=False)
            down,sink = ctx.Pipe(duplex=False)
            proc = ctx.Process(target=worker,args=(source,sink))
            proc.start()
            source.close()
            sink.close()
            self.procs.append(proc)
            self.ports[i] = up,down
        require(len({p.pid for p in self.procs})==w.CELLS,"distinct workers")

    def exchange(self,command,messages):
        require(len(command)==1,"command size")
        for j,payload in messages.items():
            n = send(self.ports[j][0],command+payload)
            self.tx[j] += n
            self.current.update(written=n,commands=1,request_payload=len(payload))
        replies = {}
        for j in messages:
            raw,n = receive(self.ports[j][1])
            self.rx[j] += n
            self.cpu += struct.unpack("<Q",raw[:8])[0]
            replies[j] = raw[8:]
            self.current.update(read=n,reply_payload=n-12)
        return replies

    def round(self,command,ids,payload=b""):
        return self.exchange(command,{i:payload for i in ids})

    def audit(self):
        expected = {i:(self.tx[i],self.rx[i]) for i in self.ports}
        checked = self.round(b"T",self.ports)
        require(all(struct.unpack("<QQ",v)==expected[k] for k,v in checked.items()),"byte accounting")

    def close(self):
        for up,down in self.ports.values():
            try:
                n = send(up,b"X")
                self.current.update(written=n,commands=1)
            except BrokenPipeError:
                pass
            up.close()
            down.close()
        for proc in self.procs:
            proc.join(30)
            if proc.is_alive():
                proc.terminate()
                proc.join()
            require(proc.exitcode==0,"worker exit")


@contextmanager
def running():
    pool = Pool()
    try:
        pool.start()
        yield pool
    finally:
        pool.close()
