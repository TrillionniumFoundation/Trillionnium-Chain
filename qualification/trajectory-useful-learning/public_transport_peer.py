"""Private localhost workers for the public trajectory transport fixture."""
from contextlib import ExitStack
from hashlib import sha256
import os
from pathlib import Path
import secrets
import socket
import struct
import subprocess
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import public_transport_batch as b
import public_transport_receiver as rx
from public_transport_source import require


CONTROL = 8
LOAD = struct.Struct("<4sH32sBBHHB")
FRAME_LEN = struct.Struct("<I")
HEADER = struct.Struct("<4sB32s")
INDEX = struct.Struct("<H")
SUMMARY = struct.Struct("<QQQ")
MAXIMUM = 512*(INDEX.size+b.native.SIZE)+512
LIMIT = 30


def exact(sock,size):
    require(0 <= size <= MAXIMUM, "bounded read")
    data = bytearray()
    while len(data) < size:
        part = sock.recv(size-len(data))
        if not part:
            raise EOFError("short packet")
        data.extend(part)
    return bytes(data)


class Connection:
    def __init__(self, sock):
        self.sock = sock
        self.tx = self.rx = 0
        self.sock.settimeout(LIMIT)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def send(self, payload):
        require(type(payload) is bytes and 0 < len(payload) <= MAXIMUM, "send length")
        data = FRAME_LEN.pack(len(payload))+payload
        self.sock.sendall(data)
        self.tx += len(data)

    def receive(self, *, eof=False):
        first = self.sock.recv(1)
        if eof and not first:
            return None
        require(first, "peer closed early")
        size, = FRAME_LEN.unpack(first+exact(self.sock, FRAME_LEN.size-1))
        require(0 < size <= MAXIMUM, "receive length")
        payload = exact(self.sock, size)
        self.rx += FRAME_LEN.size+size
        return payload


def bootstrap(task, mode, owner, count, selected, port, token):
    require(type(owner) is int and 0 <= owner <= CONTROL and 16 <= count <= 512,
            "assignment")
    name = task.encode()
    data = bytearray(LOAD.pack(b"BTL1", port, token, owner, list(b.MODES).index(mode), count,
                               len(selected), len(name)))
    data.extend(name)
    for i, raw in sorted(selected.items()):
        require(0 <= i < count and (owner == CONTROL or i % 8 == owner)
                and len(raw) == b.native.SIZE, "cross-owner bootstrap")
        data.extend(INDEX.pack(i))
        data.extend(raw)
    return bytes(data)


def unpack(data):
    require(LOAD.size < len(data) <= MAXIMUM, "bootstrap extent")
    tag, port, token, role, mode, count, n, width = LOAD.unpack_from(data)
    require(tag == b"BTL1" and role <= CONTROL and mode < len(b.MODES)
            and 16 <= count <= 512 and 0 < n <= count and width > 0, "bootstrap header")
    task = data[LOAD.size:LOAD.size+width].decode("ascii")
    mode = tuple(b.MODES)[mode]
    offset = LOAD.size+width
    require(offset+n*(INDEX.size+b.native.SIZE) == len(data), "bootstrap count")
    selected = {}
    for _ in range(n):
        i, = INDEX.unpack_from(data, offset)
        offset += INDEX.size
        require(i < count and i not in selected and (role == CONTROL or i % 8 == role),
                "bootstrap membership")
        selected[i] = data[offset:offset+b.native.SIZE]
        offset += b.native.SIZE
    return port, token, role, task, mode, count, selected


def differences(mode, count, step, owner):
    now = b.expected(count, step, mode)
    old = {} if step in (0, 4) else b.expected(count, step-1, mode)
    return sorted(k for k,v in now.items() if k[0] == owner and old.get(k) != v)


def read_frames(data, n):
    packets = []
    for _ in range(n):
        require(len(data) >= b.FRAME.size+32, "short group")
        size = b.FRAME.unpack_from(data)[-1] + b.FRAME.size+32
        require(size <= len(data), "frame extent")
        packets.append(data[:size])
        data = data[size:]
    require(not data, "trailing frame")
    return packets


def endpoint(channel, owner, task, mode, count, selected):
    source = None
    while (query := channel.receive(eof=True)) is not None:
        kind, body = query[:1], query[1:]
        if kind == b"G":
            if source is None:
                start, body = body[:b.START.size], body[b.START.size:]
                records = {i//8:v for i,v in selected.items()}
                selected.clear()
                source = b.Owner(task, mode, owner, count, records, start, approved=True)
                records.clear()
            ack = source.advance(body)
            keys = differences(mode, count, source.current[0], owner)
            channel.send(ack + b"".join(source.frame(k) for k in keys))
        elif kind == b"M" and source is not None:
            source.consume(body)
            channel.send(sha256(body).digest())
        else:
            raise ValueError("unexpected owner request")


def authority(channel, task, mode, count, selected):
    previous = bytes(32)
    last, pending = None, None
    while (query := channel.receive(eof=True)) is not None:
        kind, body = query[:1], query[1:]
        if kind == b"C":
            require(pending is None and len(body)==33 and body[1:]==previous, "control chain")
            step = body[0]
            require((last is None and step in (0,4)) or
                    (last is not None and step == last+1 and step < 4), "controller order")
            selected = {i:v for i,v in selected.items() if b.active(i, step)}
            require(set(selected)=={i for i in range(count) if b.active(i, step)},
                    "control record set")
            raw = [selected.get(i) for i in range(count)]
            pending = b.registration(task, mode, step, previous, raw)
            del raw
            channel.send(pending.wire())
            last = step
        elif kind == b"R" and pending is not None:
            require(len(body) == rx.RESULT.size+rx.MATRIX.size+rx.HEAD.size, "reply size")
            require(rx.RESULT.unpack_from(body) ==
                    (b"CTR1", sha256(pending.wire()).digest(), len(pending.entries)), "reply binding")
            previous = sha256(body).digest()
            pending = None
            channel.send(previous)
        else:
            raise ValueError("unexpected control request")


def worker():
    data = sys.stdin.buffer.read(MAXIMUM+1)
    size = len(data)
    port, token, role, task, mode, count, selected = unpack(data)
    del data
    with socket.create_connection(("127.0.0.1", port), timeout=LIMIT) as sock:
        channel = Connection(sock)
        channel.send(HEADER.pack(b"BTO1",role,token))
        if role == CONTROL:
            authority(channel, task, mode, count, selected)
        else:
            endpoint(channel, role, task, mode, count, selected)
        sys.stdout.buffer.write(SUMMARY.pack(size, channel.rx, channel.tx))


class Peer:
    """Launch a new interpreter with a private input pipe and one TCP stream."""
    def __init__(self, task, mode, owner, count, selected):
        self.closed = False
        self.role = owner
        self.stack = ExitStack()
        self.process = None
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
                server.bind(("127.0.0.1", 0))
                server.settimeout(LIMIT)
                server.listen(1)
                token = secrets.token_bytes(32)
                data = bootstrap(task,mode,owner,count,selected,server.getsockname()[1],token)
                self.records = len(selected)*(INDEX.size+b.native.SIZE)
                self.loaded = len(data)
                self.process = subprocess.Popen(
                    [sys.executable,"-I","-B",str(Path(__file__).resolve()),"--worker"],
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                    env={"OPENBLAS_NUM_THREADS":"1", "OMP_NUM_THREADS":"1",
                         "PATH":os.environ.get("PATH","")})
                require(self.process.stdin.write(data)==len(data), "bootstrap write")
                self.process.stdin.close()
                sock,_ = server.accept()
                self.channel = Connection(self.stack.enter_context(sock))
                require(self.channel.receive()==HEADER.pack(b"BTO1",owner,token),"peer assignment")
        except BaseException:
            self.abort()
            raise

    def request(self, packet):
        require(not self.closed, "offline endpoint")
        self.channel.send(packet)
        return self.channel.receive()

    def abort(self):
        self.stack.close()
        self.closed = True
        if self.process is not None:
            if self.process.poll() is None:
                self.process.kill()
            self.process.wait(timeout=LIMIT)
            for stream in (self.process.stdin,self.process.stdout,self.process.stderr):
                stream.close()

    def finish(self):
        require(not self.closed, "already closed")
        try:
            self.channel.sock.shutdown(socket.SHUT_WR)
            require(self.process.wait(timeout=LIMIT)==0, "peer exit")
            seen = self.process.stdout.read(SUMMARY.size+1)
            require(seen == SUMMARY.pack(self.loaded, self.channel.tx, self.channel.rx)
                    and not self.process.stderr.read(1), "cross-process byte conservation")
            return len(seen)
        finally:
            self.abort()


if __name__ == "__main__":
    require(sys.argv[1:]==["--worker"],"worker entry")
    worker()
