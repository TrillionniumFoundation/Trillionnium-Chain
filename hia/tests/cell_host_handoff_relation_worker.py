"""Bounded private carrier for the reviewed portable CHB1 relation image."""
import base64
import json
from pathlib import Path
import subprocess
import sys


def run(path, image):
    frame = sys.stdin.buffer.read(1299)
    if not 487 <= len(frame) <= 1298 or frame[0] not in (1, 2, 3, 4):
        raise ValueError("wrong private CHB1 relation frame")
    arguments = (frame, b"result-canary", b"scratch-canary")
    spec = {"library": path, "sha256": image, "cpu_seconds": 6, "cases": [{
        "function": "f0", "returns": ["u32"], "byte_abi": True, "arguments": [
            {"type": role, "bytes": base64.b64encode(blob).decode("ascii")}
            for role, blob in zip(("readbuf", "mutbuf", "mutbuf"), arguments, strict=True)]}]}
    helper = Path(__file__).with_name("native_support.py")
    proc = subprocess.run([sys.executable,"-I","-S","-B",str(helper),"--worker"],
                          input=json.dumps(spec),capture_output=True,text=True,timeout=7,env={})
    if proc.returncode or proc.stderr:
        raise ValueError("native CHB1 relation did not complete")
    result = json.loads(proc.stdout)
    [case] = result["cases"]
    observed = tuple(base64.b64decode(item["bytes"],validate=True) for item in case["arguments"])
    if (result["artifact_sha256"],result["host_compiler_modules_loaded"],case["function"],
        case["abi_status"],observed) != (image,[],"f0",0,arguments) or case["value"] not in (0,1):
        raise ValueError("unexpected pinned CHB1 private result")
    sys.stdout.buffer.write(bytes([case["value"]]))


if __name__ == "__main__":
    run(*sys.argv[1:])
