"""Sealed held SMH1 single-cursor decision."""
import base64
import json
from pathlib import Path
import subprocess
import sys


def run(image, digest):
    raw = sys.stdin.buffer.read(329)
    if not 8 <= len(raw) <= 328 or raw[:4] != b"SMH1":
        raise ValueError("Wrong held persistence head frame")
    guard, scratch = b"\xa5"*7, b"\x7d"*11
    wire = {"library": image, "sha256": digest, "cpu_seconds": 8, "cases": [
        {"function":"f0", "returns":["u32"], "byte_abi":True, "arguments":[
         {"type":kind, "bytes":base64.b64encode(data).decode("ascii")}
         for kind,data in zip(("readbuf","mutbuf","mutbuf"), (raw,guard,scratch))]}]}
    worker = Path(__file__).with_name("native_support.py")
    call = subprocess.run([sys.executable,"-I","-S","-B",str(worker),"--worker"], input=json.dumps(wire),
                          text=True,capture_output=True,timeout=12,env={})
    if call.returncode or call.stderr: raise ValueError("Pinned persistence head did not complete")
    result = json.loads(call.stdout)
    if result["artifact_sha256"] != digest or result["host_compiler_modules_loaded"] != []:
        raise ValueError("Wrong held persistence head identity")
    [row] = result["cases"]
    restored = [base64.b64decode(v["bytes"],validate=True) for v in row["arguments"]]
    code = row["value"]
    if (row["function"],row["abi_status"],restored) != ("f0",0,[raw,guard,scratch]):
        raise ValueError("Held persistence head spans changed")
    if type(code) is not int or code not in (1,2,3):
        raise ValueError("Held nonempty persistence head refused")
    sys.stdout.buffer.write(bytes([code]))


if __name__ == "__main__":
    run(*sys.argv[1:])
