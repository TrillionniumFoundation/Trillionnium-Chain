"""One local trusted control and one untrusted framed stream. No network listener."""
import bz2
from hashlib import sha256
import json
import lzma
from pathlib import Path
import struct
import sys
import zlib

if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent))

import numpy as np
import public_transport_fit as fit
import public_transport_native as native
from public_transport_source import HERE, canonical, digest, require


LOCK = "550af02de54bc093367a7c9e412612aad54689a12c6abeb2c40e6c7fb885abe4"
MAX_FILES, MAX_PAYLOAD = 512, 4096
PROFILE = sha256(canonical([native.SCHEMA,native.identity("visibility"),LOCK])).digest()
CONTROL = struct.Struct("<4sH32s32s")
FRAME = struct.Struct("<4s32sHBH")
RESULT = struct.Struct("<4s32sH")
HEAD = struct.Struct("<195i")
MATRIX = struct.Struct("<4420H")
MAXIMUM = CONTROL.size + MAX_FILES*(33+FRAME.size+32+MAX_PAYLOAD)


def policy(mode,head,rule):
    require(mode in fit.POLICIES, "unknown policy")
    frozen = (HERE/"public_transport_lock.json").read_bytes()
    require(digest(frozen)==LOCK,"training lock")
    keys = json.loads(frozen)
    extra = b""
    if mode=="learned":
        require(digest(canonical(head))==keys["head"],"different selector")
        extra = HEAD.pack(*(v for row in head for v in row))
    if mode=="buckets":
        require(digest(bytes(rule))==keys["rule_digest"],"different reference")
        extra = bytes(rule)
    return PROFILE+bytes([fit.POLICIES.index(mode)])+extra


def expected(deployment,raw,choices):
    require(deployment[:32]==PROFILE and 0<len(raw)<=MAX_FILES,"expected profile")
    header = CONTROL.pack(b"CTC1",len(raw),PROFILE,sha256(deployment).digest())
    return header+b"".join(bytes([method])+sha256(matrix).digest()
                           for method,matrix in zip(choices,raw,strict=True))


def frame(batch,idx,method,payload):
    require(type(payload) is bytes and 0<len(payload)<=MAX_PAYLOAD,"payload extent")
    body = FRAME.pack(b"CTF1",batch,idx,method,len(payload))+payload
    return body+sha256(body).digest()


def decode(method,raw):
    require(type(raw) is bytes and 0<len(raw)<=MAX_PAYLOAD, "bounded payload")
    limit = native.SIZE+1
    try:
        if method==0:
            obj = zlib.decompressobj()
        elif method==1:
            obj = bz2.BZ2Decompressor()
        elif method==2:
            obj = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=16*1024*1024)
        else:
            raise ValueError("unknown method")
        data = obj.decompress(raw, max_length=limit)
    except (OSError, zlib.error, lzma.LZMAError) as error:
        raise ValueError("invalid compressed frame") from error
    require(obj.eof and not obj.unused_data and len(data)==native.SIZE,"short, long or trailing stream")
    return data


def response(batch,count,matrix,head):
    native.validate(matrix,32767)
    fields = RESULT.pack(b"CTR1",batch,count)
    return fields + MATRIX.pack(*matrix.ravel()) + HEAD.pack(*(v for row in head for v in row))


def readback(reply,expected_bytes):
    require(len(reply)==RESULT.size+MATRIX.size+HEAD.size and reply==expected_bytes, "reply mismatch")
    words = HEAD.unpack(reply[-HEAD.size:])
    return [list(words[i:i+65]) for i in range(0,len(words),65)]


def receive(data):
    begin = fit.now()
    require(CONTROL.size<=len(data)<=MAXIMUM, "control size")
    magic,count,profile,model = CONTROL.unpack_from(data)
    require(magic==b"CTC1" and 0<count<=MAX_FILES and profile==PROFILE and any(model), "control")
    pos = CONTROL.size+33*count
    require(pos<=len(data),"control extent")
    batch = sha256(data[:pos]).digest()
    merged = np.zeros((68,65),dtype=np.int64)
    seen = set()
    for i in range(count):
        j = CONTROL.size+33*i
        require(pos+FRAME.size<=len(data), "header size")
        mark,scope,idx,method,size = FRAME.unpack_from(data,pos)
        require(mark==b"CTF1" and batch==scope and idx==i and method==data[j] and method<3,
                "order, identity or method")
        end = pos+FRAME.size+size
        require(0<size<=MAX_PAYLOAD and end+32<=len(data),"frame extent")
        require(sha256(data[pos:end]).digest()==data[end:end+32],"payload checksum")
        raw = decode(method,data[pos+FRAME.size:end])
        commitment = sha256(raw).digest()
        require(commitment==data[j+1:j+33] and commitment not in seen,"unexpected or repeated matrix")
        seen.add(commitment)
        merged += native.restore(raw)
        pos = end+32
    require(pos==len(data),"trailing frame")
    native.validate(merged,32767)
    unpack = fit.elapsed(begin)
    start = fit.now()
    head = native.solve(merged)
    elapsed = fit.elapsed(start)
    return response(batch,count,merged,head),dict(unpack=unpack,solve=elapsed)


if __name__=="__main__":
    answer,times = receive(sys.stdin.buffer.read(MAXIMUM+1))
    sys.stdout.buffer.write(answer)
    sys.stderr.buffer.write(canonical(times))
