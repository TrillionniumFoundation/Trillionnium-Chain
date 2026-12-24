"""Both pinned native contexts, one ordinary physical read block at a time."""
import base64
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

DOMAIN = b"TRNM/Cell/PayloadContent/v2\0"
HELPER = Path(__file__).with_name("native_support.py")


def take(n):
    raw = sys.stdin.buffer.read(n)
    if len(raw) != n:
        raise ValueError("partial bounded request")
    return raw


def binary(data):
    return base64.b64encode(data).decode("ascii")


class Context:
    def __init__(self, image, digest, state, width):
        self.image, self.digest = image, digest
        self.state = bytes(state)
        self.width = width

    def call(self, frame):
        out = b"\xa5"*(self.width+7)
        raw = {"library":self.image,"sha256":self.digest,"cpu_seconds":8,"cases":[{
            "function":"f0","returns":["u32"],"byte_abi":True,
            "arguments":[{"type":kind,"bytes":binary(value)} for kind,value in
                        (("readbuf",frame),("mutbuf",out),("mutbuf",self.state))]}]}
        worker=subprocess.run([sys.executable,"-I","-S","-B",str(HELPER),"--worker"],
            input=json.dumps(raw),text=True,capture_output=True,timeout=8,env={})
        receipt=json.loads(worker.stdout)
        [case]=receipt["cases"]
        original, result, state=(base64.b64decode(x["bytes"],validate=True) for x in case["arguments"])
        if (worker.returncode or worker.stderr or receipt["artifact_sha256"]!=self.digest
                or receipt["host_compiler_modules_loaded"] or case["function"]!="f0"
                or case["value"] or case["abi_status"] or frame!=original
                or len(state)!=len(self.state) or result[self.width:]!=out[self.width:]):
            raise ValueError("failed exact stock streaming operation")
        self.state=state
        return result[:self.width]


def run(path256, digest256, path512, digest512):
    original = take(8)
    extent, = struct.unpack("<Q",original)
    if not 1 <= extent <= 196608:
        raise ValueError("outside finite private stream extent")
    left = Context(path256,digest256,1224,32)
    right = Context(path512,digest512,131256,64)
    left.call(b"\0"+original)
    right.call(b"\0"+original)
    h256=hashlib.sha256()
    h512=hashlib.sha512(DOMAIN+extent.to_bytes(8,"big"))
    at=0
    while True:
        header=take(16)
        offset,n=struct.unpack("<QQ",header)
        if offset!=at or n>min(65536,extent-at):
            raise ValueError("invalid ordered physical block")
        if not n:
            if at!=extent or sys.stdin.buffer.read(1):
                raise ValueError("incomplete stream or trailing request")
            result=left.call(b"\2")+right.call(b"\2")
            if result!=h256.digest()+h512.digest():
                raise ValueError("stock dual state diverges from independent streaming digest")
            sys.stdout.buffer.write(result)
            return
        raw=take(n)
        h256.update(raw)
        h512.update(raw)
        right.call(b"\1"+header[:8]+raw)
        left.call(b"\1"+raw)
        del raw
        at+=n
        sys.stdout.buffer.write(b"\x00")
        sys.stdout.buffer.flush()


if __name__=="__main__":
    run(*sys.argv[1:])
