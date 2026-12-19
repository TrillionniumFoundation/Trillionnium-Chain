"""Bounded test carrier for one supplied, already-qualified native digest image."""
import base64
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

DOMAIN = b"TRNM/Cell/PayloadContent/v2\0"
HELPER = Path(__file__).with_name("native_support.py")


def encode(value):
    return base64.b64encode(value).decode("ascii")


def run(path, image):
    request = sys.stdin.buffer.read(65545)
    extent, = struct.unpack_from("<Q", request)
    if not 1 <= extent <= 65536 or len(request) != extent+8:
        raise ValueError("Wrong exact private request")
    output = bytes([0xa5])*103
    workspace = bytes([0xc7])*131264
    spec = {"library":path,"sha256":image,"cpu_seconds":8,"cases":[{
        "function":"f0","returns":["u32"],"byte_abi":True,"arguments":[
            {"type":role,"bytes":encode(data)} for role,data in (
                ("readbuf",request),("mutbuf",output),("mutbuf",workspace))]}]}
    worker = subprocess.run([sys.executable,"-I","-S","-B",str(HELPER),"--worker"],
        input=json.dumps(spec),text=True,capture_output=True,timeout=8,env={})
    if worker.returncode or worker.stderr:
        raise ValueError("Native digest did not return")
    got=json.loads(worker.stdout)
    if got["artifact_sha256"] != image or got["host_compiler_modules_loaded"]:
        raise ValueError("Unexpected native digest image")
    [case]=got["cases"]
    source,result,arena=(base64.b64decode(x["bytes"],validate=True) for x in case["arguments"])
    data=request[8:]
    ref=hashlib.sha256(data).digest()+hashlib.sha512(DOMAIN+extent.to_bytes(8,"big")+data).digest()
    if (case["function"],case["value"],case["abi_status"],source,result,len(arena)) != (
            "f0",0,0,request,ref+output[96:],len(workspace)):
        raise ValueError("Native digest disagrees with independent sealed bytes")
    sys.stdout.buffer.write(result[:96])


if __name__=="__main__":
    _, path, image = sys.argv
    run(path,image)
