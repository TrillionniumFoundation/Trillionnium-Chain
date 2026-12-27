"""Bounded binary frames for local fixture processes."""
from hashlib import sha256
import json
from pathlib import Path
import os
import sys


def require(test,reason):
    if not test:
        raise ValueError(reason)


def compact(v):
    return json.dumps(v,sort_keys=True,separators=(",",":")).encode()


def number(b):
    return int.from_bytes(b,"big")


def hx(data):
    return sha256(data).hexdigest()


def send(dst,data):
    dst.write(len(data).to_bytes(4,"big")+data)
    dst.flush()


def take(src):
    b = src.read(4)
    if b==b"":
        return None
    n = number(b)
    require(len(b)==4 and 0<n<=300000,"frame length")
    body = src.read(n)
    require(len(body)==n,"complete body")
    return body


def store(name,b):
    with Path(name).open("xb") as fd:
        fd.write(b)
        fd.flush()
        os.fsync(fd.fileno())


def actor(site):
    key = Path("id").read_bytes()
    if site==3:
        views = json.loads(Path("views").read_bytes())
    sys.stdout.buffer.write(b"+")
    sys.stdout.buffer.flush()
    while True:
        body = take(sys.stdin.buffer)
        if body is None:
            break
        kind,at = chr(body[0]),number(body[1:3])
        require(body[3:35]==key and site==body[35],"routed")
        if kind=="V":
            out = compact(views[str(at)][0])
        elif kind=="L":
            out = bytes(views[str(at)][1])
        elif kind=="M":
            out = Path("lane").read_bytes()
        else:
            require(kind=="D" and len(body)>36,"bindings")
            out = b"".join(Path(f"job{j}").read_bytes() for j in body[36:])
        send(sys.stdout.buffer,out)


if __name__=="__main__":
    actor(int(sys.argv[1]))
