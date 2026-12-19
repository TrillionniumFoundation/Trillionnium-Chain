"""Private bounded carrier for the stock-compiled TCV2 identity predicate."""
import base64
import json
from pathlib import Path
import subprocess
import sys


def run(path, image):
    frame = sys.stdin.buffer.read(210)
    if (len(frame), frame[:1]) not in ((209, b"\x01"), (3, b"\x02")):
        raise ValueError("wrong exact native join request")
    args = (frame, b"output guard", b"scratch guard")
    encode = lambda data: base64.b64encode(data).decode("ascii")
    spec = {"library": path, "sha256": image, "cpu_seconds": 8, "cases": [{
        "function": "f0", "returns": ["u32"], "byte_abi": True, "arguments": [
            {"type": role, "bytes": encode(data)} for role, data in
            zip(("readbuf", "mutbuf", "mutbuf"), args, strict=True)]}]}
    helper = Path(__file__).with_name("native_support.py")
    readback = subprocess.run([sys.executable, "-I", "-S", "-B", str(helper), "--worker"],
                              input=json.dumps(spec), capture_output=True,
                              text=True, timeout=8, env={})
    if readback.returncode or readback.stderr:
        raise ValueError("stock content join worker failed")
    response = json.loads(readback.stdout)
    [case] = response["cases"]
    observed = tuple(base64.b64decode(item["bytes"], validate=True) for item in case["arguments"])
    if (response["artifact_sha256"], response["host_compiler_modules_loaded"],
        case["function"], case["abi_status"], observed
    ) != (image, [], "f0", 0, args) or case["value"] not in (0, 1):
        raise ValueError("stock content join image/ABI changed")
    sys.stdout.buffer.write(bytes([case["value"]]))


if __name__ == "__main__":
    _, path, image = sys.argv
    run(path, image)
