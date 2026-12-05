"""Pinned fixed synthetic sealed roster guest transport; no descriptors passed."""
import base64
import json
from pathlib import Path
import subprocess
import sys


def main(library, pin):
    raw = sys.stdin.buffer.read(66052)
    if not 516 <= len(raw) <= 66051:
        raise ValueError("unsupported private roster input extent")
    original = (raw, b"result-canary", b"scratch-canary")
    spec = {"library": library, "sha256": pin, "cpu_seconds": 6, "cases": [{
        "function": "f0", "returns": ["u32"], "byte_abi": True,
        "arguments": [{"type": role, "bytes": base64.b64encode(data).decode("ascii")}
                      for role, data in zip(("readbuf", "mutbuf", "mutbuf"), original, strict=True)]}]}
    helper = Path(__file__).with_name("native_support.py")
    done = subprocess.run([sys.executable, "-I", "-S", "-B", str(helper), "--worker"],
                          input=json.dumps(spec), capture_output=True, text=True, timeout=7, env={})
    if done.returncode or done.stderr:
        raise ValueError(f"pinned roster native run refused: {done.stderr}")
    result = json.loads(done.stdout)
    [case] = result["cases"]
    observed = tuple(base64.b64decode(item["bytes"], validate=True) for item in case["arguments"])
    if ((result["artifact_sha256"], result["host_compiler_modules_loaded"],
         case["function"], case["abi_status"], observed) != (pin, [], "f0", 0, original)
            or type(case["value"]) is not int or not 0 <= case["value"] <= 258):
        raise ValueError("unexpected fixed roster native observation")
    sys.stdout.buffer.write(case["value"].to_bytes(2, "little"))


if __name__ == "__main__":
    main(*sys.argv[1:])
