"""One sealed held KDA1 projection, no database handle or execution authority."""
import base64
import json
from pathlib import Path
import subprocess
import sys

NATIVE = Path(__file__).with_name("native_support.py")
EXTENT = 11 + 3 * 4096
OUTPUT = 4096


def run(image, digest):
    raw = sys.stdin.buffer.read(EXTENT + 1)
    if not 11 <= len(raw) <= EXTENT or raw[:4] != b"KDA1":
        raise ValueError("Wrong held KDA1 input envelope")
    guard, scratch = b"\xa5" * (OUTPUT + 4), b"\x7d" * 11
    wire = {"library": image, "sha256": digest, "cpu_seconds": 8, "cases": [
        {"function": "f0", "returns": ["u32"], "byte_abi": True,
         "arguments": [{"type": kind, "bytes": base64.b64encode(data).decode("ascii")}
          for kind, data in [("readbuf", raw), ("mutbuf", guard), ("mutbuf", scratch)]]}]}
    child = subprocess.run([sys.executable, "-I", "-S", "-B", str(NATIVE), "--worker"],
                           input=json.dumps(wire), text=True, capture_output=True, timeout=12, env={})
    if child.returncode or child.stderr:
        raise ValueError("Pinned held KDA1 image did not complete")
    result = json.loads(child.stdout)
    if result["artifact_sha256"] != digest or result["host_compiler_modules_loaded"] != []:
        raise ValueError("Wrong pinned KDA1 identity")
    [row] = result["cases"]
    inp, out, work = [base64.b64decode(v["bytes"], validate=True) for v in row["arguments"]]
    code = row["value"]
    if (row["function"], row["abi_status"], inp, work) != ("f0", 0, raw, scratch) or type(code) is not int:
        raise ValueError("Wrong held KDA1 invocation")
    if code in (0, 65536) and out == guard:
        sys.stdout.buffer.write(bytes([0 if code == 0 else 2]))
    elif 1 <= code <= OUTPUT + 1 and out[code - 1:] == guard[code - 1:]:
        sys.stdout.buffer.write(b"\x01" + out[:code - 1])
    else:
        raise ValueError("Invalid held KDA1 status or unused step output")


if __name__ == "__main__":
    run(*sys.argv[1:])
