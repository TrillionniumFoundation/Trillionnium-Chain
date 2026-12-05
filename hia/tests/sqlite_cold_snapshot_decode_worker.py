"""Bounded private held Auth snapshot JSON -> native JVT1 -> native JSON equality."""
import base64
import json
from pathlib import Path
import struct
import subprocess
import sys

NATIVE = Path(__file__).with_name("native_support.py")
RAW, TAPE, PARSE_WORK, ENCODE_WORK = 8192, 32768, 16384, 721152


def invoke(image, digest, raw, out_size, work_size, *, check_tail=True):
    guard = b"\xa5" * (out_size + 4)
    scratch = b"\x7d" * work_size + (b"\x7d" * 4 if check_tail else b"")
    inputs = [("readbuf", raw), ("mutbuf", guard), ("mutbuf", scratch)]
    wire = {"library": image, "sha256": digest, "cpu_seconds": 8, "cases": [
        {"function": "f0", "returns": ["u32"], "byte_abi": True, "arguments": [
         {"type": kind, "bytes": base64.b64encode(data).decode("ascii")} for kind, data in inputs]}]}
    child = subprocess.run([sys.executable, "-I", "-S", "-B", str(NATIVE), "--worker"],
                           input=json.dumps(wire), text=True, capture_output=True, timeout=12, env={})
    if child.returncode or child.stderr:
        raise ValueError("Pinned snapshot codec did not complete")
    result = json.loads(child.stdout)
    if result["artifact_sha256"] != digest or result["host_compiler_modules_loaded"] != []:
        raise ValueError("Wrong exact snapshot codec identity")
    [call] = result["cases"]
    inp, out, work = [base64.b64decode(a["bytes"], validate=True) for a in call["arguments"]]
    code = call["value"]
    if (call["function"], call["abi_status"]) != ("f0", 0) or type(code) is not int:
        raise ValueError("Wrong snapshot codec call")
    if inp != raw or len(out) != len(guard) or len(work) != len(scratch) or out[out_size:] != guard[out_size:]:
        raise ValueError("Snapshot codec frame or neighboring bytes changed")
    if check_tail and work[work_size:] != scratch[work_size:]:
        raise ValueError("Snapshot encoder changed neighboring bytes")
    return code, out, work, guard


def run(parser, parser_digest, encoder, encoder_digest):
    raw = sys.stdin.buffer.read(RAW + 1)
    if not 2 <= len(raw) <= RAW or raw[:1] != b"{":
        raise ValueError("Wrong held snapshot profile envelope")
    status, out, work, guard = invoke(parser, parser_digest, raw, TAPE, PARSE_WORK, check_tail=False)
    size, canonical, consumed = struct.unpack_from("<QQQ", work)
    if status in (1, 2, 3):
        if out != guard:
            raise ValueError("Snapshot parser refusal published output")
        sys.stdout.buffer.write(b"\0")
        return
    if status != 0 or not 13 <= size <= TAPE or canonical not in (0, 1) or consumed != len(raw):
        raise ValueError("Wrong held snapshot parser status")
    tape = out[:size]
    if not tape.startswith(b"JVT1\x08") or out[size:] != guard[size:]:
        raise ValueError("Wrong held snapshot typed artifact")
    if not canonical:
        sys.stdout.buffer.write(b"\0")
        return
    code, serialized, _, guard = invoke(encoder, encoder_digest, tape, RAW, ENCODE_WORK)
    if code in (0xfffffffa, 0xfffffffc, 0xfffffffd):
        if serialized != guard:
            raise ValueError("Snapshot equality encoder refusal published output")
        sys.stdout.buffer.write(b"\0")
        return
    if not 2 <= code <= RAW or serialized[code:] != guard[code:]:
        raise ValueError("Wrong snapshot equality encoder status")
    if serialized[:code] != raw:
        sys.stdout.buffer.write(b"\0")
        return
    sys.stdout.buffer.write(b"\x01" + tape)


if __name__ == "__main__":
    run(*sys.argv[1:])
