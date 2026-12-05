"""One sealed RCL1 terminal comparison; no database handle or authority."""
import base64
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).with_name("native_support.py")


def run(image, digest):
    raw = sys.stdin.buffer.read(545)
    if len(raw) != 544 or raw[:4] != b"RCL1":
        raise ValueError("Wrong held terminal RCL1 extent")
    guard, scratch = b"\xa5"*7, b"\x7d"*11
    wire = {"library": image, "sha256": digest, "cpu_seconds": 8, "cases": [
        {"function": "f0", "returns": ["u32"], "byte_abi": True, "arguments": [
         {"type": typ, "bytes": base64.b64encode(data).decode("ascii")}
         for typ,data in zip(("readbuf", "mutbuf", "mutbuf"), (raw, guard, scratch))]}]}
    child = subprocess.run([sys.executable, "-I", "-S", "-B", str(HERE), "--worker"],
                           input=json.dumps(wire), text=True, capture_output=True, timeout=12, env={})
    if child.returncode or child.stderr:
        raise ValueError("Pinned terminal RCL1 did not complete")
    result = json.loads(child.stdout)
    if result["artifact_sha256"] != digest or result["host_compiler_modules_loaded"] != []:
        raise ValueError("Wrong terminal RCL1 identity")
    [row] = result["cases"]
    restored = [base64.b64decode(v["bytes"], validate=True) for v in row["arguments"]]
    code = row["value"]
    if (row["function"], row["abi_status"], restored) != ("f0", 0, [raw, guard, scratch]):
        raise ValueError("Terminal RCL1 spans or status changed")
    if type(code) is not int or code not in (0, 1):
        raise ValueError("Invalid native terminal RCL1 outcome")
    sys.stdout.buffer.write(bytes([code]))


if __name__ == "__main__":
    run(*sys.argv[1:])
