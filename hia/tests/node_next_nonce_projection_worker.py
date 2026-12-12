"""Private isolated worker for one actual bounded Node nonce projection."""
import base64
import json
from pathlib import Path
import subprocess
import sys

NATIVE = Path(__file__).with_name("native_support.py")
MAX_FRAME = 33 + 81 * 128


def run(image, digest):
    frame = sys.stdin.buffer.read(MAX_FRAME + 1)
    if not 33 <= len(frame) <= MAX_FRAME:
        raise ValueError("Out-of-scope typed nonce projection")
    guard = b"\xa5" * 11
    scratch = b"\x7d" * 74
    args = [("readbuf", frame), ("mutbuf", guard), ("mutbuf", scratch)]
    wire = {"library": image, "sha256": digest, "cpu_seconds": 8, "cases": [
        {"function": "f0", "returns": ["u32"], "byte_abi": True,
         "arguments": [{"type": kind, "bytes": base64.b64encode(payload).decode("ascii")} for kind, payload in args]}]}
    child = subprocess.run([sys.executable, "-I", "-S", "-B", str(NATIVE), "--worker"],
                           input=json.dumps(wire), text=True, capture_output=True, timeout=10, env={})
    if child.returncode or child.stderr:
        raise ValueError("Pinned private nonce image did not complete")
    result = json.loads(child.stdout)
    if result["artifact_sha256"] != digest or result["host_compiler_modules_loaded"] != []:
        raise ValueError("Unexpected private nonce image identity")
    [row] = result["cases"]
    src, out, work = [base64.b64decode(a["bytes"], validate=True) for a in row["arguments"]]
    if (row["function"], row["abi_status"], row["value"], src, len(out), out[9:], len(work), work[72:]) != (
            "f0", 0, 0, frame, 11, guard[9:], 74, scratch[72:]):
        raise ValueError("Wrong private nonce frame result")
    if out[0] > 2 or (out[0] and any(out[1:9])) or (not out[0] and not any(out[1:9])):
        raise ValueError("Invalid private nonce packet verdict")
    sys.stdout.buffer.write(out[:9])


if __name__ == "__main__":
    _, image, digest = sys.argv
    run(image, digest)
