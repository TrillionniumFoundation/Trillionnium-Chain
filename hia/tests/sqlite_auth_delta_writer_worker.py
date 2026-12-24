"""Fixture-only ADR1 pinned one-call worker."""
import base64
import json
from pathlib import Path
import subprocess
import sys

def run(image, digest):
    raw = sys.stdin.buffer.read(32809)
    if not 8 <= len(raw) <= 32808 or raw[:4] != b"ADR1":
        raise ValueError("Invalid held ADR1 frame")
    output = b"\xa5" * 36
    scratch = b"\x7d" * 1668
    request = {"library": image, "sha256": digest, "cpu_seconds": 8, "cases": [
        {"function": "f0", "returns": ["u32"], "byte_abi": True, "arguments": [
            {"type": kind, "bytes": base64.b64encode(data).decode("ascii")}
            for kind,data in zip(("readbuf","mutbuf","mutbuf"), (raw,output,scratch), strict=True)]}]}
    worker = Path(__file__).with_name("native_support.py")
    call = subprocess.run([sys.executable,"-I","-S","-B",str(worker),"--worker"],
                          input=json.dumps(request),text=True,capture_output=True,timeout=12,env={})
    if call.returncode or call.stderr:
        raise ValueError("Pinned ADR1 stopped")
    result = json.loads(call.stdout)
    if result["artifact_sha256"] != digest or result["host_compiler_modules_loaded"] != []:
        raise ValueError("Wrong pinned ADR1 artifact identity")
    [row] = result["cases"]
    if (row["function"],row["abi_status"],type(row["value"]),row["value"]) != ("f0",0,int,0):
        raise ValueError("Pinned ADR1 refused bounded writer arguments")
    got_raw, got_out, got_scratch = [base64.b64decode(x["bytes"],validate=True) for x in row["arguments"]]
    if (got_raw != raw or len(got_out) != len(output) or len(got_scratch) != len(scratch)
            or got_out[32:] != output[32:] or got_scratch[1664:] != scratch[1664:]):
        raise ValueError("Pinned ADR1 writer changed its held guards")
    sys.stdout.buffer.write(got_out[:32])

if __name__ == "__main__":
    run(*sys.argv[1:])
