"""One isolated pinned native canonical scalar call on the original borrowed BLOB."""
import base64
import json
from pathlib import Path
import subprocess
import sys

NATIVE = Path(__file__).with_name("native_support.py")


def run(image, digest):
    frame = sys.stdin.buffer.read(4097)
    if len(frame) > 4096:
        raise ValueError("Original scalar BLOB exceeds its private extent")
    guard = b"\xa5" * 11
    scratch = b"\x7d" * 3
    args = [("readbuf", frame), ("mutbuf", guard), ("mutbuf", scratch)]
    wire = {"library": image, "sha256": digest, "cpu_seconds": 8, "cases": [
        {"function": "f0", "returns": ["u32"], "byte_abi": True,
         "arguments": [{"type": kind, "bytes": base64.b64encode(raw).decode("ascii")} for kind, raw in args]}]}
    child = subprocess.run([sys.executable, "-I", "-S", "-B", str(NATIVE), "--worker"],
                           input=json.dumps(wire), text=True, capture_output=True, timeout=10, env={})
    if child.returncode or child.stderr:
        raise ValueError("Pinned original BLOB scalar image did not complete")
    result = json.loads(child.stdout)
    if result["artifact_sha256"] != digest or result["host_compiler_modules_loaded"] != []:
        raise ValueError("Wrong original BLOB scalar image binding")
    [row] = result["cases"]
    src, out, work = [base64.b64decode(a["bytes"], validate=True) for a in row["arguments"]]
    if (row["function"], row["abi_status"], row["value"], src, len(out), out[9:], work) != (
            "f0", 0, 0, frame, 11, guard[9:], scratch):
        raise ValueError("Wrong original BLOB typed scalar ABI")
    tag = out[0]
    if tag > 5 or (tag < 4 and any(out[1:9])) or (tag == 5 and not out[8] & 128):
        raise ValueError("Noncanonical original BLOB typed scalar outcome")
    sys.stdout.buffer.write(out[:9])


if __name__ == "__main__":
    _, image, digest = sys.argv
    run(image, digest)
