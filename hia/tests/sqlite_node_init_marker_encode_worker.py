"""Bounded private stock HIA image carrier, no filesystem authority."""
import base64
import json
from pathlib import Path
import subprocess
import sys

NATIVE_SUPPORT = Path(__file__).with_name("native_support.py")


def encode(value):
    return base64.b64encode(value).decode("ascii")


def execute(image, sha):
    raw = sys.stdin.buffer.read(97)
    if len(raw) != 96:
        raise ValueError("Expected exactly three typed hashes")
    canary = b"\xa5" * 7
    args = [("readbuf", raw), ("mutbuf", b"\0" * 234 + canary), ("mutbuf", b"\xc7")]
    request = {"library":image,"sha256":sha,"cpu_seconds":4,"cases":[{
        "function":"f0","returns":["u32"],"byte_abi":True,
        "arguments":[{"type":kind,"bytes":encode(value)} for kind,value in args]}]}
    worker = subprocess.run([sys.executable,"-I","-S","-B",str(NATIVE_SUPPORT),"--worker"],
                            input=json.dumps(request),text=True,capture_output=True,timeout=5,env={})
    if worker.returncode or worker.stderr:
        raise ValueError("Native marker encoder did not complete")
    data = json.loads(worker.stdout)
    [case] = data["cases"]
    source,out,scratch = (base64.b64decode(item["bytes"],validate=True) for item in case["arguments"])
    if (data["artifact_sha256"],data["host_compiler_modules_loaded"],case["function"],
        case["abi_status"],case["value"],source,len(out),out[234:],scratch) != (
            sha,[],"f0",0,234,raw,241,canary,b"\xc7"):
        raise ValueError("Native marker encoder violated the private extent")
    sys.stdout.buffer.write(out[:234])


if __name__ == "__main__":
    _, image, digest = sys.argv
    execute(image,digest)
