"""Private pinned image carrier for the original Node read-only schema probe."""
import base64
import json
from pathlib import Path
import subprocess
import sys

NATIVE = Path(__file__).with_name("native_support.py")


def encode(raw):
    return base64.b64encode(raw).decode("ascii")


def run(image, expected_sha):
    frame = sys.stdin.buffer.read(16385)
    if not 2 <= len(frame) <= 16384:
        raise ValueError("Out-of-scope typed schema frame")
    guard = b"\xa5\xa5"
    args = [("readbuf", frame), ("mutbuf", guard), ("mutbuf", bytes(len(frame)))]
    wire = {"library": image, "sha256": expected_sha, "cpu_seconds": 8, "cases": [
        {"function": "f0", "returns": ["u32"], "byte_abi": True,
         "arguments": [{"type": kind, "bytes": encode(raw)} for kind, raw in args]}]}
    child = subprocess.run([sys.executable, "-I", "-S", "-B", str(NATIVE), "--worker"],
                           input=json.dumps(wire), text=True, capture_output=True,
                           timeout=10, env={})
    if child.returncode or child.stderr:
        raise ValueError("Pinned schema image did not complete")
    native = json.loads(child.stdout)
    if native["artifact_sha256"] != expected_sha or native["host_compiler_modules_loaded"] != []:
        raise ValueError("Unexpected schema image binding")
    [result] = native["cases"]
    source, output, scratch = [base64.b64decode(item["bytes"], validate=True)
                               for item in result["arguments"]]
    if (result["function"], result["abi_status"], result["value"], source,
        len(output), output[1:], len(scratch)) != ("f0", 0, 0, frame, 2, guard[1:], len(frame)):
        raise ValueError("Native schema result violated its private frame")
    if output[0] not in (0, 1):
        raise ValueError("Invalid native schema verdict")
    sys.stdout.buffer.write(output[:1])


if __name__ == "__main__":
    _, path, digest = sys.argv
    run(path, digest)
