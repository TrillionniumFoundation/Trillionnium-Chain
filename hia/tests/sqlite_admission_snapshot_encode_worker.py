"""Isolated pinned stock JVT1 worker for one typed SQLite delta value."""
import base64
import json
from pathlib import Path
import subprocess
import sys

NATIVE = Path(__file__).with_name("native_support.py")
TAPE = 8192
OUTPUT = 49_152
ARENA = 721_152


def run(image, digest):
    frame = sys.stdin.buffer.read(TAPE + 1)
    if not 13 <= len(frame) <= TAPE or not frame.startswith(b"JVT1"):
        raise ValueError("Wrong private admission snapshot typed extent")
    guard = b"\xa5" * (OUTPUT + 4)
    scratch = b"\x7d" * (ARENA + 4)
    arguments = [("readbuf", frame), ("mutbuf", guard), ("mutbuf", scratch)]
    request = {"library": image, "sha256": digest, "cpu_seconds": 8, "cases": [
        {"function": "f0", "returns": ["u32"], "byte_abi": True, "arguments": [
         {"type": kind, "bytes": base64.b64encode(data).decode("ascii")}
         for kind, data in arguments]}]}
    child = subprocess.run([sys.executable, "-I", "-S", "-B", str(NATIVE), "--worker"],
                           input=json.dumps(request), text=True, capture_output=True, timeout=12, env={})
    if child.returncode or child.stderr:
        raise ValueError("Pinned admission snapshot serializer did not complete")
    result = json.loads(child.stdout)
    if result["artifact_sha256"] != digest or result["host_compiler_modules_loaded"] != []:
        raise ValueError("Wrong admission snapshot serializer binding")
    [case] = result["cases"]
    length = case["value"]
    source, output, work = [base64.b64decode(a["bytes"], validate=True) for a in case["arguments"]]
    if (case["function"], case["abi_status"]) != ("f0", 0) or type(length) is not int:
        raise ValueError("Wrong admission snapshot serializer call")
    if not 2 <= length <= OUTPUT or source != frame or len(output) != len(guard) or len(work) != len(scratch):
        raise ValueError("Wrong admission snapshot serialization extent")
    if output[length:] != guard[length:] or work[ARENA:] != scratch[ARENA:]:
        raise ValueError("Admission serializer changed neighboring bytes")
    sys.stdout.buffer.write(output[:length])


if __name__ == "__main__":
    _, image, digest = sys.argv
    run(image, digest)
